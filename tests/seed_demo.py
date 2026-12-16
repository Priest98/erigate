"""Seed the demo registry for the public upload-to-check demo.

Runs the full approval flow once (submit -> Gate 1 -> Gate 2 -> publish)
with test users so the public demo has a real registry entry to match
against. The entry's verify code is pinned to AG-DEMO01 so restarts on
ephemeral free-tier disks always reproduce the same public code.
Idempotent: if AG-DEMO01 already exists, does nothing. If a demo entry
exists under a different code (older seed), it is renamed to AG-DEMO01.
"""

DEMO_CODE = "AG-DEMO01"
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.main import app
from app import db


def _pin_demo_code(conn) -> None:
    """Rename the demo registry entry to the pinned public code."""
    row = conn.execute(
        "SELECT id, verify_code, badge_text FROM registry ORDER BY registered_at LIMIT 1"
    ).fetchone()
    if row is None or row["verify_code"] == DEMO_CODE:
        return
    conn.execute(
        "UPDATE registry SET verify_code=?, badge_text=replace(badge_text, ?, ?) WHERE id=?",
        (DEMO_CODE, row["verify_code"], DEMO_CODE, row["id"]))
    conn.commit()
    print(f"seed_demo: pinned demo code {row['verify_code']} -> {DEMO_CODE}")


def main() -> None:
    conn = db.connect()
    if db.registry_by_code(conn, DEMO_CODE):
        print(f"seed_demo: {DEMO_CODE} already present, skipping")
        return
    if db.registry_entries(conn):
        _pin_demo_code(conn)
        return

    fixture = Path("media/fixtures/soil.mp4")
    if not fixture.exists():
        fixture = Path("media/soil_explainer.mp4")
    if not fixture.exists():
        print("seed_demo: no fixture video found, skipping")
        return

    client = TestClient(app)
    with fixture.open("rb") as fh:
        r = client.post(
            "/submissions",
            files={"video": (fixture.name, fh, "video/mp4")},
            data={"title": "Demo soil explainer (test video)", "script": "Demo script (test)", "ai_tools": "Demo", "source_reference": "Demo source (test)"},
            headers={"X-User-Id": "creator-demo", "X-User-Name": "Demo Creator", "X-Role": "creator"},
        )
    r.raise_for_status()
    sid = r.json()["id"]

    for gate, uid, name, role in [
        (1, "gate1-demo", "Dr. Test Agronomist", "gate1"),
        (2, "gate2-demo", "Test Editor", "gate2"),
    ]:
        h = {"X-User-Id": uid, "X-User-Name": name, "X-Role": role}
        client.get(f"/submissions/{sid}/video", headers=h).raise_for_status()
        body = {"decision": "approve"}
        if gate == 1:
            body.update({
                "source": "Demo source (test)",
                "version": "demo-v1",
                "uncertainty": "Demo entry for public testing",
            })
        client.post(f"/submissions/{sid}/gate{gate}", json=body, headers=h).raise_for_status()

    _pin_demo_code(db.connect())
    entries = db.registry_entries(db.connect())
    print(f"seed_demo: published demo entry {[e['verify_code'] for e in entries]}")


if __name__ == "__main__":
    main()
