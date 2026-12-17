# Week 1 Prototype — End-to-End Test Report

Run: 16 Dec 2026 · Total wall time: 101.1s · Badge+sign+register: 37.0s

> **Correction, added later.** This is the original run. Its approvers were
> made-up test users. At the time, the API counted review time from when a video
> was submitted, so waiting was included, not only review. It now counts from when
> the reviewer opens the video. "Cropped" means the picture edges only.

## Scenario results

| Step | Result |
|---|---|
| submit-1 | id=sub_e806e44f9e4f |
| self-approve-blocked | HTTP 403 (expect 403) |
| gate1-edit | edit_request recorded (simulated review 420s) |
| resubmit-1 | creator resubmitted corrected cut |
| gate1-approve | approved (simulated review 360s) |
| gate2-approve-publish | published; badge+sign+register took 37.0s |
| registry-1 | verify_code=AG-DO286X; c2pa_state=Valid |
| submit-2-rejected | Gate 1 reject -> status rejected |
| submit-3-published | Gate 2 edit loop completed; published |
| verify-original | verdict=approved original score=0.0 c2pa=Valid |
| verify-whatsapp | verdict=approved original score=1.0 c2pa=no_manifest_or_error |
| verify-screenshot | verdict=approved original score=4.0 |
| verify-cropped | verdict=similar but changed score=0.0 |
| verify-unrelated | verdict=not in registry score=19.0 |
| code-lookup | AG-DO286X resolves to gate1=Dr. Test Agronomist |
| stats | {"submissions_total": 3, "published": 2, "decisions_total": 8, "approvals": 5, "edit_requests": 2, "rejections": 1, "edit_rate": 0.25, "rejection_rate": 0.125, "approval_rate": 0.625, "median_review_seconds": 290.0, "mean_review_seconds": 321.25, "rubber_stamp_risk_flag": false, "note": "Board kill criterion: median review <10s with zero edits/rejections = oversight claim fails."} |
| audit | 8 decisions exported to data/audit_export.json |

## Adversarial verification (published video #1)

| Transform | Verdict | Match score (median Hamming, 0=identical) | C2PA state |
|---|---|---|---|
| signed original | approved original | 0.0 | Valid |
| whatsapp-sim (480p, metadata stripped) | approved original | 1.0 | no_manifest_or_error |
| screenshot frame (PNG) | approved original | 4.0 | n/a (image) |
| center-crop 70% + re-encode | similar but changed | 0.0 | no_manifest_or_error |
| unrelated video | not in registry | 19.0 | no_manifest_or_error |

## Oversight-quality stats (board-required)

- Submissions: 3 · Published: 2
- Decisions: 8 (approvals 5, edit requests 2, rejections 1)
- Edit rate: 0.25 · Rejection rate: 0.125
- Median review time: 290.0s (simulated human durations — see disclosure)
- Rubber-stamp risk flag: False

## Disclosures

- Review durations in this test are simulated (decisions backdated to plausible human review times: 200–510s) so median review time is meaningful; the API itself computes review time from real timestamps in live use.
- C2PA signing uses the CAI test certificate: signatures validate as Valid (intact) but not Trusted. Trusted status requires conformance + trust-list cert — see CONFORMANCE_CHECKLIST.md.
- WhatsApp simulation = 480p re-encode at 400 kbps with metadata stripped; real WhatsApp behaviour varies by client/version and must be measured on real forwards in Phase 0.
- Fingerprint thresholds (approved ≤6, similar ≤14 median Hamming distance) are calibrated on this small test set only; the 100-video adversarial benchmark in Weeks 9–10 must re-calibrate them.
- Yoruba badge line is a placeholder pending native-speaker review.

## Independent validation (c2patool 0.29.1, official CAI CLI)

Signed output validated independently of the signing SDK:

- `validation_state: Valid`
- Success: `claimSignature.insideValidity`, `claimSignature.validated`, `assertion.hashedURI.match` (x4), `assertion.bmffHash.match`
- Failure: `signingCredential.untrusted` — expected with the CAI test certificate; resolves only via C2PA Conformance + trust-list certificate (see CONFORMANCE_CHECKLIST.md)
- Full JSON: `data/c2patool_validation.json`
- Manifest contains: `c2pa.actions.v2` (created, digitalSourceType=trainedAlgorithmicMedia; edited — badge render), `org.approvalgate.approvals` (dual-gate record), 1 ingredient (pre-badge original, parentOf)

> **Correction, 17 Dec 2026.** The first `data/c2patool_validation.json` came from the initial simulation run, which used simulated approval times: its manifest showed the Gate 1 expert deciding at 16:37 UTC, after the Gate 2 editor at 16:25 UTC — an order EriGate's own rules forbid. That file has been replaced with a c2patool 0.29.1 result from a fresh run on current `main` (17 Dec 2026, verify code AG-SKIG6Z): `validation_state: Valid`, the only failure is `signingCredential.untrusted` (test certificate), and the approval times are real and sequential — Gate 1 at 06:58:57.289 UTC, Gate 2 at 06:58:57.340 UTC. The end-to-end test still simulates review *durations* for the oversight stats (disclosed above); the decision timestamps in the signed manifest are the real wall-clock times of the run.
