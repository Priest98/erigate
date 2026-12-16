"""Burned-in badge via ffmpeg drawtext.

Badge wording is board-limited: "AI-made — Approved by [named human]".
Never "verified advice". The badge is pixels, so it survives metadata
stripping on WhatsApp/TikTok re-upload.

Order of operations (important): badge FIRST, then C2PA-sign the badged
file. Signing before badging would invalidate the credential's hard
binding, because badging re-encodes the video.
"""
import subprocess
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Yoruba line is a PLACEHOLDER pending native-speaker review (Phase 0
# facilitator pre-test). Do not ship to farmers without that review.
BADGE_LINES = {
    "en": "AI-made - Approved by {name}",
    "yo_placeholder": "AI lo se e - {name} lo fowo si [Yoruba placeholder - native review pending]",
}


def badge_text(gate1_approver_name: str, verify_code: str) -> str:
    return f"AI-made - Approved by {gate1_approver_name} | Verify: {verify_code}"


def _escape_drawtext(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(":", "\\:")
            .replace("'", "\\'").replace("%", "\\%"))


def burn_badge(input_path: str, output_path: str, gate1_approver_name: str,
               verify_code: str) -> str:
    line1 = _escape_drawtext(f"AI-made - Approved by {gate1_approver_name}")
    line2 = _escape_drawtext(f"Verify code: {verify_code}")
    line3 = _escape_drawtext("[Yoruba badge pending native review]")
    # Three-line badge bar at bottom; font sizes scale with WIDTH so the
    # text fits vertical (9:16) video without overflowing the frame.
    vf = (
        f"drawtext=fontfile={FONT}:text='{line1}':fontsize=w/30:fontcolor=white:"
        f"box=1:boxcolor=black@0.7:boxborderw=10:x=(w-text_w)/2:y=h-text_h*4.4,"
        f"drawtext=fontfile={FONT}:text='{line2}':fontsize=w/38:fontcolor=white:"
        f"box=1:boxcolor=black@0.7:boxborderw=8:x=(w-text_w)/2:y=h-text_h*3.2,"
        f"drawtext=fontfile={FONT}:text='{line3}':fontsize=w/38:fontcolor=white:"
        f"box=1:boxcolor=black@0.7:boxborderw=8:x=(w-text_w)/2:y=h-text_h*1.6"
    )
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", input_path, "-vf", vf,
         "-c:v", "libx264", "-crf", "20", "-preset", "medium",
         "-c:a", "copy", "-movflags", "+faststart", output_path],
        check=True, capture_output=True, text=True)
    return output_path
