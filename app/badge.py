"""Burned-in badge via ffmpeg drawtext.

Badge wording is board-limited: "AI-made — Approved by [named human]".
Never "verified advice". The badge is pixels, so it survives metadata
stripping on WhatsApp/TikTok re-upload.

Order of operations (important): badge FIRST, then C2PA-sign the badged
file. Signing before badging would invalidate the credential's hard
binding, because badging re-encodes the video.
"""
import subprocess
import tempfile
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MAX_NAME = 60

# Yoruba line is a PLACEHOLDER pending native-speaker review (Phase 0
# facilitator pre-test). Do not ship to farmers without that review.
BADGE_LINES = {
    "en": "AI-made - Approved by {name}",
    "yo_placeholder": "AI lo se e - {name} lo fowo si [Yoruba placeholder - native review pending]",
}


def badge_text(gate1_approver_name: str, verify_code: str) -> str:
    return f"AI-made - Approved by {gate1_approver_name} | Verify: {verify_code}"


def clean_name(name: str) -> str:
    """One printable line, at most MAX_NAME characters. Raises if nothing is left."""
    name = " ".join("".join(c if c.isprintable() else " " for c in name).split())
    if not name or len(name) > MAX_NAME:
        raise ValueError(f"approver name must be 1 to {MAX_NAME} printable characters")
    return name


def _drawtext(text: str, folder: Path, index: int, divisor: int, y: str) -> str:
    """Filter for one badge line.

    The text goes in a file and is drawn with expansion=none, so nothing in a
    person's name (quotes, %, :, commas) is ever read as an ffmpeg instruction.
    Long lines get a smaller font so they stay inside the frame.
    """
    name = f"line{index}.txt"
    (folder / name).write_text(text, encoding="utf-8")
    divisor = max(divisor, round(len(text) * 0.75))
    return (f"drawtext=fontfile={FONT}:textfile={name}:expansion=none:fontsize=w/{divisor}:"
            f"fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=8:x=(w-text_w)/2:y={y}")


def burn_badge(input_path: str, output_path: str, gate1_approver_name: str,
               verify_code: str) -> str:
    name = clean_name(gate1_approver_name)
    # Positions use frame width, not text height, because text height changes
    # with the letters in a name.
    lines = [
        (f"AI-made - Approved by {name}", 30, "h-w*0.185"),
        (f"Verify code: {verify_code}", 38, "h-w*0.125"),
        ("[Yoruba badge pending native review]", 38, "h-w*0.065"),
    ]
    input_path, output_path = str(Path(input_path).resolve()), str(Path(output_path).resolve())
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        vf = ",".join(_drawtext(text, Path(folder), i, size, y)
                      for i, (text, size, y) in enumerate(lines))
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", input_path, "-vf", vf,
             "-c:v", "libx264", "-crf", "20", "-preset", "medium",
             "-c:a", "copy", "-movflags", "+faststart", output_path],
            check=True, capture_output=True, text=True, cwd=folder)
    return output_path
