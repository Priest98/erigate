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
| Badge languages | English + Yoruba placeholder | Native-reviewed EN/HA/YO/IG/Pidgin |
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
- **Yoruba badge line is a placeholder** pending native-speaker review.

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

## Public demo: upload-to-check (site + demo API)

The public page (`site/index.html`, deployed to erigate.pages.dev) has two
ways to check: **upload a video** (primary) and **type the badge code**
(secondary). Uploads go to `POST /verify` on the demo API, which compares
the file with the demo registry and returns a plain verdict. The demo
registry holds test videos approved by test users only (demo entry
`AG-DEMO01`, Gate 1 "Dr. Test Agronomist", Gate 2 "Test Editor"). Uploads
are capped at 25 MB (client and server). If the demo API is unreachable,
the page says so plainly and points to the practice code.

The demo API runs on Render's free tier: slow CPU and an **ephemeral
disk**, so the registry is reseeded on restart. `tests/seed_demo.py`
pins the demo entry's code to `AG-DEMO01` on every seed, so the public
code never changes across restarts. (The code burned into the demo
video's badge and its C2PA manifest is the original random code from
publish time; registry lookups use `AG-DEMO01`.) Free-tier verifies
can take up to a minute; the page shows a patient "Checking your
video…" state instead of failing early.

### Restart the demo API + tunnel

The demo API address in the page is the `DEMO_API` constant near the top
of the script in `site/index.html` (a `?api=` URL parameter overrides it;
on localhost it defaults to `http://127.0.0.1:8791`). Quick-tunnel
addresses are ephemeral — they change on every restart.

```bash
# 1. Start the API (uses data/approval.db; seed via the normal
#    submit -> open -> Gate 1 -> open -> Gate 2 flow if the registry is empty)
.venv/bin/uvicorn app.main:app --port 8791

# 2. Expose it with a free Cloudflare quick tunnel
cloudflared tunnel --url http://localhost:8791
#    -> prints https://<random>.trycloudflare.com

# 3. Put that address in DEMO_API in site/index.html, rebuild the zip
#    (cd site && zip -j ../erigate-site.zip index.html), redeploy to
#    Cloudflare Pages, and test one upload end to end.
```

Note (16 Dec 2026): the build VM's egress proxy blocks
`api.trycloudflare.com` / argotunnel and SSH tunnels, so the quick tunnel
could not be started from that VM; the upload flow was verified
end-to-end locally (site on localhost + API on :8791, CORS preflight
from the erigate.pages.dev origin passes). Run step 2 from any machine
with normal egress, or create a named Cloudflare tunnel.

Production hosting (a stable API address, real login, rate limits,
narrowed CORS) is pilot work, not part of this demo.
