"""Prepare the public demo: one approved test video and one changed copy.

Runs the real approval flow once with made-up test users, under the fixed
code AG-DEMO01, then saves two files that the site offers to visitors:

  data/samples/checked.mp4   the approved video, made smaller like a forward
  data/samples/changed.mp4   the same, with the number on screen changed

Safe to run again: it does nothing if the demo is already there.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# The public server only allows checking. This script runs before it, on its
# own, and needs the approval steps.
os.environ["ERIGATE_CHECK_ONLY"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from app import db, main  # noqa: E402

CODE = "AG-DEMO01"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def ffmpeg(*args) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, args)], check=True)


def label(text: str) -> str:
    return (f"drawtext=fontfile={FONT}:text='{text}':fontsize=28:fontcolor=white:box=1:"
            "boxcolor=0x171B45:boxborderw=14:x=(w-text_w)/2:y=90")


def make_video(path: Path) -> None:
    move = "zoompan=z='1+0.0008*on':d=1:x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':s=360x640:fps=25"
    tune = "aevalsrc='0.25*sin(2*PI*(330+55*mod(floor(t*2),4))*t)*lt(mod(t,0.5),0.35)':s=44100"
    ffmpeg("-loop", "1", "-framerate", "25", "-i", ROOT / "demo" / "scene.png", "-f", "lavfi", "-i", tune,
           "-t", "6", "-vf", f"{move},{label('Test  2 seeds a hole')}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", path)


def forward(src: Path, out: Path, *filters: str) -> None:
    ffmpeg("-i", src, "-vf", ",".join([*filters, "scale=352:-2"]), "-c:v", "libx264", "-b:v", "400k",
           "-c:a", "aac", "-b:a", "64k", "-map_metadata", "-1", "-movflags", "+faststart", out)


def seed() -> None:
    if db.registry_by_code(db.connect(), CODE) and all((main.SAMPLES / n).exists() for n in main.SAMPLE_NAMES):
        print("demo already there")
        return
    client = TestClient(main.app)
    main._verify_code = lambda: CODE
    people = {"creator": "Demo Creator", "gate1": "Dr. Test Agronomist", "gate2": "Test Editor"}
    heads = {r: {"X-User-Id": f"{r}-demo", "X-User-Name": n, "X-Role": r} for r, n in people.items()}
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "demo.mp4"
        make_video(video)
        with video.open("rb") as f:
            r = client.post("/submissions", headers=heads["creator"], files={"video": ("demo.mp4", f, "video/mp4")},
                            data={"title": "Demo video (test)", "script": "Test  2 seeds a hole",
                                  "ai_tools": "Drawn by computer", "source_reference": "None, this is a test"})
    r.raise_for_status()
    sid = r.json()["id"]
    for gate in ("gate1", "gate2"):
        client.get(f"/submissions/{sid}/video", headers=heads[gate]).raise_for_status()
        client.post(f"/submissions/{sid}/{gate}", headers=heads[gate], json={"decision": "approve"}).raise_for_status()

    signed = Path(db.registry_by_code(db.connect(), CODE)["signed_path"])
    main.SAMPLES.mkdir(parents=True, exist_ok=True)
    forward(signed, main.SAMPLES / "checked.mp4")
    forward(signed, main.SAMPLES / "changed.mp4", label("Test  9 seeds a hole"))
    print("demo ready:", CODE)


if __name__ == "__main__":
    seed()
