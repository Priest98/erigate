"""Approval rules. Run: python -m unittest tests.test_rules

No signing or ffmpeg needed: publishing is replaced with a status change.
"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import db
from app import main as main_mod


def who(user, role):
    return {"X-User-Id": user, "X-User-Name": user, "X-Role": role}


MAKER = who("maker", "creator")
EXPERT = who("expert", "gate1")
EDITOR = who("editor", "gate2")
YES = {"decision": "approve"}


class Rules(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.clock = 1000.0
        for patch in (
            mock.patch.object(db, "DB_PATH", Path(tmp.name) / "t.db"),
            mock.patch.object(main_mod, "MEDIA", Path(tmp.name)),
            mock.patch.object(db, "now", lambda: self.clock),
            mock.patch.object(main_mod, "_publish",
                              lambda conn, sub: db.set_status(conn, sub["id"], "published")),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.c = TestClient(main_mod.app)
        r = self.c.post("/submissions", headers=MAKER, files={"video": ("v.mp4", b"x")}, data={
            "title": "t", "script": "s", "ai_tools": "a", "source_reference": "r"})
        self.sid = r.json()["id"]

    def open(self, person):
        return self.c.get(f"/submissions/{self.sid}/video", headers=person)

    def decide(self, gate, person, body=YES):
        return self.c.post(f"/submissions/{self.sid}/gate{gate}", headers=person, json=body)

    def resubmit(self):
        return self.c.post(f"/submissions/{self.sid}/resubmit", headers=MAKER,
                           files={"video": ("v2.mp4", b"y")})

    def seconds(self, response):
        return response.json()["decision_record"]["review_seconds"]

    def test_two_different_people_can_publish(self):
        self.open(EXPERT)
        self.assertEqual(self.decide(1, EXPERT).status_code, 200)
        self.open(EDITOR)
        r = self.decide(2, EDITOR)
        self.assertEqual(r.json()["submission"]["status"], "published")

    def test_same_person_cannot_pass_both_gates(self):
        self.open(EXPERT)
        self.decide(1, EXPERT)
        same = who("expert", "gate2")
        self.assertEqual(self.open(same).status_code, 403)
        self.assertEqual(self.decide(2, same).status_code, 403)
        self.assertEqual(db.get_submission(db.connect(), self.sid)["status"], "pending_gate2")

    def test_maker_cannot_approve(self):
        self.assertEqual(self.decide(1, who("maker", "gate1")).status_code, 403)
        self.open(EXPERT)
        self.decide(1, EXPERT)
        self.assertEqual(self.decide(2, who("maker", "gate2")).status_code, 403)

    def test_must_open_video_before_deciding(self):
        self.assertEqual(self.decide(1, EXPERT).status_code, 409)
        self.open(who("another-expert", "gate1"))
        self.assertEqual(self.decide(1, EXPERT).status_code, 409)

    def test_waiting_time_is_not_review_time(self):
        self.clock += 2 * 24 * 3600
        self.open(EXPERT)
        self.clock += 2
        self.assertEqual(self.seconds(self.decide(1, EXPERT)), 2)
        self.clock += 5000
        self.open(EDITOR)
        self.clock += 3
        self.assertEqual(self.seconds(self.decide(2, EDITOR)), 3)

    def test_reopening_does_not_restart_the_clock(self):
        self.open(EXPERT)
        self.clock += 60
        self.open(EXPERT)
        self.clock += 60
        self.assertEqual(self.seconds(self.decide(1, EXPERT)), 120)

    def test_new_cut_must_be_opened_again(self):
        self.open(EXPERT)
        self.clock += 10
        self.decide(1, EXPERT, {"decision": "edit_request"})
        self.clock += 9000
        self.resubmit()
        self.assertEqual(self.decide(1, EXPERT).status_code, 409)
        self.clock += 5
        self.open(EXPERT)
        self.clock += 30
        self.assertEqual(self.seconds(self.decide(1, EXPERT)), 30)


class PublicServer(unittest.TestCase):
    """Without a login, the public server may check videos but never approve."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for patch in (mock.patch.object(main_mod, "CHECK_ONLY", True),
                      mock.patch.object(db, "DB_PATH", Path(tmp.name) / "t.db"),
                      mock.patch.object(main_mod, "SAMPLES", Path(tmp.name))):
            patch.start()
            self.addCleanup(patch.stop)
        (Path(tmp.name) / "checked.mp4").write_bytes(b"video")
        self.c = TestClient(main_mod.app)

    def test_only_listed_routes_are_open(self):
        is_open = {("POST", "/verify"), ("GET", "/registry/{verify_code}"), ("GET", "/sample/{name}")}
        for path, methods in self.c.app.openapi()["paths"].items():
            for method in methods:
                m = method.upper()
                if (m, path) in is_open or path in ("/", "/stats"):
                    continue
                url = path.replace("{sid}", "x")
                self.assertEqual(self.c.request(m, url, headers=EXPERT, json={}).json(), {"detail": "not found"}, (m, path))
        for path in ("/docs", "/openapi.json", "/registry/", "/registry"):
            self.assertEqual(self.c.get(path, follow_redirects=False).status_code, 404, path)

    def test_numbers_are_not_shown(self):
        for path in ("/", "/stats"):
            self.assertEqual(self.c.get(path).json()["status"], "ok")

    def test_public_routes_answer(self):
        self.assertEqual(self.c.get("/registry/AG-NOPE00").json()["detail"], "verify code not found")
        self.assertEqual(self.c.get("/sample/checked.mp4").content, b"video")
        self.assertEqual(self.c.get("/sample/approval.db").status_code, 404)

    def test_code_lookup_hides_private_fields(self):
        db.register(db.connect(), submission_id="s", verify_code="AG-ABC123", signed_path="/secret", sha256="x",
                    frame_hashes={}, gate1_approver="A", gate2_approver="B", badge_text="t", c2pa_validation={})
        r = self.c.get("/registry/AG-ABC123").json()
        self.assertEqual(r["gate1_approver"], "A")
        self.assertNotIn("/secret", str(r))


if __name__ == "__main__":
    unittest.main()
