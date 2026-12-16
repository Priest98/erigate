"""Small made-up videos for tests/test_matching.py, generated with ffmpeg."""
import subprocess
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def advice_video(path: Path, dose: str = "2", tone: int = 440, bad_scene: bool = False) -> Path:
    """A 10 second video with a dose on screen and rising beeps as the sound."""
    vf = (f"drawtext=fontfile={FONT}:text='Apply {dose} bags per hectare':fontsize=30:fontcolor=white:"
          "box=1:boxcolor=black@0.6:x=(w-text_w)/2:y=600")
    if bad_scene:
        vf += ",drawbox=0:0:iw:ih:red:fill:enable='between(t,4,6)'"
    sound = f"aevalsrc='0.4*sin(2*PI*({tone}+60*floor(t))*t)*lt(mod(t,0.5),0.3)':s=44100"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "mandelbrot=s=480x854:r=20:start_scale=2",
         "-f", "lavfi", "-i", sound, "-t", "10", "-vf", vf, "-pix_fmt", "yuv420p",
         "-c:v", "libx264", "-c:a", "aac", str(path)], check=True)
    return path


def forward(path: Path, *extra: str) -> Path:
    """Imitate a messaging app: smaller, compressed, hidden data removed."""
    out = path.with_name(path.stem + "_fwd.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vf", "scale=352:-2", *extra, "-c:v", "libx264",
         "-b:v", "400k", "-c:a", "aac", "-b:a", "64k", "-map_metadata", "-1", str(out)], check=True)
    return out
