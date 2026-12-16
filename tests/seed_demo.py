"""Seed the demo registry for the public upload-to-check demo.

Runs the full approval flow once (submit -> Gate 1 -> Gate 2 -> publish)
with test users so the public demo has a real registry entry to match
against. Idempotent: if the registry already has entries, does nothing.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.main import app
from app import db


def main() -> None:
    conn = db.connect()
    existing = db.registry_entries(conn)
    if existing:
        print(f"seed_demo: registry already has {len(existing)} entries, skipping")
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

    entries = db.registry_entries(db.connect())
    print(f"seed_demo: published demo entry {[e['verify_code'] for e in entries]}")


if __name__ == "__main__":
    main()
