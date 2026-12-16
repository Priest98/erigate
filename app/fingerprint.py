"""Perceptual fingerprinting for the registry (soft binding).

Approach (adopted, documented): multi-frame 64-bit DCT pHash.
  * Sample N frames evenly across the video with ffmpeg.
  * For each frame: grayscale -> resize 32x32 -> 2D DCT -> top-left 8x8
    low-frequency coefficients -> bit = coeff > median. 64-bit hash.
  * A video fingerprint = list of per-frame hashes.
  * Matching: for each query frame hash, min Hamming distance to the entry's
    frame hashes; score = median of those minima.
        score <= 6   -> close match
        score <= 14  -> loose match
        otherwise    -> not in registry
  * A match here only finds WHICH approved video a copy looks like. It never
    decides that a copy is unchanged; app/compare.py checks that.

Why not ISCC in v0.1: ISCC is the standards-aligned choice (only open
fingerprint on C2PA's soft-binding list) and is the production target.
pHash is used here because it has zero extra dependencies and its behaviour
is transparent for the Week-1 benchmark; the registry schema stores hashes
as opaque hex strings so ISCC codes can replace them without migration.
Published benchmarks (Oct 2026 soft-binding study): best permissive
fingerprint ~65% detection of transformed copies at strict false-match
rates; watermark+fingerprint union ~69%. This prototype therefore promises
tiered verdicts, never cryptographic certainty from a fingerprint match.
"""
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

FRAME_COUNT = 8
APPROVED_MAX_DIST = 6
SIMILAR_MAX_DIST = 14


def _dct_matrix(n: int = 32) -> np.ndarray:
    m = np.zeros((n, n))
    for k in range(n):
        for i in range(n):
            m[k, i] = np.cos(np.pi * k * (2 * i + 1) / (2 * n)) * (np.sqrt(1 / n) if k == 0 else np.sqrt(2 / n))
    return m


_DCT = _dct_matrix()


def phash_image(img: Image.Image) -> int:
    g = img.convert("L").resize((32, 32), Image.LANCZOS)
    px = np.asarray(g, dtype=np.float64)
    dct = _DCT @ px @ _DCT.T
    low = dct[:8, :8]
    med = np.median(low)
    bits = (low > med).flatten()
    h = 0
    for b in bits:
        h = (h << 1) | int(b)
    return h


def _probe_duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def _center_crop(img: Image.Image, frac: float = 0.7) -> Image.Image:
    w, h = img.size
    cw, ch = int(w * frac), int(h * frac)
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    return img.crop((x0, y0, x0 + cw, y0 + ch))


def extract_frame_hashes(video_path: str, frame_count: int = FRAME_COUNT) -> dict[str, list[int]]:
    """Two hash variants per frame: full frame and center-70% crop.

    Registering both variants makes matching robust to the common
    crop-and-repost transform (a cropped copy's full-frame hash matches
    the registered crop-variant hash). Production would use ISCC +
    descriptor embeddings for the same purpose.

    Speed: one sequential ffmpeg pass at 160px wide (pHash only needs
    32x32), instead of one full-resolution seek per frame. On slow
    free-tier CPUs the old version took ~10x longer and timed out.
    """
    duration = _probe_duration(video_path)
    full: list[int] = []
    crop: list[int] = []
    fps = frame_count / max(duration, 0.1)
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", video_path,
             "-vf", f"fps={fps:.6f},scale=160:-2:flags=area",
             "-frames:v", str(frame_count), str(Path(td) / "f%02d.png")],
            check=True, capture_output=True)
        for frame in sorted(Path(td).glob("f*.png")):
            with Image.open(frame) as img:
                full.append(phash_image(img))
                crop.append(phash_image(_center_crop(img)))
    if not full:
        raise ValueError(f"no frames could be read from {video_path}")
    return {"full": full, "crop70": crop}


def hash_image_file(image_path: str) -> int:
    with Image.open(image_path) as img:
        return phash_image(img)


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def _score_lists(query_hashes: list[int], entry_hashes: list[int]) -> float:
    if not query_hashes or not entry_hashes:
        return 64.0
    mins = [min(hamming(q, e) for e in entry_hashes) for q in query_hashes]
    return float(np.median(mins))


def match_score(query: dict[str, list[int]], entry: dict[str, list[int]]) -> tuple[float, str]:
    """Best (lowest) median-Hamming score across variant pairings.

    Returns (score, pairing). Pairings: "full-full" (same framing),
    "cross-crop" (one side is a center-cropped version of the other).
    A cross-crop match means the framing changed — the badge itself may
    have been cropped out — so it can never be a close match.
    """
    full_full = _score_lists(query.get("full", []), entry.get("full", []))
    cross = min(
        _score_lists(query.get("full", []), entry.get("crop70", [])),
        _score_lists(query.get("crop70", []), entry.get("full", [])),
    )
    if full_full <= cross:
        return full_full, "full-full"
    return cross, "cross-crop"


def match_level(score: float, pairing: str = "full-full") -> str:
    if score <= APPROVED_MAX_DIST and pairing == "full-full":
        return "close"
    if score <= SIMILAR_MAX_DIST:
        return "loose"
    return "none"


def to_hex(hashes: dict[str, list[int]]) -> dict[str, list[str]]:
    return {k: [f"{h:016x}" for h in v] for k, v in hashes.items()}


def from_hex(hexes: dict[str, list[str]]) -> dict[str, list[int]]:
    return {k: [int(h, 16) for h in v] for k, v in hexes.items()}
