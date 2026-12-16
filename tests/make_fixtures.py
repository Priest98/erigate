"""Generate everything the test suite needs, from a fresh clone.

No committed secrets, no private media:

  * Synthetic test videos (ffmpeg lavfi) -> media/fixtures/
      soil.mp4       - patterned "soil explainer" stand-in (submission 1/2)
      other.mp4      - visually distinct pattern (submission 3)
      unrelated.mp4  - third pattern, never submitted (negative control)
  * Throwaway ES256 test certificate (openssl) -> certs/local/
      Generated ONLY if certs/es256.pem is absent (fresh clone) or with
      --cert. The key is a local test key (FOR TESTING_ONLY); signatures
      validate as Valid, never Trusted. To use it, point the signer at it:
          ERIGATE_CERT_CHAIN=certs/local/es256.pub \
          ERIGATE_PRIVATE_KEY=certs/local/es256.pem \
          .venv/bin/python tests/run_e2e.py
      run_e2e.py does this automatically when certs/es256.pem is missing.

Usage: .venv/bin/python tests/make_fixtures.py [--cert] [--force]
Requires: ffmpeg and openssl on PATH.
"""
import argparse
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
FIXTURES = BASE / "media" / "fixtures"
CERTS = BASE / "certs"
LOCAL_CERTS = CERTS / "local"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True)


def make_video(path: Path, *, hue: int, label: str, pattern: str):
    """10s 720x1280 synthetic video: moving test pattern + label + tone.

    Distinct hue/pattern/label per video so pHash fingerprints differ
    the way distinct real videos would.
    """
    if pattern == "testsrc2":
        src = f"testsrc2=size=720x1280:rate=25:duration=10"
        vf = f"hue=h={hue},drawtext=fontfile={FONT}:text='{label}':fontsize=42:fontcolor=white:box=1:boxcolor=black@0.6:x=(w-text_w)/2:y=60"
    elif pattern == "gradients":
        src = "gradients=size=720x1280:rate=25:duration=10:nb_colors=4"
        vf = f"hue=h={hue},drawtext=fontfile={FONT}:text='{label}':fontsize=42:fontcolor=white:box=1:boxcolor=black@0.6:x=(w-text_w)/2:y=60"
    else:  # mandelbrot
        src = "mandelbrot=size=720x1280:rate=25"
        vf = f"trim=duration=10,hue=h={hue},drawtext=fontfile={FONT}:text='{label}':fontsize=42:fontcolor=white:box=1:boxcolor=black@0.6:x=(w-text_w)/2:y=60"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", src,
         "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
         "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23",
         "-c:a", "aac", "-shortest", str(path)])


def make_cert():
    """Throwaway CA + ES256 leaf, following certs/README.md's pattern
    (with an Organization attribute, unlike es256_no_org)."""
    LOCAL_CERTS.mkdir(parents=True, exist_ok=True)
    tmp = LOCAL_CERTS / "_tmp"
    tmp.mkdir(exist_ok=True)
    subj_ca = ("/C=NG/ST=Kwara/L=Ilorin/O=EriGate Test CA"
               "/OU=FOR TESTING_ONLY/CN=EriGate Test Intermediate CA")
    subj_leaf = ("/C=NG/ST=Kwara/L=Ilorin/O=EriGate Test Signer"
                 "/OU=FOR TESTING_ONLY/CN=EriGate Test Signing Cert")
    run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout",
         "-out", str(tmp / "ca.key")])
    run(["openssl", "req", "-new", "-x509", "-key", str(tmp / "ca.key"),
         "-days", "3650", "-out", str(tmp / "ca.pem"), "-subj", subj_ca,
         "-addext", "basicConstraints=critical,CA:TRUE",
         "-addext", "keyUsage=critical,keyCertSign,cRLSign"])
    run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout",
         "-out", str(tmp / "leaf.key")])
    run(["openssl", "req", "-new", "-key", str(tmp / "leaf.key"),
         "-out", str(tmp / "leaf.csr"), "-subj", subj_leaf])
    ext = tmp / "leaf.ext"
    ext.write_text(
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature\n"
        "extendedKeyUsage=emailProtection\n")
    run(["openssl", "x509", "-req", "-in", str(tmp / "leaf.csr"),
         "-CA", str(tmp / "ca.pem"), "-CAkey", str(tmp / "ca.key"),
         "-CAcreateserial", "-days", "3650", "-sha256",
         "-out", str(tmp / "leaf.pem"), "-extfile", str(ext)])
    run(["openssl", "pkcs8", "-topk8", "-nocrypt", "-in", str(tmp / "leaf.key"),
         "-out", str(LOCAL_CERTS / "es256.pem")])
    chain = (tmp / "leaf.pem").read_text() + (tmp / "ca.pem").read_text()
    (LOCAL_CERTS / "es256.pub").write_text(chain)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    print(f"Throwaway test cert written to {LOCAL_CERTS}/ (FOR TESTING_ONLY)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cert", action="store_true",
                    help="generate the throwaway cert even if certs/es256.pem exists")
    ap.add_argument("--force", action="store_true",
                    help="regenerate videos even if present")
    args = ap.parse_args()

    FIXTURES.mkdir(parents=True, exist_ok=True)
    videos = {
        "soil.mp4": dict(hue=0, label="Soil layers explainer", pattern="testsrc2"),
        "other.mp4": dict(hue=120, label="Consistency explainer", pattern="gradients"),
        "unrelated.mp4": dict(hue=240, label="Unrelated video", pattern="mandelbrot"),
    }
    for name, kw in videos.items():
        path = FIXTURES / name
        if path.exists() and not args.force:
            print(f"exists, skipping: {path}")
            continue
        make_video(path, **kw)
        print(f"wrote {path}")

    if args.cert or not (CERTS / "es256.pem").exists():
        make_cert()
    else:
        print("certs/es256.pem present; skipping cert generation (use --cert to force)")

    print("\nFixtures ready. Run the suite with:")
    print("  .venv/bin/python tests/run_e2e.py")


if __name__ == "__main__":
    main()
