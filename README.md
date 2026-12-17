# EriGate — Week 1 Prototype

Approval-first provenance for AI-made videos: dual human approval before
publishing, C2PA signing at approval, burned-in badge, and a fingerprint
registry that survives WhatsApp forwarding. Built 16 Dec 2026 for Adam
Olayinka's Phase 0 (board decision A-modified; viability verdict: adopt
C2PA signing + fingerprinting, build only the dual-approval layer +
low-bandwidth verification).

## What it does

```
Creator submits video + script
  -> Gate 1 (independent content expert): approve / edit_request / reject
       records source, version, uncertainty (board condition 3)
  -> Gate 2 (separate editor): approve / edit_request / reject
       creator can NEVER approve own work, and Gate 2 must be a
       different person from Gate 1 (403, separation of duties)
  -> On Gate 2 approval, automatically:
       1. burn badge "AI-made - Approved by [Gate 1 approver]" + verify code
       2. C2PA-sign the badged MP4 (AI-generation assertion + dual-gate
          approval assertion + pre-badge original as ingredient)
       3. fingerprint (multi-frame pHash, full + center-crop variants)
       4. register fingerprint + approval metadata in SQLite
Anyone can verify a forwarded copy: POST /verify returns one of
  "approved original"       the exact approved file
  "matches approved video"  a re-compressed copy, no change found
  "similar, not confirmed"  poor quality, or only a screenshot
  "similar but changed"     picture, sound, length or shape differs
  "not in registry"
or look up the short code printed on the badge: GET /registry/{code}
```

Badge is burned **before** signing (signing last keeps the credential's
hard binding valid). C2PA proves who approved the content and that it has
not changed since signing — never that the advice is true. Badge wording
is board-limited: "AI-made — Approved by [named human]", never
"verified advice".

## Stack (adopted vs built)

| Layer | Choice | Adopted / built |
|---|---|---|
| C2PA signing + validation | Official CAI `c2pa-python` 0.39.1 (c2pa-rs bindings); `c2patool` 0.29.1 for independent validation | Adopted |
| Signing certificate | CAI test cert (ES256, FOR TESTING_ONLY) | Adopted (test only) |
| Fingerprint | Multi-frame 64-bit DCT pHash, full + center-crop variants | Built (ISCC is the production target) |
| Badge | ffmpeg drawtext, width-scaled 3-line bar | Built |
| Approval workflow + registry + stats | FastAPI + SQLite | Built |

## Run it

```bash
cd ~/workspace/provenance-prototype
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8791
# dashboard: http://localhost:8791/   stats: /stats   audit: /audit/export
```

Demo flow (headers carry demo identity: `X-User-Id`, `X-User-Name`, `X-Role`):

```bash
# 1. Creator submits
curl -X POST localhost:8791/submissions \
  -H "X-User-Id: creator-adam" -H "X-User-Name: Adam Olayinka" -H "X-Role: creator" \
  -F title="Soil timing explainer" -F script="..." -F ai_tools="Veo 3 via Google Flow" \
  -F source_reference="Extension timing guidance" -F soil_group="Guinea savanna - sandy loam" \
  -F video=@video.mp4
# 2. Gate 1 (agronomist) opens the video, which starts the review clock, then approves
curl localhost:8791/submissions/<id>/video -o review.mp4 \
  -H "X-User-Id: gate1-agronomist" -H "X-Role: gate1"
curl -X POST localhost:8791/submissions/<id>/gate1 \
  -H "X-User-Id: gate1-agronomist" -H "X-User-Name: Dr. Test Agronomist" -H "X-Role: gate1" \
  -H "Content-Type: application/json" \
  -d '{"decision":"approve","source":"Extension timing guidance","version":"v2","uncertainty":"timing varies with rainfall onset"}'
# 3. Gate 2 (a different person) opens and approves -> badge + sign + register
curl localhost:8791/submissions/<id>/video -o review.mp4 \
  -H "X-User-Id: gate2-editor" -H "X-Role: gate2"
curl -X POST localhost:8791/submissions/<id>/gate2 \
  -H "X-User-Id: gate2-editor" -H "X-User-Name: Test Editor" -H "X-Role: gate2" \
  -H "Content-Type: application/json" -d '{"decision":"approve"}'
# 4. Verify a forwarded copy / look up a badge code
curl -X POST localhost:8791/verify -F file=@forwarded.mp4
curl localhost:8791/registry/AG-XXXXXX
# 5. Oversight-quality stats + audit export
curl localhost:8791/stats
curl localhost:8791/audit/export
```

Full automated test (3 submissions, adversarial transforms, stats):

```bash
.venv/bin/python tests/run_e2e.py   # writes tests/output/TEST_REPORT.md
tools/c2patool/c2patool media/signed_<id>.mp4   # independent validation
```

## Running the tests

From a fresh clone, everything the suite needs is generated locally —
no committed secrets, no private media (requires `ffmpeg` and
`openssl` on PATH):

```bash
make setup      # create .venv and install requirements
make test       # generate fixtures, then run the end-to-end suite
```

Or step by step:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/make_fixtures.py   # synthetic videos -> media/fixtures/;
                                          # throwaway ES256 test cert -> certs/local/
                                          # (only if certs/es256.pem is absent)
.venv/bin/python tests/run_e2e.py         # writes tests/output/TEST_REPORT.md
.venv/bin/python -m unittest tests.test_rules      # two-person rule, review time
.venv/bin/python -m unittest tests.test_matching   # changed advice, badge names
```

`tests/run_e2e.py` prefers the original reel videos when present and
falls back to the synthetic fixtures in `media/fixtures/` otherwise.
If `certs/es256.pem` is absent (fresh clone), `make_fixtures.py`
generates a throwaway test certificate under `certs/local/`; point the
signer at it with `ERIGATE_CERT_CHAIN` / `ERIGATE_PRIVATE_KEY`
(see `app/signing.py`). Test certificates produce signatures that
validate as Valid, never Trusted.

## Test results (16 Dec 2026 — see TEST_REPORT.md)

This is the first run. Since then a compressed copy returns "matches approved
video" and a screenshot "similar, not confirmed"; only the exact file returns
"approved original".

- Dual-gate flow incl. edit loops and a Gate 1 rejection: **pass**
- Creator self-approval blocked (HTTP 403): **pass**
- C2PA: signed MP4 validates **Valid** in both c2pa-python Reader and
  independent c2patool 0.29.1 (`claimSignature.validated`,
  `assertion.bmffHash.match`); only failure is
  `signingCredential.untrusted` — expected for the test certificate
- WhatsApp simulation (480p, 400 kbps, metadata stripped): registry
  verdict **approved original** (C2PA manifest stripped, as expected —
  badge + registry carry the proof)
- Screenshot frame: **approved original** · Center-crop 70%:
  **similar but changed** · Unrelated video: **not in registry**
- Oversight stats: edit rate 0.25, rejection rate 0.125, median review
  290s (simulated human durations in test)
- Badge + sign + register pipeline: ~34s for a 16.5s vertical video

## Prototype vs production

| Aspect | Prototype (now) | Production (Phase 0 target) |
|---|---|---|
| Signing trust | Test cert: Valid, **not Trusted** | C2PA Conformance Level 1 + SSL.com trust-list cert (see CONFORMANCE_CHECKLIST.md) |
| Fingerprint | pHash (full + crop variants) | ISCC + TrustMark/descriptor union; 100-video benchmark recalibration |
| Auth | Demo headers | Real accounts, approver credentialing, conflict rules |
| Verification UX | API + code lookup | Low-bandwidth page + WhatsApp lookup path |
| Badge languages | English only | Native-reviewed EN/HA/YO/IG/Pidgin |
| Registry | SQLite, hashes + approval metadata only | Hosted registry, revocation/correction flow |
| Governance | Roles enforced in code | Approver panel, liability terms, correction policy with partner |

## Known limits (honest)

- **Review time** is counted from when the reviewer opens the video to the
  decision. It does not prove they watched it.
- **Two-person rule** compares the IDs sent with each request. Until there is
  a real login, someone can still pretend to be two people.
- **Test-cert trust:** validators show the signer as untrusted until
  conformance + trust-list cert land. The field test must not depend on
  Trusted status (registry + badge carry proof meanwhile).
- **Fingerprint recovery:** published benchmarks recover ~65–69% of
  transformed copies; this prototype's perfect scores reflect flat
  graphic test content and a 2-entry registry. Heavy crops, re-edits,
  screen recordings and audio-only forwards will score worse — hence
  tiered verdicts, never "always verifiable". The Weeks 9–10 100-video
  benchmark must recalibrate thresholds (currently close ≤6,
  similar ≤14 median Hamming distance).
- **"Matches approved video" is not proof.** The check compares picture and
  sound, but can miss very small text or a change shorter than half a second.
  Its limits were set on made-up videos and need real WhatsApp forwards.
  Checking the words against the approved script (OCR/ASR) is future work.
- **WhatsApp simulation** is an ffmpeg approximation (480p/400 kbps,
  metadata stripped); real client behaviour varies and must be measured
  on real forwards.
- **Humans are the critical path:** approver panel + farmer groups need
  an institutional partner; the software does not solve recruitment.
- **The badge is in English only.** Other languages need a native speaker to
  review the wording first.

## Files

```
app/main.py        FastAPI app (workflow, stats, audit, verify, dashboard)
app/db.py          SQLite schema + audit log
app/signing.py     C2PA manifest + signing + validation (c2pa-python)
app/badge.py       ffmpeg burned-in badge
app/fingerprint.py pHash fingerprinting: finds which video a copy looks like
app/compare.py     picture and sound comparison: finds changes
tests/run_e2e.py   end-to-end test -> tests/output/TEST_REPORT.md
tests/test_rules.py     two-person rule and review time
tests/test_matching.py  changed advice and badge names
tests/make_fixtures.py  synthetic test videos + throwaway test cert
Makefile           setup / fixtures / test / run targets
LICENSE            Apache License 2.0
certs/             CAI test certificate (FOR TESTING_ONLY)
tools/c2patool/    official CAI CLI v0.29.1 (independent validation)
data/              SQLite DB, audit export, c2patool validation JSON
media/             originals, badged + signed outputs, adversarial copies
CONFORMANCE_CHECKLIST.md  path from test cert to Trusted signing
TEST_REPORT.md     test evidence
```

## Licence

Apache License 2.0 — see [LICENSE](LICENSE). Copyright 2026
Abdulrasaq Adam Olayinka and EriGate contributors.

## Conformance next steps (summary)

Critical path: CAC registration → C2PA Conformance expression of
interest → legal agreement → intake (Backend, Level 1, video/mp4) →
security architecture document → sample MP4 + crJSON → review → Notice
of Conformance → SSL.com free Level 1 certificate → swap cert, verify
Trusted. Biggest blocker: Turaab Technology is not yet CAC-registered
(EoI requires legal name as on business registration; SSL.com OV
verifies registration). Interim: hosted signing (eSigner $90/mo) gives
Trusted status with vendor as signer-of-record. Full detail:
CONFORMANCE_CHECKLIST.md. Nothing has been filed externally.

## Public demo

The page (`site/index.html`, at erigate.pages.dev) lets anyone upload a video,
try a checked or changed sample, or type the demo code `AG-DEMO01`. It talks to
the demo checker at erigate-demo-api.onrender.com.

- **The public server only checks videos.** There is no login yet, so approval
  routes, records and statistics are closed. This is on by default on Render;
  elsewhere set `ERIGATE_CHECK_ONLY=1`.
- **Uploads** are limited to 25 MB and deleted after the check.
- **The checker address is fixed in the page**, so a link cannot point it at a
  server that gives false answers.
- **The demo video** is approved by made-up test users. `demo/seed_demo.py`
  creates it, and the two samples, each time the server starts.
- The free server sleeps when idle, so the first check can take a minute.

Run it on your own computer, then open `site/index.html` from a local server on
port 8799:

```bash
.venv/bin/python tests/make_fixtures.py    # makes a test certificate
export ERIGATE_CERT_CHAIN=certs/local/es256.pub ERIGATE_PRIVATE_KEY=certs/local/es256.pem
.venv/bin/python demo/seed_demo.py
ERIGATE_CHECK_ONLY=1 .venv/bin/uvicorn app.main:app --port 8791
python3 -m http.server 8799 -d site
```

Real use still needs login, rate limits and paid hosting.
