"""C2PA signing at Gate 2 approval, using the official CAI Python SDK
(c2pa-python, bindings for c2pa-rs) with the CAI test certificate.

Trust status (be precise):
  * Test certificate ("C2PA Test Signing Cert", OU=FOR TESTING_ONLY):
    signatures validate as *Valid* (cryptographically intact) but NOT
    *Trusted* (signer not on the C2PA trust list).
  * Trusted status requires the C2PA Conformance Program + a trust-list
    certificate (SSL.com free Level 1 with conformance record ID).
    See CONFORMANCE_CHECKLIST.md. Nothing has been filed externally.

Manifest contents:
  * c2pa.actions: created with digitalSourceType = trainedAlgorithmicMedia
    (declares AI generation), plus c2pa.opened/edited style action history
    for the badge render step.
  * Custom assertion "org.approvalgate.approvals": the dual-gate approval
    record (Gate 1 + Gate 2 approver display names/roles, decisions,
    timestamps, Gate 1 source/version/uncertainty, verify code).
  * Ingredient: the pre-badge original is added as an ingredient so any
    pre-existing provenance (e.g. Veo/Flow SynthID-bearing source) is
    preserved in the chain rather than overwritten.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from c2pa import Builder, C2paSignerInfo, C2paSigningAlg, Reader, Signer

BASE = Path(__file__).resolve().parent.parent
# Cert paths default to the bundled CAI test certificate; override via
# environment for a locally generated throwaway cert (see
# tests/make_fixtures.py) or a future conformance trust-list cert.
CERT_CHAIN = Path(os.environ.get("ERIGATE_CERT_CHAIN", BASE / "certs" / "es256.pub"))
PRIVATE_KEY = Path(os.environ.get("ERIGATE_PRIVATE_KEY", BASE / "certs" / "es256.pem"))

CLAIM_GENERATOR = "approvalgate-prototype/0.1.0"


def _signer() -> Signer:
    info = C2paSignerInfo(
        alg=C2paSigningAlg.ES256,
        sign_cert=CERT_CHAIN.read_bytes(),
        private_key=PRIVATE_KEY.read_bytes(),
        ta_url=None,
    )
    return Signer.from_info(info)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def build_manifest(*, title: str, creator_name: str, ai_tools: str,
                   gate1: dict, gate2: dict, verify_code: str,
                   soil_group: str | None) -> dict:
    return {
        "claim_generator": CLAIM_GENERATOR,
        "title": title,
        "format": "video/mp4",
        "assertions": [
            {
                "label": "c2pa.actions",
                "data": {
                    "actions": [
                        {
                            "action": "c2pa.created",
                            "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia",
                            "softwareAgent": ai_tools,
                        },
                        {
                            "action": "c2pa.edited",
                            "parameters": {"description": "Burned-in approval badge rendered; dual-gate approval completed before signing."},
                        },
                    ]
                },
            },
            {
                "label": "org.approvalgate.approvals",
                "data": {
                    "profile": "dual-gate-approval/0.1",
                    "verify_code": verify_code,
                    "creator": creator_name,
                    "soil_group": soil_group,
                    "gate1_content_approval": {
                        "approver": gate1["approver_name"],
                        "role": gate1["approver_role"],
                        "decision": gate1["decision"],
                        "decided_at": _iso(gate1["decided_at"]),
                        "source": gate1.get("source"),
                        "version": gate1.get("version"),
                        "uncertainty": gate1.get("uncertainty"),
                    },
                    "gate2_editorial_approval": {
                        "approver": gate2["approver_name"],
                        "role": gate2["approver_role"],
                        "decision": gate2["decision"],
                        "decided_at": _iso(gate2["decided_at"]),
                    },
                    "badge_text": f"AI-made - Approved by {gate1['approver_name']}",
                    "note": "C2PA proves who approved this content and that it has not changed since signing. It does not prove the advice is true.",
                },
            },
        ],
    }


def sign_video(*, badged_path: str, original_path: str, output_path: str,
               manifest: dict) -> str:
    builder = Builder(json.dumps(manifest))
    # Preserve the pre-badge original as an ingredient (provenance chain),
    # so any pre-existing provenance (e.g. SynthID-bearing source) is
    # carried forward rather than overwritten.
    with open(original_path, "rb") as f:
        builder.add_ingredient(
            json.dumps({"title": "pre-badge original (creator submission)",
                        "relationship": "parentOf"}),
            "video/mp4", f)
    signer = _signer()
    builder.sign_file(badged_path, output_path, signer)
    return output_path


def validate_video(path: str) -> dict:
    """Read back and validate a signed file with CAI tooling."""
    try:
        reader = Reader(path)
        state = reader.get_validation_state()
        results = reader.get_validation_results()
        manifest = reader.get_active_manifest()
        return {
            "validation_state": str(state),
            "validation_results": results,
            "active_manifest_label": (manifest or {}).get("label") if isinstance(manifest, dict) else None,
            "claim_generator": (manifest or {}).get("claim_generator") if isinstance(manifest, dict) else None,
            "signer_trust": "test certificate (Valid, not Trusted) - conformance pending",
        }
    except Exception as e:  # unsigned or unreadable file
        return {"validation_state": "no_manifest_or_error", "error": str(e)}
