"""Detailed comparison of a forwarded copy with the approved video.

The fingerprint only says which approved video a copy looks like. This module
then compares the two, picture by picture and sound by sound, to find changes
such as a new dose on screen, a replaced scene or a different voice.

"no change found" is not proof that nothing changed: very small text, or a
change shorter than half a second, can be missed.

The limits were set on made-up 10 second videos (tests/samples.py shows the
kind) and computer speech, not on real WhatsApp forwards. Recheck them in the 100-video test:
  simulated forward 480p/400k    picture  9-13   sound 0.93
  forwarded twice, very low      picture 14-26   sound 0.79  (one test pattern: 107)
  dose changed, large text       picture 38-52
  dose changed, small text       picture 20-27
  one word or the voice changed                  sound below 0.35
"""
import json
import subprocess
from collections import deque

import numpy as np

WIDTH = 360              # frames are compared at this width, in grey
QUERY_FPS = 2            # how often the copy is sampled
REF_FPS = 6              # denser, so small timing shifts still line up
TILE = 12                # size of the patches compared, in pixels
PICTURE_OK = 18.0        # worst patch difference (0-255): up to here, no change
PICTURE_CHANGED = 30.0   # above this, changed; in between, unsure
AUDIO_RATE = 8000
SOUND_OK = 0.65          # lowest similarity in any half second (1 = same)
SOUND_CHANGED = 0.5
MAX_LENGTH_GAP = 0.5     # seconds
MAX_SECONDS = 600
TIMEOUT = 300


def _run(args: list[str]) -> bytes:
    return subprocess.run(args, capture_output=True, check=True, timeout=TIMEOUT).stdout


def _info(path: str) -> tuple[float, float, bool]:
    """Duration, width/height ratio, has sound."""
    data = json.loads(_run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration:stream=codec_type,width,height", "-of", "json", path]))
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    return (float(data["format"]["duration"]), video["width"] / video["height"],
            any(s["codec_type"] == "audio" for s in data["streams"]))


def _frames(path: str, fps: int, height: int):
    size = WIDTH * height
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", path, "-an", "-vf",
         f"fps={fps}:round=near,scale={WIDTH}:{height}:flags=area,gblur=sigma=1,format=gray",
         "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while len(raw := proc.stdout.read(size)) == size:
            yield np.frombuffer(raw, np.uint8).reshape(height, WIDTH).astype(np.float32)
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()


def _worst_patch(a: np.ndarray, b: np.ndarray) -> float:
    diff = np.abs(a - b)
    h, w = (diff.shape[0] // TILE) * TILE, (diff.shape[1] // TILE) * TILE
    return float(diff[:h, :w].reshape(h // TILE, TILE, w // TILE, TILE).mean(axis=(1, 3)).max())


_REF_CACHE: dict[tuple[str, int, int], list[np.ndarray]] = {}


def _ref_frames(approved: str, height: int) -> list[np.ndarray]:
    """Approved-video frames, cached: the same registry file is compared
    against many uploads, and decoding it every time dominates on slow
    free-tier CPUs. Keyed by path + mtime + height so a replaced file
    is re-read."""
    import os
    key = (approved, os.stat(approved).st_mtime_ns, height)
    if key not in _REF_CACHE:
        if len(_REF_CACHE) > 4:
            _REF_CACHE.clear()
        _REF_CACHE[key] = list(_frames(approved, REF_FPS, height))
    return _REF_CACHE[key]


def picture_difference(copy: str, approved: str, height: int) -> tuple[float, float, int]:
    """(worst patch difference, second where it happens, frames compared)."""
    step = REF_FPS // QUERY_FPS
    refs = _ref_frames(approved, height)
    worst = (0.0, 0.0)
    count = 0
    for i, frame in enumerate(_frames(copy, QUERY_FPS, height)):
        centre = i * step
        near = refs[max(0, centre - 2):centre + 3]
        if not near:
            break
        score = min(_worst_patch(frame, r) for r in near)
        worst = max(worst, (score, i / QUERY_FPS))
        count += 1
        if worst[0] > PICTURE_CHANGED:
            break  # verdict is already "changed"; stop decoding
    return (*worst, count)


_SOUND_CACHE: dict[tuple[str, int], np.ndarray] = {}


def _sound_map_cached(path: str) -> np.ndarray:
    import os
    key = (path, os.stat(path).st_mtime_ns)
    if key not in _SOUND_CACHE:
        if len(_SOUND_CACHE) > 4:
            _SOUND_CACHE.clear()
        _SOUND_CACHE[key] = _sound_map(path)
    return _SOUND_CACHE[key]


def _sound_map(path: str) -> np.ndarray:
    """Loudness (dB) over time in 20 pitch bands, one row every 20 ms."""
    pcm = np.frombuffer(_run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar",
                              str(AUDIO_RATE), "-f", "s16le", "-"]), np.int16) / 32768
    size, hop = 400, AUDIO_RATE // 50
    if len(pcm) < size:
        return np.zeros((0, 20))
    frames = np.lib.stride_tricks.sliding_window_view(pcm, size)[::hop] * np.hanning(size)
    power = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    edges = np.unique(np.geomspace(5, 170, 21).astype(int))
    bands = np.stack([power[:, a:b].mean(axis=1) for a, b in zip(edges[:-1], edges[1:])], axis=1)
    return 10 * np.log10(bands + 1e-9)


def sound_similarity(copy: str, approved: str) -> tuple[float, float]:
    """(lowest similarity in any half second, second where it happens)."""
    a, b = _sound_map(copy), _sound_map_cached(approved)
    window, step = 25, 5
    if len(a) < window or len(b) < window:
        return (1.0, 0.0) if len(a) == len(b) == 0 else (0.0, 0.0)
    a = a - np.percentile(a, 95)      # ignore overall volume
    b = b - np.percentile(b, 95)
    a, b = np.maximum(a, -45), np.maximum(b, -45)   # ignore what is too quiet to hear
    worst = (1.0, 0.0)
    for start in range(0, min(len(a), len(b)) - window + 1, step):
        part = a[start:start + window]
        best = -1.0
        for shift in range(-5, 6):    # up to 100 ms of timing shift
            s = start + shift
            if s < 0 or s + window > len(b):
                continue
            other = b[s:s + window]
            gap = np.abs(part - other).mean()
            best = max(best, 1 - gap / 12)
        worst = min(worst, (best, start / 50))
        if worst[0] < SOUND_CHANGED:
            break  # verdict is already "changed"
    return worst


def compare(copy: str, approved: str) -> tuple[str, list[str]]:
    """("no change found" | "unsure" | "changed", reasons)."""
    length, ratio, sound = _info(copy)
    ref_length, ref_ratio, ref_sound = _info(approved)
    if max(length, ref_length) > MAX_SECONDS:
        return "unsure", ["too long to compare"]
    if abs(ratio / ref_ratio - 1) > 0.02:
        return "changed", ["different picture shape"]
    if abs(length - ref_length) > MAX_LENGTH_GAP:
        return "changed", ["different length"]

    changed, unsure = [], []
    score, at, count = picture_difference(copy, approved, round(WIDTH / ref_ratio / 2) * 2)
    if count < int(length * QUERY_FPS) - 2:
        unsure.append("some of the picture could not be read")
    if score > PICTURE_CHANGED:
        changed.append(f"picture changed near {at:.0f}s")
    elif score > PICTURE_OK:
        unsure.append(f"picture not clear enough near {at:.0f}s")
    if sound != ref_sound:
        changed.append("sound added or removed")
    elif sound:
        score, at = sound_similarity(copy, approved)
        if score < SOUND_CHANGED:
            changed.append(f"sound changed near {at:.0f}s")
        elif score < SOUND_OK:
            unsure.append(f"sound not clear enough near {at:.0f}s")
    if changed:
        return "changed", changed
    return ("unsure", unsure) if unsure else ("no change found", [])
