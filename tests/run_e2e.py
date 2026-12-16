"""End-to-end test for the approval-layer prototype.

Uses a temporary database and folder, so it never touches real approvals.
Review durations are simulated and the report says so.

Scenario:

  1. Creator submits soil video -> Gate 1 edit_request (dose wording)
     -> creator resubmits -> Gate 1 approve -> Gate 2 approve
     -> badge + C2PA sign + register. Verify code issued.
  2. Creator tries to approve own submission -> must be 403.
  3. Second submission -> Gate 1 reject (unsafe claim) -> status rejected.
  4. Third submission -> Gate 1 approve -> Gate 2 edit_request -> resubmit
     -> Gate 1 approve -> Gate 2 approve -> published.
  5. Adversarial transforms of published video #1:
       a. WhatsApp simulation: 480p, low bitrate, metadata stripped
       b. Screenshot: single PNG frame
       c. Crop: center-crop 70% + re-encode
       d. Unrelated video (different reel) -> expect "not in registry"
     Verify registry verdict + C2PA validation state for each.
  6. Stats endpoint: edit/rejection rates, median review time.

Writes results to tests/output/TEST_REPORT.md and prints a summary.
The original 16 Dec 2026 run is kept in TEST_REPORT.md.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

# Fresh clone: use the throwaway certificate from make_fixtures.py. This must
# run before the app is imported, because signing.py reads these on import.
if not (BASE / "certs" / "es256.pem").exists():
    os.environ.setdefault("ERIGATE_CERT_CHAIN", str(BASE / "certs" / "local" / "es256.pub"))
    os.environ.setdefault("ERIGATE_PRIVATE_KEY", str(BASE / "certs" / "local" / "es256.pem"))

from fastapi.testclient import TestClient

from app import db
from app import main as main_mod
from app.main import app

OUT = BASE / "tests" / "output"
OUT.mkdir(exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="erigate-test-"))
MEDIA = WORK / "media"
MEDIA.mkdir()
db.DB_PATH = WORK / "approval.db"
main_mod.MEDIA = MEDIA
REELS = Path.home() / "workspace" / "reel-skills-batch-20"
FIXTURES = BASE / "media" / "fixtures"


def fixture_or_reel(fixture_name: str, reel_name: str) -> Path:
    """Prefer the original reel when present (Adam's workspace); fall back
    to the synthetic fixture so a fresh clone can run the suite
    (generate fixtures with tests/make_fixtures.py)."""
    reel = REELS / reel_name
    if reel.exists():
        return reel
    fixture = FIXTURES / fixture_name
    assert fixture.exists(), (
        f"{fixture} missing — run: .venv/bin/python tests/make_fixtures.py")
    return fixture

CREATOR = {"X-User-Id": "creator-adam", "X-User-Name": "Adam Olayinka (creator)", "X-Role": "creator"}
GATE1 = {"X-User-Id": "gate1-agronomist", "X-User-Name": "Dr. Test Agronomist", "X-Role": "gate1"}
GATE2 = {"X-User-Id": "gate2-editor", "X-User-Name": "Test Editor", "X-Role": "gate2"}

results = []


def log(step, detail):
    results.append((step, detail))
    print(f"[{step}] {detail}")


def submit(client, video_path, title):
    with open(video_path, "rb") as f:
        r = client.post("/submissions", headers=CREATOR, data={
            "title": title,
            "script": "Soil timing explainer: split nitrogen application at planting and 3 weeks after emergence. Templated by soil group; no per-farmer rates.",
            "ai_tools": "Veo 3 via Google Flow; CapCut edit",
            "source_reference": "Published extension guidance (timing/split-application); Phase 0 narrow scope",
            "soil_group": "Guinea savanna - sandy loam (template A)",
        }, files={"video": (Path(video_path).name, f, "video/mp4")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def open_video(client, sid, who):
    """The reviewer opens the video; review time is counted from here."""
    r = client.get(f"/submissions/{sid}/video", headers=who)
    assert r.status_code == 200, r.text


def simulate_review_time(sid, gate, review_seconds):
    """Replace the few milliseconds a test takes with a plausible human time.

    Test scaffolding only, disclosed in the report. tests/test_rules.py checks
    the real measurement.
    """
    conn = db.connect()
    conn.execute(
        "UPDATE decisions SET review_seconds=? WHERE rowid=("
        "SELECT rowid FROM decisions WHERE submission_id=? AND gate=? ORDER BY rowid DESC LIMIT 1)",
        (review_seconds, sid, gate))
    conn.commit()


def main():
    client = TestClient(app)

    soil_video = fixture_or_reel("soil.mp4", "03-chalkboard-soil-layers.mp4")
    other_video = fixture_or_reel("other.mp4", "19-line-graph-consistency.mp4")

    # --- Submission 1: edit -> resubmit -> approve -> approve -> publish
    t0 = time.time()
    sid1 = submit(client, soil_video, "Soil layers explainer (template A)")
    log("submit-1", f"id={sid1}")

    # Creator self-approval must fail
    r = client.post(f"/submissions/{sid1}/gate1", headers={**CREATOR, "X-Role": "gate1"},
                    json={"decision": "approve"})
    log("self-approve-blocked", f"HTTP {r.status_code} (expect 403)")
    assert r.status_code == 403

    open_video(client, sid1, GATE1)
    r = client.post(f"/submissions/{sid1}/gate1", headers=GATE1, json={
        "decision": "edit_request",
        "notes": "Script says 'apply all fertilizer at planting' in one line; correct to split application wording before approval.",
        "source": "Extension timing guidance", "version": "v1", "uncertainty": "timing window varies with rainfall onset"})
    assert r.status_code == 200, r.text
    simulate_review_time(sid1, 1, 420)
    log("gate1-edit", "edit_request recorded (simulated review 420s)")

    with open(soil_video, "rb") as f:
        r = client.post(f"/submissions/{sid1}/resubmit", headers=CREATOR,
                        files={"video": (soil_video.name, f, "video/mp4")})
    assert r.status_code == 200, r.text
    log("resubmit-1", "creator resubmitted corrected cut")

    open_video(client, sid1, GATE1)
    r = client.post(f"/submissions/{sid1}/gate1", headers=GATE1, json={
        "decision": "approve", "notes": "Wording corrected; timing claim matches source.",
        "source": "Extension timing guidance", "version": "v2", "uncertainty": "timing window varies with rainfall onset"})
    assert r.status_code == 200, r.text
    simulate_review_time(sid1, 1, 360)
    log("gate1-approve", "approved (simulated review 360s)")

    t_sign = time.time()
    open_video(client, sid1, GATE2)
    r = client.post(f"/submissions/{sid1}/gate2", headers=GATE2, json={
        "decision": "approve", "notes": "Spoken timing matches approved script; badge names correct."})
    assert r.status_code == 200, r.text
    sign_secs = time.time() - t_sign
    simulate_review_time(sid1, 2, 300)
    sub = client.get(f"/submissions/{sid1}").json()
    assert sub["status"] == "published", sub
    log("gate2-approve-publish", f"published; badge+sign+register took {sign_secs:.1f}s")

    reg = client.get("/registry").json()
    entry1 = [e for e in reg if e["submission_id"] == sid1][0]
    code1 = entry1["verify_code"]
    log("registry-1", f"verify_code={code1}; c2pa_state={entry1['c2pa_validation'].get('validation_state')}")
    signed_path = entry1["signed_path"]

    # --- Submission 2: rejected at Gate 1
    sid2 = submit(client, soil_video, "Unsafe claim draft")
    open_video(client, sid2, GATE1)
    r = client.post(f"/submissions/{sid2}/gate1", headers=GATE1, json={
        "decision": "reject", "notes": "Claims a guaranteed yield increase; not supportable. Rejected."})
    assert r.status_code == 200
    simulate_review_time(sid2, 1, 240)
    assert client.get(f"/submissions/{sid2}").json()["status"] == "rejected"
    log("submit-2-rejected", "Gate 1 reject -> status rejected")

    # --- Submission 3: Gate 2 edit -> resubmit -> publish
    sid3 = submit(client, other_video, "Consistency explainer (template B)")
    open_video(client, sid3, GATE1)
    r = client.post(f"/submissions/{sid3}/gate1", headers=GATE1, json={
        "decision": "approve", "notes": "Content correct.", "source": "Extension guidance",
        "version": "v1", "uncertainty": "general guidance"})
    assert r.status_code == 200
    simulate_review_time(sid3, 1, 510)
    open_video(client, sid3, GATE2)
    r = client.post(f"/submissions/{sid3}/gate2", headers=GATE2, json={
        "decision": "edit_request", "notes": "Subtitle typo in dosage line; fix and resubmit."})
    assert r.status_code == 200
    simulate_review_time(sid3, 2, 280)
    with open(other_video, "rb") as f:
        r = client.post(f"/submissions/{sid3}/resubmit", headers=CREATOR,
                        files={"video": (other_video.name, f, "video/mp4")})
    assert r.status_code == 200
    open_video(client, sid3, GATE1)
    r = client.post(f"/submissions/{sid3}/gate1", headers=GATE1, json={
        "decision": "approve", "notes": "Re-approved after subtitle fix.",
        "source": "Extension guidance", "version": "v2", "uncertainty": "general guidance"})
    assert r.status_code == 200
    simulate_review_time(sid3, 1, 200)
    open_video(client, sid3, GATE2)
    r = client.post(f"/submissions/{sid3}/gate2", headers=GATE2, json={
        "decision": "approve", "notes": "Final cut approved."})
    assert r.status_code == 200
    simulate_review_time(sid3, 2, 260)
    assert client.get(f"/submissions/{sid3}").json()["status"] == "published"
    log("submit-3-published", "Gate 2 edit loop completed; published")

    # --- Adversarial transforms on published video 1
    adv = MEDIA / "adversarial"
    adv.mkdir(exist_ok=True)
    whatsapp = adv / "whatsapp_sim.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", signed_path,
                    "-vf", "scale=480:-2", "-c:v", "libx264", "-b:v", "400k",
                    "-c:a", "aac", "-b:a", "64k", "-map_metadata", "-1",
                    str(whatsapp)], check=True)
    screenshot = adv / "screenshot.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "5", "-i", signed_path,
                    "-frames:v", "1", str(screenshot)], check=True)
    cropped = adv / "cropped.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", signed_path,
                    "-vf", "crop=iw*0.7:ih*0.7,scale=480:-2", "-c:v", "libx264",
                    "-b:v", "500k", "-map_metadata", "-1", str(cropped)], check=True)

    def verify(path, mime):
        with open(path, "rb") as f:
            r = client.post("/verify", files={"file": (Path(path).name, f, mime)})
        assert r.status_code == 200, r.text
        return r.json()

    checks = []
    v = verify(signed_path, "video/mp4")
    checks.append(("signed original", v))
    log("verify-original", f"verdict={v['verdict']} score={v['match_score']} c2pa={v['c2pa'].get('validation_state')}")

    v = verify(whatsapp, "video/mp4")
    checks.append(("whatsapp-sim (480p, metadata stripped)", v))
    log("verify-whatsapp", f"verdict={v['verdict']} score={v['match_score']} c2pa={v['c2pa'].get('validation_state')}")

    v = verify(screenshot, "image/png")
    checks.append(("screenshot frame (PNG)", v))
    log("verify-screenshot", f"verdict={v['verdict']} score={v['match_score']}")

    v = verify(cropped, "video/mp4")
    checks.append(("center-crop 70% + re-encode", v))
    log("verify-cropped", f"verdict={v['verdict']} score={v['match_score']}")

    unrelated = fixture_or_reel("unrelated.mp4", "07-kinetic-quote-small-steps.mp4")
    v = verify(unrelated, "video/mp4")
    checks.append(("unrelated video", v))
    log("verify-unrelated", f"verdict={v['verdict']} score={v['match_score']}")

    # Code lookup (WhatsApp/SMS path)
    r = client.get(f"/registry/{code1}")
    assert r.status_code == 200
    log("code-lookup", f"{code1} resolves to gate1={r.json()['gate1_approver']}")

    # --- Stats + audit
    stats = client.get("/stats").json()
    log("stats", json.dumps(stats))
    audit = client.get("/audit/export").json()
    (OUT / "audit_export.json").write_text(json.dumps(audit, indent=2))
    log("audit", f"{len(audit['decisions'])} decisions exported to tests/output/audit_export.json")

    total_secs = time.time() - t0

    # --- Report
    lines = [
        "# Week 1 Prototype — End-to-End Test Report",
        "",
        f"Run: {date.today():%d %b %Y} · Total wall time: {total_secs:.1f}s · Badge+sign+register: {sign_secs:.1f}s",
        "",
        "## Scenario results",
        "",
        "| Step | Result |",
        "|---|---|",
    ]
    for step, detail in results:
        lines.append(f"| {step} | {detail} |")
    lines += [
        "",
        "## Adversarial verification (published video #1)",
        "",
        "| Transform | Verdict | Match score (median Hamming, 0=identical) | C2PA state |",
        "|---|---|---|---|",
    ]
    for name, v in checks:
        lines.append(f"| {name} | {v['verdict']} | {v['match_score']} | {v['c2pa'].get('validation_state')} |")
    lines += [
        "",
        "## Oversight-quality stats (board-required)",
        "",
        f"- Submissions: {stats['submissions_total']} · Published: {stats['published']}",
        f"- Decisions: {stats['decisions_total']} (approvals {stats['approvals']}, edit requests {stats['edit_requests']}, rejections {stats['rejections']})",
        f"- Edit rate: {stats['edit_rate']} · Rejection rate: {stats['rejection_rate']}",
        f"- Median review time: {stats['median_review_seconds']}s (simulated human durations — see disclosure)",
        f"- Rubber-stamp risk flag: {stats['rubber_stamp_risk_flag']}",
        "",
        "## Disclosures",
        "",
        "- Review durations in this test are simulated (200–510s). In use, the API counts from when the reviewer opens the video to the decision. That is time since opening, not proof of watching.",
        "- C2PA signing uses the CAI test certificate: signatures validate as Valid (intact) but not Trusted. Trusted status requires conformance + trust-list cert — see CONFORMANCE_CHECKLIST.md.",
        "- WhatsApp simulation = 480p re-encode at 400 kbps with metadata stripped; real WhatsApp behaviour varies by client/version and must be measured on real forwards in Phase 0.",
        "- Fingerprint thresholds (approved ≤6, similar ≤14 median Hamming distance) are set on a few made-up videos only; the 100-video adversarial benchmark in Weeks 9–10 must re-calibrate them.",
        "- Yoruba badge line is a placeholder pending native-speaker review.",
    ]
    (OUT / "TEST_REPORT.md").write_text("\n".join(lines) + "\n")
    print("\nWrote tests/output/TEST_REPORT.md")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
