# C2PA Conformance-Filing Checklist — Solo Nigerian Founder

**Applicant:** Adam Olayinka, Turaab Technology (not yet CAC-registered at time of writing)
**Product:** Backend claim generator — signs AI-made MP4 videos with C2PA Content Credentials only after dual human approval (independent expert + separate editor; creator cannot self-approve), built on `c2pa-rs` / `c2pa-python`
**Target filing:** Generator Product, **Backend** implementation class, **Assurance Level 1**, media type `video/mp4` (claim generation; claim validation only if the backend opens signed ingredients)
**Prepared:** 16 December 2026, from official CAI/C2PA and SSL.com sources read that day (see §6). Nothing has been submitted and no accounts have been created — this is a preparation checklist only.

---

## 1. Current status: Valid, but not Trusted — what that means

The prototype signs with a **test/development certificate** (the kind shipped with the C2PA SDKs). That produces credentials that are cryptographically sound but not recognised by public validators. The distinction, plainly:

| Validator verdict | What it means | Your prototype today |
|---|---|---|
| **Valid** | The signature checks out and the file has not changed since signing. Pure maths — no external authority needed. | ✅ Yes — test-cert signatures validate as Valid (`claimSignature.validated`) |
| **Trusted** | Valid **and** the signing certificate chains to a certificate authority on the C2PA Trust List, issued to a product on the Conforming Products List. | ❌ No — test certs report `signingCredential.untrusted`; Adobe Inspect-style tools show "Unrecognized" signer |
| **Invalid** | Something failed — e.g. the file was edited after signing, so its hash no longer matches. | Only if a signed file is tampered with (correct behaviour) |

In everyday terms: a test certificate is like signing a letter with a pen anyone could buy. The signature is real and tampering is detectable, but no authority vouches for *who* held the pen. **Trusted** status is the padlock: a recognised CA issued the certificate to your listed product after the C2PA reviewed how your product protects its signing key.

Two consequences to keep in mind:

- **Trusted ≠ true.** Even a Trusted credential only proves *who signed which claims about which exact bytes*. It does not prove the claims are correct. That is exactly why the dual-approval gate exists — C2PA faithfully records "Dr X approved this"; the gate makes the statement meaningful.
- **Trusted status is not required to run the field test.** The burned-in badge and the fingerprint registry carry the proof for WhatsApp-forwarded copies (WhatsApp strips embedded C2PA metadata on re-encode anyway). Trusted C2PA is the upgrade for intact files and public validators (CAI Verify, Adobe Inspect, platform ingestion). Never make the pilot depend on it.

**Goal of this checklist:** move from test certificate → Conforming Products List record → trust-list claim-signing certificate in your own name (Turaab Technology as the certificate Organization, your product as Common Name), so validators show **Trusted**.

---

## 2. Step-by-step filing checklist

The C2PA Conformance Program is at **version 0.2** (upgraded mid-2026; program opened June 2025). It covers three roles — generator products, validator products, certificate authorities — each with a **separate legal agreement**. You are filing as a **generator product** only. (If your public verification page later validates credentials as a standalone product, that needs its own separate validator application; validating signed *ingredients* inside the generator does not.)

There is **no C2PA application fee** for the listing itself (per the Program document, as reported in secondary coverage — confirm at filing time). The costs are your time, the certificate (free at Level 1 via SSL.com — see Step 7), and key storage (see §4).

### Phase 0 — Pre-flight (do these first; they decide everything else)

- [ ] **Resolve the legal-entity question before anything else** (see §4, Blocker 1). The Expression of Interest asks for your "Legal organization name as registered with your jurisdiction" and instructs: enter it "exactly as it appears on your business registration, not a trade name or mailing address." Turaab Technology is not yet CAC-registered. **Do not file the Expression of Interest with an unregistered name and hope** — the name flows into the legal agreement, the public conformance record, and the certificate subject (O field), and SSL.com will separately run Organization Validation against it.
- [ ] Email **conformance@c2pa.org** (the program's published contact) with a short pre-check: solo founder in Nigeria, CAC business-name registration (sole proprietorship) vs. limited company — which entity forms are acceptable for a generator-product applicant, and is a Nigerian (NG) applicant unproblematic? Get the answer in writing before filing.
- [ ] In parallel, ask SSL.com support the same question for OV on a C2PA claim-signing certificate: will a CAC business-name registration + government registry listing + verified phone callback pass, or is incorporation required?
- [ ] Freeze the product scope for the filing: claim generation for `video/mp4` only (add `video/quicktime` only if you genuinely sign MOV). Every media type you assert requires sample evidence (Step 5), so assert the minimum you truly support.
- [ ] Decide the certificate subject values now, because they must match across the intake form, security document, and CSR:
  - **CN (Common Name):** user-facing product name, e.g. the approval-gate product's public name.
  - **O (Organization):** exact legal name as registered (e.g. "Turaab Technology" *only once that is the registered name*).
  - **C (Country):** `NG`.
  - **OU:** optional — leave blank/N/A for a solo operation.
- [ ] Confirm the implementation is actually complete and signing MP4s end-to-end with the test certificate. The Implementer's Guide states: "This guide assumes your implementation is complete and ready for evaluation." Filing with a half-built signer wastes a review cycle.

### Step 1 — Expression of Interest

- [ ] Submit the **Expression of Interest form** linked from https://c2pa.org/conformance (Google Form). Fields: contact email; legal organization name as registered; legal business address; product type — select **Generator Product**.
- [ ] Use a durable contact email you control long-term (this becomes the program's channel for the legal agreement, intake link, and review questions).
- [ ] Keep a copy/screenshot of exactly what you submitted (names and addresses must match every later step character-for-character).

### Step 2 — Legal agreement

- [ ] Sign the C2PA legal agreement via the **Linux Foundation's document-signing service** when C2PA sends it. It must be signed by an **authorized officer** of the company — as a solo founder, that is you, but the signatory identity must match the registered entity.
- [ ] Expect to accept the agreement **without modification** ("C2PA has carefully developed and reviewed these agreements and expects applicants to accept them without modification"). If any clause is unacceptable, that is a stop-and-think moment, not a negotiation.
- [ ] After signing, the program administrator emails the intake-form link. Watch spam/promotions folders; the whole process is email-driven from here.

### Step 3 — Intake form (populates your public conformance record)

- [ ] **Legal information page:** legal organization name, street address, city, state/province, postal code, country — must match the legal agreement.
- [ ] **Product or Service:** select *Generator Product or Validator Product*; Conformance Program Version is pre-filled **0.2**.
- [ ] **Asserted specification version:** enter the C2PA Content Credentials spec version your build implements (e.g. **2.4** — match what your `c2pa-rs`/`c2pa-python` version actually produces; do not claim a version you have not tested).
- [ ] **Compressed manifests:** answer truthfully (No, unless you implement them).
- [ ] **Product Type:** *Generator Product*.
- [ ] **Date of Earliest Public Disclosure:** if the product is unreleased, set the future date you want the record to appear publicly; otherwise today's date. (Publication typically occurs within 72 hours of the Notice of Conformance, or on this date if later.)
- [ ] **Product web address:** a live page describing the product (your provenance project page). Have it up before filing — reviewers and later CA validators look at it.
- [ ] **Implementation class:** **Backend Class** (assertion generation, manifest construction, and claim signing all run on your server).
- [ ] **Product description category:** choose the option that best fits a backend signing service for AI-generated media (the form's creative-application example is for editing apps; pick the closest generator description offered and describe the dual-approval gate in the security document).
- [ ] **Certificate subject:** CN, O, C, OU exactly as decided in Phase 0.
- [ ] **Generator product minimum software version:** your released version (e.g. `1.0.0`). Update the record when you update this.
- [ ] **Max Assurance Level:** **Assurance Level 1**.
- [ ] **Key/integrity attestation methods:** for Level 1, select **"None of the above"** (attestation is a Level 2 requirement).
- [ ] **Generation support:** Yes for videos → select `video/mp4` (and only other types you truly sign). No for still images/audio/documents/fonts/ML models unless supported.
- [ ] **Validation support:** Yes only for media types your generator actually opens/validates as ingredients (e.g. if it ingests signed MP4s via `c2pa.opened`). If the backend never validates ingredients, answer No throughout — but be consistent with the security document and samples.

### Step 4 — Security Architecture Document (the real work)

Complete the official template — **C2PA Generator Product Security Architecture Document Template** (Appendix C of the Generator Product Security Requirements, v0.2) — section by section, and submit it as a **Markdown file**. Sections marked "Required" for Level 1 must be present and filled; even non-required sections should carry as much relevant detail as you can. Architectural diagrams are strongly encouraged.

**Required sections and what to write for your backend product:**

- [ ] **1.1 Applicant organization details** — full legal name, address, contact (you, as founder/admin).
- [ ] **1.2 Conformance Program Version** — `0.2`.
- [ ] **1.3 Content Credentials Specification Version** — e.g. `2.4`.
- [ ] **1.4 Distinguished name** — CN, O, OU, C as in Step 3.
- [ ] **1.5 Generator Product Description** — what the product is: a backend service that signs AI-made MP4s only after two independent human approvals; intended users (extension programmes, fact-checkers, brands); key features (separation of duties, immutable approval log, signing at second approval, badge + registry).
- [ ] **1.6 Target of Evaluation (TOE) Description + diagram** — everything the product depends on to produce signed assets: upload endpoint (authenticated), approval workflow service (creator/expert/editor roles), assertion builder (derives assertions from the approval log — *only* from recorded approvals, never from uploader-supplied claims), claim generator (`c2pa-rs`/`c2pa-python`), signing service, KMS/key store, storage, registry. Draw the TOE boundary (blue dashed) and the conforming-product boundary (pink dashed, per the Appendix A convention): assertion generation, manifest construction, and signing-request components sit inside the pink boundary; KMS/storage are trusted infrastructure inside the TOE but outside the pink boundary; browsers/phones sit outside both. State explicitly: **the signer operates only on server-side, dual-approved output; no client can trigger signing directly.**
- [ ] **1.7 Implementation Class** — Backend.
- [ ] **1.8 Target Max Assurance Level** — Level 1.
- [ ] **1.9 Target capabilities** — claim generation: `video/mp4`; claim validation: list only if applicable.
- [ ] **2.1 [O.1] Certificate enrollment proof of eligibility** (Level 1 & 2 base evidence):
  - Enrollment process: manual, administrator-only. You generate the key (in KMS — see 2.2), create a CSR, submit through the CA portal. Product instances never enroll or rotate certificates themselves.
  - Authentication: CA portal account with **two-factor authentication**; no automated enrollment API (or, if automated, document auth + secret management; API details may be supplied within 90 days of conformance being granted).
  - Secret management: portal credentials held only by you, 2FA-protected, never stored by the product.
- [ ] **2.2 [O.2] Confidentiality of the claim signing key** (Level 1 & 2 base evidence):
  - Key generation & storage: algorithm and length (e.g. ECDSA P-256, NIST-approved), where generated and stored. **Level 1 requires an encrypted signing key with controlled access — hardware-backed storage is a Level 2 requirement, not Level 1.** Recommended anyway: generate a **non-exportable key in a cloud KMS** and sign via KMS calls so plaintext key material never touches disk or app memory (see §4 for costs — this is cheap). If you start with an encrypted key file, say so honestly and describe the encryption and access controls; do not claim KMS you do not run.
  - Access controls: least privilege — only the signing service's identity can invoke signing; admin access 2FA-protected; key encrypted at rest.
  - Ephemeral plaintext handling: "Not applicable — key is non-exportable in KMS" (if true), otherwise describe memory-handling controls.
  - Rotation: generate new KMS key + re-enroll for a new certificate on rotation triggers (scheduled annual renewal, suspected compromise, personnel/infra change).
  - Subsystem mutual authentication & role validation (required for Backend): how callers are authenticated before signing — e.g. signing endpoint accepts requests only from the approval service, authenticated (mTLS or signed internal tokens), and **only for assets with two recorded approvals from distinct approvers, neither being the creator**. This is where your dual gate becomes conformance evidence: describe the separation-of-duties enforcement and the immutable decision log as abuse protection.
- [ ] **2.3 [O.3] Protection of the claim generator** (Level 1 & 2 base evidence):
  - SCA/SBOM scanning tool named (e.g. OSV-Scanner against the dependency lockfile before every deploy; Dependabot/Snyk are equivalents — name the one you actually run).
  - **90-day remediation policy:** pipeline controls preventing release, more than 90 days after detection, of any build containing CRITICAL/HIGH (CVSS v3+) vulnerabilities. For a solo manual deploy: "CRITICAL/HIGH findings block deployment until the dependency is updated" satisfies this if you genuinely operate that way — and keep scan reports as evidence.
- [ ] **2.4 [O.4] Protection of assets & assertions at generation** (Level 1 & 2 base evidence):
  - Same SCA/SBOM + 90-day policy applied to all content-processing/assertion software (ffmpeg pipeline, badge renderer, assertion builder).
  - Add your assertion-integrity story: assertions are derived server-side from the approval log and the actual final-cut file hash; uploader-supplied metadata is never copied into assertions unchecked; the signed bytes are the exact approved bytes (hash-checked between approval and signing so no post-approval swap is possible).
- [ ] **2.5 [O.5] Protection of traffic between subsystems** (required for Backend, Levels 1 & 2):
  - TLS 1.3 (or higher) for service-to-KMS, service-to-storage, and any inter-service traffic; list protocols/cipher suites. If signing runs in a single process, say so and cover the external calls.
- [ ] **2.6 [O.6] Protection of the hosting environment** (required for Backend, Levels 1 & 2):
  - IAM & RBAC: cloud IAM governs all TOE resources.
  - Principal access policies: dedicated service account for the signing pipeline with only needed permissions; human admin accounts 2FA-protected.
  - Cloud resource IAM policies: KMS key, buckets, and signing config restricted to the signing service account + admin.
  - Vulnerability scanning & **OWASP Top 10** coverage: dependency scanning pre-deploy + periodic security review of API surfaces (upload endpoints and approval APIs are your attack surface — say how you cover injection, broken access control, SSRF via media URLs, etc.).
  - Timely remediation: **30 days High, 90 days Moderate, 180 days Low** (CVSS); OS patching via managed platform.
- [ ] **Level 2 sections (2.1.2, 2.2.2, 2.2.3, 2.3.2, 2.4.2, 2.5.2, 2.6.2): not required** for a Level 1 filing. Leave them out or mark N/A; do not volunteer hardware-attestation claims you cannot evidence. (Level 2 adds: hardware-backed key storage with attestation, hardware-verified identity/key-possession/patch-recency evidence at enrollment, exploit countermeasures, static analysis, HIDS, network segmentation reports. Revisit only if a partner/funder requires Level 2.)
- [ ] Proofread for consistency: every fact in this document (media types, spec version, DN, key storage, scanning tool) must match the intake form, the samples, and reality. Reviewers check objective-by-objective and will ask questions by email.

### Step 5 — Sample evidence

- [ ] When the administrator requests it, provide a **signed output file for every media type you asserted** for generation and/or validation, **plus the crJSON/JSON manifest report** for each.
- [ ] For your filing that means: at least one dual-approved MP4 signed by the prototype (test certificate is expected at this stage — samples demonstrate correct manifest construction and interoperability), with its manifest report showing the AI-generation assertion, creator/approver assertions, and actions.
- [ ] If you asserted ingredient validation, samples must show ingestion of conformant assets (the Program maintains a library of conformant sample assets; configure the **C2PA Trust List and TSA Trust List** before validating so reports show trusted ingredients). If no library asset exists for a type, a test-cert-signed asset may demonstrate validation for that type.
- [ ] Keep samples representative: use a real soil-advice-style MP4 through the real approval flow, not a hand-crafted manifest. The samples are your interoperability proof.

### Step 6 — Assessment, approval, listing

- [ ] Respond to reviewer questions by email promptly and precisely; update the document or implementation where they find gaps.
- [ ] Expect a **conformance review report** scoring each requirement "meets / does not meet / not applicable" with reviewer notes, an overall verdict, and required remediation steps if "Not Conformant." Address each remediation, resubmit.
- [ ] A **separate approver** (second person) reviews after the administrator recommends you — two sign-offs are required before acceptance.
- [ ] On approval you receive a digitally signed **Notice of Conformant Status** letter containing your **conformance record ID**, legal organization name, DN values, minimum version, assurance level, spec versions, media types, and dates. **Guard this letter — it is your ticket to a certificate.**
- [ ] Your record is published on the **C2PA Conforming Products List** (browsable via the Conformance Explorer at spec.c2pa.org), typically within **72 hours** of the notice or on your earliest-public-disclosure date.
- [ ] Help channels during review: **conformance@c2pa.org**, CAI Discord **#c2pa-conformance** channel, C2PA GitHub.

### Step 7 — Certificate issuance (SSL.com free path + paid fallbacks)

A trust-list CA may issue a claim-signing certificate **only** to a listed product, and the certificate subject must match the list entry. The CA cannot generate your private key for you — you generate it and send a CSR.

**Free path (recommended first):**

- [ ] Apply via the **SSL.com portal** with your **valid C2PA conformance record ID**. The SSL.com Free Tier (since May/June 2026) includes **one Level 1 Claim Signing Certificate valid 1 year** at $0. (Maximum Level 1 validity under the Certificate Policy is **366 days** — budget for annual renewal.)
- [ ] **Timestamps — note the discrepancy and confirm at application:** SSL.com's product page states **2,500 trusted timestamps/year** on the free tier; SSL.com's own conformance article states **10,000/year**. Both are SSL.com figures and they disagree. Plan around 2,500 (the product-page figure) and get the real number confirmed in the portal. Timestamps matter: without a trusted RFC 3161 timestamp, a manifest stops validating once the signing certificate expires or is revoked; with one, validators can confirm it was signed while the certificate was valid, indefinitely.
- [ ] Submit your **Conformance Letter / record ID**, submit the **CSR** (public key + organization info; generate the key in your KMS so the private key never leaves it), and pass **Organization Validation**: SSL.com verifies business registration, operational existence, and authorized contact details (government-registry listing or other Reliable Data Source, plus a verification callback to a verified phone number; organizations under three years old may also need a scan of the requester's government photo ID). SSL.com also runs **Generator Product Validation** tying the certificate to your conformant implementation.
- [ ] Free-tier limits to accept: issuance via portal only (no API), CAWG certificates at list price, company listing on ssl.com at SSL.com's discretion.

**Paid fallbacks (if free tier fails or you outgrow it):**

- [ ] **SSL.com Premium: $500/year** per Level 1 certificate (buy as many as needed, free re-issuance, 10,000 timestamps/year, portal + API issuance, conformance templates and specialist support). Enterprise: custom/volume pricing, Level 1 and 2.
- [ ] **Trufo** (also on the C2PA Trust List): Level 1 claim-signing certificates from **$50/month** (first month free on self-serve plans), including OV, OCSP, unlimited reissuances; timestamps from $18/month. Managed signing starts at $120/month (see §5).
- [ ] **DigiCert** is named among trust-list CAs in CAI docs (with SSL.com, Tauth Labs, Trufo as of April 2026); pricing is by quote — the C2PA states certificate prices are set by each CA and vary by assurance level. Always check the live Conformance Explorer trust list before choosing; the roster changes.
- [ ] Whichever CA: confirm the certificate profile before paying — X.509 v3, `c2pa-kp-claimSigning` EKU (OID 1.3.6.1.4.1.62558.2.1), assurance-level extension, OCSP responder, subject matching your conformance record (C, O, CN required).

### Step 8 — Integration: swap the test certificate for the trust-list certificate

- [ ] Point the signing service at the production certificate chain + KMS-held key (sign via KMS; private key non-exportable, never in a file on disk in production).
- [ ] Configure trusted timestamping (RFC 3161) from a TSA on the C2PA TSA Trust List on every signature.
- [ ] Re-sign a test MP4 and verify with `c2patool` **with the official trust list loaded** (e.g. `c2patool <file> trust --trust_anchors=<C2PA-TRUST-LIST.pem>` or `c2patool init trust`): expect `validation_state: Trusted` and `signingCredential.trusted`.
- [ ] Verify the same file in public validators: **verify.contentauthenticity.org** (CAI Verify) and Adobe Inspect — signer should display as your organization/product, not "Unrecognized."
- [ ] Test the failure modes: edit one byte after signing → must report Invalid; strip metadata (simulate WhatsApp re-encode) → credential gone, badge + registry path must carry the proof (expected — document it, don't hide it).
- [ ] Update product docs/marketing only after Trusted verification passes. Remove every "test certificate" path from production config; keep test certs strictly in dev/test environments, clearly labelled.
- [ ] Record certificate serial, expiry date, CA, and renewal owner (you) in an ops runbook with a renewal reminder **60 days before expiry**.

### Step 9 — Ongoing obligations (conformance is not fire-and-forget)

- [ ] **Renew the certificate annually** (Level 1 max 366 days): new CSR, re-authentication/OV refresh as the CA requires. Expired cert + no timestamp = dead credentials; expired cert + trusted timestamp = still validatable. Never let it lapse silently.
- [ ] **Material changes require reapplication:** "If you make a material change, meaning a change to anything in your record or to how your product meets the security requirements, you must reapply and receive a new record ID." New media types, new key-storage architecture, new signing flow, entity/name changes — all material. Minor version bumps: update the record's minimum software version.
- [ ] **Keep the security posture you described:** SCA/SBOM scanning before deploys, 90-day CRITICAL/HIGH remediation, 30/90/180-day vuln timelines, TLS 1.3, least-privilege IAM, 2FA on admin and CA accounts. Your filing is a commitment, not a snapshot.
- [ ] **Revocation readiness:** if the signing key is compromised or reasonably suspected compromised, request revocation from the CA immediately and stop signing with it. Know your CA's revocation channel before you need it.
- [ ] **Monitor the trust list and program versions:** the C2PA Trust List replaced the Interim Trust List on 1 January 2026 (validators are no longer required to honour ITL signatures); program/spec versions evolve (v0.2 / spec 2.x now). Re-verify your signed output against the current trust list after any program update.
- [ ] **Keep evidence:** scan reports, approval logs, enrollment records, and correspondence with the program — a future reapplication or Level 2 upgrade will ask for them.

---

## 3. Documents and evidence to prepare (solo-founder edition)

Prepare these **before** Step 1; the filing goes smoothly when nothing has to be invented mid-review.

**Entity and identity**

- [ ] CAC registration certificate for Turaab Technology (business name or limited company — whichever form the Phase 0 pre-check confirms is acceptable), with the exact legal name, registration number, registered address, and registration date.
- [ ] A government-registry listing URL (CAC public search or equivalent) showing name/address — this is what SSL.com OV checks first. If the registry listing is thin, prepare fallback Reliable Data Source evidence and the registration documents themselves.
- [ ] Government-issued photo ID scan (passport or driver's licence) — likely required at OV because the organization will be under three years old.
- [ ] A verified phone number that can receive the CA's verification callback, and a business address that matches across CAC records, the Expression of Interest, the legal agreement, and the CSR. Inconsistencies here are the most common OV delay.
- [ ] Product web page (live) describing the approval-gate signer, naming Turaab Technology as operator.

**Product and architecture**

- [ ] Security Architecture Document (Markdown) per Step 4, with the TOE diagram (blue/pink boundary convention).
- [ ] Architecture diagram source file (keep editable; reviewers may ask for a revised version).
- [ ] Product description paragraph (reuse in 1.5, intake, and the web page — one consistent story).
- [ ] Assertion inventory: the exact assertions your generator emits (AI-generation/source type, creator, expert-approval, editor-approval, actions/edit history, timestamp) and where each value comes from in the approval log. Be ready to explain your approval assertions in plain terms — there is no off-the-shelf "dual-gate approval assertion," so your profile is part of your evidence.
- [ ] Sample evidence pack: signed MP4(s) + crJSON reports (Step 5), produced through the real dual-approval flow.

**Key management plan**

- [ ] Key generation record: algorithm (e.g. ECDSA P-256), where generated (cloud KMS, non-exportable), who performed it (you, as admin), date.
- [ ] KMS/key-store configuration evidence: key policy showing only the signing service identity can invoke `Sign`; no export permission; encryption at rest; audit logging on key use.
- [ ] Access-control matrix: who/what can do what (you = admin/enrollment; signing service = sign-only; approval service = request signing for dual-approved assets only; creators/approvers = no signing access, ever).
- [ ] Rotation and revocation runbook: triggers, steps, CA revocation contact, what happens to in-flight approvals during rotation.
- [ ] Enrollment procedure note: manual CSR via CA portal with 2FA; certificate stored in access-controlled config read by the signing service.

**Abuse-protection description (your differentiator — write it well)**

- [ ] Separation-of-duties enforcement: creator cannot approve own work; expert and editor must be distinct identities; signing triggers automatically only on the second approval and only for the exact approved bytes (hash-bound between approval and signing).
- [ ] Approver identity handling: how approvers are credentialed (named individuals, verified credentials for the expert role), conflict-of-interest rules, and how approver identity is recorded in assertions/logs.
- [ ] Immutable decision log: every approval, edit request, and rejection logged with who/when/why; log is append-only and is the sole source for approval assertions.
- [ ] Correction/revocation flow: what happens when approved advice turns out wrong — registry status change, public correction record, and (for intact files) how verifiers learn the approval was withdrawn. (C2PA credentials themselves are not editable after signing; the registry carries corrections.)
- [ ] Rate/abuse controls: authenticated upload and approval APIs, per-account limits, input validation on media (type/size/hash), malware/SSRF protections on any URL ingestion.
- [ ] OWASP Top 10 coverage note for the upload/approval APIs and the pre-deploy scanning routine, with the last scan report attached as evidence of practice.

---

## 4. Blockers and mitigations

### Blocker 1 — No registered legal entity yet (THE critical blocker)

**Why it blocks:** Three separate gates all key off a registered legal name. (1) The Expression of Interest requires the legal organization name "as registered with your jurisdiction," entered "exactly as it appears on your business registration, not a trade name." (2) The legal agreement must be signed by an authorized officer of that entity, and the name becomes the public conformance record and the certificate's O field. (3) SSL.com (and every trust-list CA) runs Organization Validation: confirming business registration and operational existence via a government registry or Reliable Data Source, plus a callback to a verified number. An unregistered "Turaab Technology" cannot pass OV, and filing C2PA paperwork under an unregistered name risks a record/certificate mismatch that forces reapplication.

**What is NOT a blocker:** No source found requires a US or EU entity. The intake explicitly collects a country field (ISO code — `NG` is a valid value) and a state/province, and the program is global (the trust list includes CAs and products from many countries). The barrier is *registration*, not *geography*.

**Open question to resolve in Phase 0:** whether a CAC **business-name registration** (sole proprietorship) suffices, or whether a **limited company** is needed. General OV practice accepts sole proprietorships *provided they are registered with an official registration agency*, and SSL.com has sole-proprietor validation paths for some certificate types — but C2PA claim-signing OV specifics for a Nigerian business name are **unverified**. Get written answers from conformance@c2pa.org and SSL.com support before filing, and before paying for any registration route.

**Mitigation path:**

1. Complete CAC registration (business name via the SMEDAN/CAC route already in progress, or incorporation if the pre-check says business name is insufficient — decide on evidence, not assumption).
2. Ensure the CAC public listing shows the exact name/address/phone you will use everywhere.
3. File the Expression of Interest only after the registry listing is live and consistent.
4. If registration stalls, run the field test on the hosted-signing interim path (§5) — it needs no conformance filing — and file for conformance when the entity lands. Do not let registration delay the pilot.

### Blocker 2 — Key storage expectations (manageable, cheap)

**Reality check:** Level 1 does **not** require an HSM or cloud KMS. It requires documented practices: authenticated certificate requests, an **encrypted signing key with controlled access**, vulnerability scanning with timely patching, and protected traffic/hosting. Hardware-backed storage plus hardware-verified evidence is **Level 2**. The CAI's own Level 1 backend example uses a cloud KMS, and production guidance warns keys in files on disk are fine for development but not secure in production — so KMS is the expected, reviewer-friendly answer, but it is not a Level 1 mandate and it is not expensive:

| Option | Cost at pilot scale (Dec 2026 published rates) | Notes |
|---|---|---|
| Google Cloud KMS (software key) | ~$0.06/key version/month + $0.03 per 10,000 operations | Cheapest per-key; HSM-backed versions from ~$1/month if you want hardware backing without Level 2 paperwork |
| AWS KMS | $1/customer-managed key/month + $0.03 per 10,000 requests (20,000 free/month) | Asymmetric signing ops priced higher per request; still cents at pilot volume |
| Azure Key Vault | ~$0.03 per 10,000 operations | Natural if already on Azure |
| Encrypted key file + strict IAM (no KMS) | $0 | Can satisfy Level 1 wording if encryption/access controls are real and documented — but weaker reviewer story and weaker security; treat as fallback only |

At pilot volume (hundreds of signings), any KMS option costs **under ~$2/month**. The real work is integration: `c2pa-python`/`c2pa-rs` must sign via a KMS callback (hash → KMS Sign → signature) so the private key never leaves the KMS. Budget engineering time for that callback and for CSR generation from the KMS-held key (the CA must never generate your key). **Mitigation:** pick the KMS of the cloud you already run on; describe exactly that in §2.2; do not claim Level 2 attestation you do not have.

### Blocker 3 — Timeline uncertainty (plan around it, don't promise on it)

- The widely quoted "**median 17 days**" to listing comes from **one secondary source's analysis** of the Conforming Products List (248 records as of 12 Oct 2026; mean 34 days, longest 277). **Treat 17 days as unverified for planning.** CAI publishes the steps but no timeline guarantee; SSL.com's guide likewise gives no duration. Your duration depends on document quality, reviewer queue, and how fast you answer questions — plus OV time at the CA afterwards.
- Trufo's published estimate for build-your-own conformance is **6–16 weeks of engineering** end-to-end (vendor figure, includes implementation). For an already-working backend signer, the filing itself is closer to "a careful engineer with a week" for the documents (per a secondary walkthrough of the forms) plus review latency.
- **Mitigation:** file in week 1 of the 90-day window, in parallel with product/pilot work on test certificates or hosted signing. Set funder/partner expectations as "Trusted status targeted during the pilot, not a pilot prerequisite." Keep the security document short, accurate, and consistent — remediation cycles, not initial review, are what stretch timelines.

### Smaller blockers worth naming

- **Spec-version drift:** assert only the spec version your SDK build demonstrably produces (2.4 in the guide's example). Claiming 2.5 while emitting 2.4 manifests invites a "does not meet."
- **Media-type overclaiming:** every asserted type needs samples. `video/mp4` only, until you truly sign more.
- **Validator scope creep:** a public verification page is a separate validator product application. Keep the pilot verifier as a registry lookup + standard validators (CAI Verify) and file validator conformance later if needed.
- **Timestamp quota:** free-tier timestamps (2,500/year per product page) are ample for a pilot but finite; monitor usage and budget the $500 Premium tier or per-timestamp purchases if volume grows.
- **Single-person risk:** you are admin, signatory, and on-call. Document the runbook so a partner or future hire could execute renewal/revocation; keep 2FA recovery codes secured.

---

## 5. Hosted-signing interim path (use while conformance is pending)

**What it is:** a vendor signs your assets under **its own** conforming certificate via API. No conformance filing, no keys to protect, trusted timestamps included. You can be Trusted in validators within days.

**SSL.com eSigner for Content (published pricing, Dec 2026):**

| Plan | Price | Included | Notes |
|---|---|---|---|
| Free evaluation | $0 / 30 days | 100 signed assets, no credit card | Web interface, custom attributes, audit log |
| Starter | **$90/month** | 1,000 signings/month, then $0.12/asset | API access, optional AI labelling/custom attributes |
| Growth | $350/month | Higher tiers per SSL.com page | Optional CAWG cert, own C2PA cert, conformance consulting |
| Scale / Volume | $1,800 / $9,000 per month | — | Custom plans add white-glove conformance support |

(All plans: signed + timestamped with SSL.com's certificates, keys in HSMs, full audit log. SSL.com also offers the Provenance API — sign asset or sign hash-only so media never leaves your infrastructure; remote signing with your own certificate requires conformance.)

**Alternative:** Trufo managed signing from **$120/month** (1,000 signatures/month, $0.03 each beyond; first month free), CAWG identity included; Business tier $1,200/month adds a branded generator product (Trufo files conformance for your system on their backbone). Note Trufo onboarding also includes Organization Validation (2–5 business days, phone callback) — hosted signing softens, but may not fully eliminate, the entity question. Confirm what entity evidence each vendor needs from a Nigerian solo founder before relying on this path.

**Signer-of-record implications — read before choosing:**

- The claim signature chains to the **vendor's** certificate. Validators display the **vendor** (e.g. SSL.com) as signer, because claim-signing certificates can only be issued to listed products and the subject must match the listing. There is no way around this: every hosted signer signs in its own name.
- **CAWG identity assertions** put *your* verified identity **inside** the manifest (a separate identity certificate: SSL.com CAWG Individual $50/year, Organization $500/year, Employee $75/year; Trufo CAWG Organization from $25/month). This helps attribution and brand protection, but it **does not change the claim signer**, and whether platforms (TikTok/Meta/LinkedIn/Google) surface CAWG identity in their UIs is undocumented. For your product, the "Approved by [named human]" story lives in your assertions + burned-in badge + registry anyway — CAWG is a complement, not a substitute.
- Custom assertions (your expert/editor approval assertions) can ride along via the API (SSL Provenance API supports up to 16 custom assertions, recorded as *created* assertions — meaning the signer takes responsibility for them). Confirm with the vendor that your approval assertions survive their pipeline unchanged.

**When to use it:**

- ✅ Field test / pilot while CAC registration and conformance are in flight — Trusted credentials for intact files from day one.
- ✅ Funder/partner demos where "Unrecognized signer" would undermine confidence.
- ✅ Volume is low (≤1,000 signings/month fits Starter) and $90/month is cheaper than engineering time.
- ❌ As the permanent architecture if your own name as signer is core to the product's trust story — only your own listing + certificate achieves that.
- ❌ If per-asset cost or vendor lock-in (manifests signed under vendor certs stay vendor-signed forever) matters more than speed.

**Recommended sequencing:** (1) pilot on test certificates + badge/registry immediately; (2) add eSigner Starter (or Trufo) when external-facing Trusted status matters, with a CAWG Organization certificate once the entity is registered (CAWG Individual at $50/year is a possible pre-registration stopgap for personal attribution — confirm eligibility); (3) file conformance in parallel; (4) migrate signing to your own trust-list certificate when listed, keeping hosted signing as fallback. Assets signed under the vendor remain valid; new assets sign under Turaab Technology.

---

## 6. Sources

All sources accessed **16 December 2026**. Official CAI/C2PA and SSL.com pages are primary; secondary analyses are flagged and were used only for timeline/pricing context, never as authority over the program documents.

**C2PA / CAI (official)**

- C2PA Conformance Program landing page (v0.2, Expression of Interest) — https://c2pa.org/conformance
- CAI Conformance Program overview (generator/validator/CA roles, security architecture requirement, assurance levels) — https://opensource.contentauthenticity.org/docs/conformance/
- CAI Implementer's Guide to Conformance (9-step process: expression of interest, legal agreements via Linux Foundation signing service, intake fields incl. Backend class and certificate subject, sample evidence, assessment/approval, Notice of Conformant Status, 72-hour publication, material-change reapplication; Backend/Level 1 worked example) — https://opensource.contentauthenticity.org/docs/conformance/conformance-impl-guide
- C2PA Generator Product Security Architecture Document Template v0.2 (sections 1.1–1.9, objectives O.1–O.6, Level 1 vs Level 2 evidence) — https://github.com/c2pa-org/conformance-public/blob/main/docs/v0.2/C2PA%20Generator%20Product%20Security%20Architecture%20Document%20Template.md
- C2PA Conformance Explorer (conforming products + trust lists) — https://spec.c2pa.org/conformance-explorer/ (via CAI docs)

**SSL.com (official vendor pages)**

- C2PA Certificates (Free Tier since June 2026: one Level 1 certificate valid 1 year, 2,500 timestamps/year, valid conformance record ID required; Premium $500/year; Enterprise custom; CAWG complementarity) — https://staging.ssl.com/products/content-authenticity/content-credentials/c2pa/
- How to Submit to the C2PA Conformance Program (4-step summary; Conformance Letter + CSR + Organization Validation + Generator Product Validation; free tier stated there as 10,000 timestamps/year — discrepancy with product page noted in §2 Step 7; conformance@c2pa.org contact) — https://staging.ssl.com/article/how-to-submit-to-the-c2pa-conformance-program/
- eSigner for Content (hosted signing: free 30-day/100-asset evaluation, Starter $90/month for 1,000 signings + $0.12/asset, Growth $350, Scale $1,800, Volume $9,000; HSM-held keys, CAWG identity assertions) — https://staging.ssl.com/products/content-authenticity/esigner-for-content/
- CAWG Identity Assertion Certificates (Individual $50/year IV, Organization $500/year OV, Employee $75/year IV+OV) — https://staging.ssl.com/products/content-authenticity/content-credentials/cawg/
- SSL Provenance API guide (sign asset / sign hash, custom assertions, CAWG assertion mechanics, remote signing requires own certificate) — https://www.ssl.com/guide/ssl-provenance-api/
- OV/IV validation requirements (government-registry or Reliable Data Source listing, verified phone callback, photo ID for young organizations) — https://www.ssl.com/faqs/ssl-ov-validation-requirements/amp/ and https://www.ssl.com/how-to/how-to-upload-validation-documents-for-ssl-com-certificates/

**Other trust-list CAs**

- Trufo certificates & pricing (Level 1 claim-signing $50/month, CAWG Organization from $25/month, timestamps from $18/month; managed signing $120/month Starter / $1,200 Business; OV 2–5 business days; 6–16-week build-your-own estimate) — https://trufo.ai/products/certificates , https://trufo.ai/pricing , https://trufo.ai/products/provenance
- CAI docs name DigiCert, SSL.com, Tauth Labs, and Trufo as authorized issuers (April 2026) — via secondary summary at https://aiinforemover.com/blog/c2pa-certificate ; verify against the live Conformance Explorer trust list before purchasing.

**Valid vs. Trusted; certificate profile; timelines (secondary — flagged)**

- Valid ≠ Trusted explained (c2pa-rs `validation_state`: Valid / Trusted / Invalid; `signingCredential.untrusted` for test certs) — https://provemark.github.io/articles/c2pa-certificates/
- Trust-list mechanics and checking with `c2patool` (list published in `c2pa-org/conformance-public`; ~36 certificates at 20 Nov 2026 update) — https://aiinforemover.com/blog/c2pa-trust-list
- Certificate profile details (Level 1 max 366 days; subject must match Conforming Products List entry; `c2pa-kp-claimSigning` EKU) — https://docs.otpki.com/docs/guides/c2pa-guide/ and https://signunder.com/guides/sign-under-your-own-name
- **~17-day median listing time: single secondary analysis** of 248 list records (12 Oct 2026; mean 34, longest 277) — https://signunder.com/guides/sign-under-your-own-name — **unverified; do not plan commitments on it.**
- Conformance forms walkthrough (secondary, read 12 Oct 2026) — https://signunder.com/blog/what-the-c2pa-conformance-forms-ask

**Key-management costs (vendor rates via Dec 2026 comparisons)**

- AWS KMS $1/key/month + $0.03/10,000 requests (20,000 free); Google Cloud KMS $0.06/software key version/month (HSM from $1) + $0.03/10,000 operations; Azure Key Vault ~$0.03/10,000 operations — https://quartzspire.com/guides/security/cloud-key-management-services-by-cost-per-key-and-per-request/ (vendor pages checked 7 Dec 2026). Confirm on the provider's own pricing page before committing.

**Background research**

- Approval-first provenance viability report (Q3a: conformance paths, SSL.com free Level 1, hosted signing) — `~/workspace/research_notes/provenance-project-viability-20261216-1604/report.md`

---

*Next action: Phase 0 pre-check emails (conformance@c2pa.org + SSL.com support) on the CAC business-name vs. limited-company question, in parallel with completing CAC registration. No filing, account creation, or purchase is authorised by this checklist.*
