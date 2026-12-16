"""Approval-layer prototype API (FastAPI + SQLite).

Roles (prototype auth via X-User-Id / X-User-Name / X-Role headers — demo
only; production needs real identity + approver credentialing):
  creator      - submits videos; cannot approve own work
  gate1        - content expert (agronomist): approves correctness
  gate2        - editor: approves the finished rendered video

Flow: submit -> Gate 1 decision -> (approve) Gate 2 decision -> (approve)
      badge -> C2PA sign -> fingerprint -> registry -> status 'published'
      edit_request at either gate -> status 'needs_edit' (creator resubmits)
      reject at either gate -> status 'rejected'

Endpoints:
  POST /submissions                      create submission (multipart video)
  GET  /submissions?status=              list
  GET  /submissions/{id}                 detail + decisions
  GET  /submissions/{id}/video           reviewer opens the video (starts review time)
  POST /submissions/{id}/gate1           Gate 1 decision
  POST /submissions/{id}/gate2           Gate 2 decision (signs on approve)
  POST /submissions/{id}/resubmit        creator resubmits after edit_request
  GET  /stats                            oversight-quality stats
  GET  /audit/export                     full audit log (JSON)
  GET  /registry                         registry entries
  GET  /registry/{verify_code}           lookup by short code (WhatsApp/SMS path)
  POST /verify                           verify an uploaded video/image
  GET  /                                 minimal HTML dashboard
"""
import hashlib
import logging
import os
import secrets
import shutil
import statistics
import string
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from PIL import Image

from . import badge as badge_mod
from . import compare, db, fingerprint, signing

BASE = Path(__file__).resolve().parent.parent
MEDIA = BASE / "media"
MEDIA.mkdir(parents=True, exist_ok=True)

SAMPLES = BASE / "data" / "samples"
SAMPLE_NAMES = ("checked.mp4", "changed.mp4")

# There is no login yet, so a public server must not accept approvals. In
# check-only mode only the routes in _public() answer. It is on by default on
# Render, which sets RENDER itself; ERIGATE_CHECK_ONLY=1 or 0 overrides it.
CHECK_ONLY = os.environ.get("ERIGATE_CHECK_ONLY", "1" if os.environ.get("RENDER") else "0") == "1"

log = logging.getLogger("erigate")
app = FastAPI(title="ApprovalGate prototype", version="0.1.0")
# Demo only: let the public demo site call /verify from the browser.
# Production hosting must narrow this to its own origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://erigate.pages.dev", "http://localhost:8799",
                   "http://127.0.0.1:8799"],
    allow_origin_regex=r"https://[a-z0-9-]+\.erigate\.pages\.dev",
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _public(method: str, path: str) -> bool:
    if method == "POST":
        return path == "/verify"
    if method in ("GET", "HEAD"):
        return path.startswith("/sample/") or (path.startswith("/registry/") and path != "/registry/")
    return method == "OPTIONS"


@app.middleware("http")
async def check_only(request: Request, call_next):
    if CHECK_ONLY and not _public(request.method, request.url.path):
        if request.method in ("GET", "HEAD") and request.url.path in ("/", "/stats"):   # /stats: health check
            return JSONResponse({"status": "ok", "about": "EriGate demo checker. Use https://erigate.pages.dev"})
        return JSONResponse({"detail": "not found"}, 404)
    return await call_next(request)


def _conn():
    return db.connect()


def _verify_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "AG-" + "".join(secrets.choice(alphabet) for _ in range(6))


def _require_role(x_role: str | None, allowed: set[str]):
    if x_role not in allowed:
        raise HTTPException(403, f"role '{x_role}' not allowed; need one of {sorted(allowed)}")


@app.post("/submissions")
async def create_submission(
    title: str = Form(...), script: str = Form(...), ai_tools: str = Form(...),
    source_reference: str = Form(...), soil_group: str = Form(""),
    video: UploadFile = File(...),
    x_user_id: str = Header(...), x_user_name: str = Header(...), x_role: str = Header(...),
):
    _require_role(x_role, {"creator"})
    dest = MEDIA / f"orig_{secrets.token_hex(6)}_{Path(video.filename).name}"
    with dest.open("wb") as f:
        shutil.copyfileobj(video.file, f)
    conn = _conn()
    sub = db.create_submission(
        conn, creator_id=x_user_id, creator_name=x_user_name, title=title, script=script,
        ai_tools=ai_tools, source_reference=source_reference,
        soil_group=soil_group or None, original_path=str(dest))
    return sub


@app.get("/submissions")
def list_submissions(status: str | None = None):
    return db.list_submissions(_conn(), status)


@app.get("/submissions/{sid}")
def get_submission(sid: str):
    conn = _conn()
    sub = db.get_submission(conn, sid)
    if not sub:
        raise HTTPException(404, "submission not found")
    sub["decisions"] = db.decisions_for(conn, sid)
    return sub


def _check_reviewer(conn, sub: dict, gate: int, reviewer_id: str):
    """Right gate, and nobody reviews twice: creator, expert and editor must differ."""
    expected = "pending_gate1" if gate == 1 else "pending_gate2"
    if sub["status"] != expected:
        raise HTTPException(409, f"submission is '{sub['status']}', not awaiting gate {gate}")
    if reviewer_id == sub["creator_id"]:
        raise HTTPException(403, "creator cannot approve their own submission (separation of duties)")
    if gate == 2:
        first = db.latest_approval(conn, sub["id"], 1)
        if first is None:
            raise HTTPException(409, "no Gate 1 approval on record")
        if reviewer_id == first["approver_id"]:
            raise HTTPException(403, "Gate 2 needs a different person from Gate 1 (two-person rule)")


@app.get("/submissions/{sid}/video")
def open_for_review(sid: str, x_user_id: str = Header(...), x_role: str = Header(...)):
    _require_role(x_role, {"gate1", "gate2"})
    conn = _conn()
    sub = db.get_submission(conn, sid)
    if not sub:
        raise HTTPException(404, "submission not found")
    gate = 1 if x_role == "gate1" else 2
    _check_reviewer(conn, sub, gate, x_user_id)
    db.record_open(conn, submission_id=sid, gate=gate, reviewer_id=x_user_id)
    return FileResponse(sub["original_path"], media_type="video/mp4")


def _gate_decision(sid: str, gate: int, body: dict, x_user_id, x_user_name, x_role):
    conn = _conn()
    sub = db.get_submission(conn, sid)
    if not sub:
        raise HTTPException(404, "submission not found")
    _check_reviewer(conn, sub, gate, x_user_id)
    decision = body.get("decision")
    if decision not in {"approve", "edit_request", "reject"}:
        raise HTTPException(422, "decision must be approve|edit_request|reject")
    try:
        x_user_name = badge_mod.clean_name(x_user_name)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if db.review_opened_at(conn, sid, gate, x_user_id) is None:
        raise HTTPException(409, f"open the video first: GET /submissions/{sid}/video")
    rec = db.record_decision(
        conn, submission_id=sid, gate=gate, approver_id=x_user_id,
        approver_name=x_user_name, approver_role=x_role, decision=decision,
        notes=body.get("notes", ""), source=body.get("source"),
        version=body.get("version"), uncertainty=body.get("uncertainty"))
    if decision == "reject":
        db.set_status(conn, sid, "rejected")
    elif decision == "edit_request":
        db.set_status(conn, sid, "needs_edit")
    elif gate == 1:
        db.set_status(conn, sid, "pending_gate2")
    else:
        _publish(conn, sub)
    return {"decision_record": rec, "submission": db.get_submission(conn, sid)}


@app.post("/submissions/{sid}/gate1")
def gate1(sid: str, body: dict, x_user_id: str = Header(...),
          x_user_name: str = Header(...), x_role: str = Header(...)):
    _require_role(x_role, {"gate1"})
    return _gate_decision(sid, 1, body, x_user_id, x_user_name, x_role)


@app.post("/submissions/{sid}/gate2")
def gate2(sid: str, body: dict, x_user_id: str = Header(...),
          x_user_name: str = Header(...), x_role: str = Header(...)):
    _require_role(x_role, {"gate2"})
    return _gate_decision(sid, 2, body, x_user_id, x_user_name, x_role)


@app.post("/submissions/{sid}/resubmit")
async def resubmit(sid: str, video: UploadFile = File(...),
                   x_user_id: str = Header(...), x_role: str = Header(...)):
    _require_role(x_role, {"creator"})
    conn = _conn()
    sub = db.get_submission(conn, sid)
    if not sub:
        raise HTTPException(404, "submission not found")
    if sub["creator_id"] != x_user_id:
        raise HTTPException(403, "only the original creator may resubmit")
    if sub["status"] != "needs_edit":
        raise HTTPException(409, f"submission is '{sub['status']}', not 'needs_edit'")
    dest = MEDIA / f"orig_{secrets.token_hex(6)}_{Path(video.filename).name}"
    with dest.open("wb") as f:
        shutil.copyfileobj(video.file, f)
    conn.execute("UPDATE submissions SET original_path=? WHERE id=?", (str(dest), sid))
    conn.commit()
    db.set_status(conn, sid, "pending_gate1")
    return db.get_submission(conn, sid)


def _publish(conn, sub: dict):
    """Gate 2 approved: badge -> sign -> fingerprint -> register."""
    sid = sub["id"]
    gate1 = db.latest_approval(conn, sid, 1)
    gate2 = db.latest_approval(conn, sid, 2)
    code = _verify_code()
    badged = MEDIA / f"badged_{sid}.mp4"
    signed = MEDIA / f"signed_{sid}.mp4"
    badge_mod.burn_badge(sub["original_path"], str(badged), gate1["approver_name"], code)
    manifest = signing.build_manifest(
        title=sub["title"], creator_name=sub["creator_name"], ai_tools=sub["ai_tools"],
        gate1=gate1, gate2=gate2, verify_code=code, soil_group=sub.get("soil_group"))
    signing.sign_video(badged_path=str(badged), original_path=sub["original_path"],
                       output_path=str(signed), manifest=manifest)
    validation = signing.validate_video(str(signed))
    hashes = fingerprint.extract_frame_hashes(str(signed))
    sha = hashlib.sha256(signed.read_bytes()).hexdigest()
    db.register(
        conn, submission_id=sid, verify_code=code, signed_path=str(signed), sha256=sha,
        frame_hashes=fingerprint.to_hex(hashes),
        gate1_approver=gate1["approver_name"], gate2_approver=gate2["approver_name"],
        badge_text=badge_mod.badge_text(gate1["approver_name"], code),
        c2pa_validation=validation)
    db.set_status(conn, sid, "published")


@app.get("/stats")
def stats():
    conn = _conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM decisions")]
    total = len(rows)
    approves = sum(1 for r in rows if r["decision"] == "approve")
    edits = sum(1 for r in rows if r["decision"] == "edit_request")
    rejects = sum(1 for r in rows if r["decision"] == "reject")
    review_times = [r["review_seconds"] for r in rows]
    subs = db.list_submissions(conn)
    published = sum(1 for s in subs if s["status"] == "published")
    rubber_stamp_flag = bool(review_times) and statistics.median(review_times) < 10
    return {
        "submissions_total": len(subs),
        "published": published,
        "decisions_total": total,
        "approvals": approves,
        "edit_requests": edits,
        "rejections": rejects,
        "edit_rate": round(edits / total, 4) if total else None,
        "rejection_rate": round(rejects / total, 4) if total else None,
        "approval_rate": round(approves / total, 4) if total else None,
        "median_review_seconds": round(statistics.median(review_times), 2) if review_times else None,
        "mean_review_seconds": round(statistics.mean(review_times), 2) if review_times else None,
        "rubber_stamp_risk_flag": rubber_stamp_flag,
        "note": "Board kill criterion: median review <10s with zero edits/rejections = oversight claim fails.",
    }


@app.get("/audit/export")
def audit_export():
    conn = _conn()
    return {
        "submissions": db.list_submissions(conn),
        "decisions": [dict(r) for r in conn.execute("SELECT * FROM decisions ORDER BY decided_at")],
        "registry": db.registry_entries(conn),
    }


@app.get("/registry")
def registry():
    return db.registry_entries(_conn())


@app.get("/registry/{verify_code}")
def registry_lookup(verify_code: str):
    entry = db.registry_by_code(_conn(), verify_code.upper())
    if not entry:
        raise HTTPException(404, "verify code not found")
    return _public_entry(entry)


def _public_entry(entry: dict) -> dict:
    """What anyone may see. File paths and fingerprints stay private."""
    return {k: entry[k] for k in ("verify_code", "gate1_approver", "gate2_approver", "badge_text", "registered_at")}


@app.get("/sample/{name}")
def sample(name: str):
    """Demo videos a visitor can try, made by demo/seed_demo.py."""
    if name not in SAMPLE_NAMES or not (SAMPLES / name).exists():
        raise HTTPException(404, "no such sample")
    return FileResponse(SAMPLES / name, media_type="video/mp4")


VERDICTS = {
    "approved original": "This is the exact approved file.",
    "matches approved video": "We found no change to the picture or sound. Small changes can be missed, "
                              "so compare it with the original.",
    "similar, not confirmed": "This looks like an approved video, but we could not confirm it is unchanged. "
                              "Do not rely on it.",
    "similar but changed": "This looks like an approved video, but it was changed. Do not rely on it.",
    "not in registry": "We do not know this video.",
}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp"}


def _find_match(path: Path, entries: list[dict]) -> dict:
    """Compare an uploaded file with the registry. Unclear cases never pass."""
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    for entry in entries:
        if entry["sha256"] == sha:
            return {"verdict": "approved original", "entry": entry, "match_score": 0.0, "reasons": []}

    is_image = path.suffix.lower() in IMAGE_TYPES
    if is_image:
        with Image.open(path) as im:
            query = {"full": [fingerprint.phash_image(im)],
                     "crop70": [fingerprint.phash_image(fingerprint._center_crop(im))]}
    else:
        query = fingerprint.extract_frame_hashes(str(path))
    scored = sorted(
        ((*fingerprint.match_score(query, fingerprint.from_hex(e["frame_hashes"])), e) for e in entries),
        key=lambda m: m[0])
    matches = [(score, fingerprint.match_level(score, pairing), e) for score, pairing, e in scored]
    matches = [m for m in matches if m[1] != "none"]
    if not matches:
        return {"verdict": "not in registry", "entry": None,
                "match_score": scored[0][0] if scored else None, "reasons": []}

    score, level, entry = matches[0]
    result = {"verdict": "similar but changed", "entry": entry, "match_score": score,
              "reasons": ["picture cropped or changed"]}
    if is_image:
        if level == "close":
            result |= {"verdict": "similar, not confirmed",
                       "reasons": ["one picture cannot show that the whole video is unchanged"]}
        return result
    # Videos made from one template look alike, so try each close match.
    outcomes = []
    for score, level, entry in matches[:3]:
        if level != "close":
            continue
        try:
            state, reasons = compare.compare(str(path), entry["signed_path"])
        except Exception:
            log.exception("comparison failed")
            state, reasons = "unsure", ["could not compare with the approved video"]
        verdict = {"no change found": "matches approved video", "unsure": "similar, not confirmed",
                   "changed": "similar but changed"}[state]
        outcomes.append({"verdict": verdict, "entry": entry, "match_score": score, "reasons": reasons})
        if verdict == "matches approved video":
            break  # best possible verdict; no need to compare further entries
    order = list(VERDICTS)
    return min(outcomes, key=lambda o: order.index(o["verdict"])) if outcomes else result


MAX_VERIFY_BYTES = 25 * 1024 * 1024


@app.post("/verify")
def verify(file: UploadFile = File(...)):
    if file.size is not None and file.size > MAX_VERIFY_BYTES:
        raise HTTPException(413, "file too big: the demo checker takes videos up to 25 MB")
    tmp = MEDIA / f"verify_{secrets.token_hex(6)}_{Path(file.filename).name}"
    try:
        with tmp.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        is_image = tmp.suffix.lower() in IMAGE_TYPES
        match = _find_match(tmp, db.registry_entries(_conn()))
        entry = match["entry"]
        result = {"verdict": match["verdict"], "message": VERDICTS[match["verdict"]],
                  "reasons": match["reasons"], "match_score": match["match_score"],
                  "input_kind": "image" if is_image else "video",
                  "c2pa": {"validation_state": "n/a (image)"} if is_image
                  else signing.validate_video(str(tmp))}
        if entry:
            result["registry_entry"] = _public_entry(entry)
        return result
    finally:
        tmp.unlink(missing_ok=True)


@app.get("/", response_class=HTMLResponse)
def dashboard():
    s = stats()
    return f"""<!doctype html><html><head><title>ApprovalGate prototype</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;max-width:44rem}}
code{{background:#eee;padding:.1rem .3rem;border-radius:.25rem}}</style></head>
<body><h1>ApprovalGate — Week 1 prototype</h1>
<p>Dual-gate approval → badge → C2PA sign → fingerprint registry.</p>
<h2>Oversight-quality stats</h2>
<ul>
<li>Submissions: {s['submissions_total']} (published: {s['published']})</li>
<li>Decisions: {s['decisions_total']} — approvals {s['approvals']}, edit requests {s['edit_requests']}, rejections {s['rejections']}</li>
<li>Edit rate: {s['edit_rate']} · Rejection rate: {s['rejection_rate']}</li>
<li>Median review time: {s['median_review_seconds']}s · Rubber-stamp risk: {s['rubber_stamp_risk_flag']}</li>
</ul>
<h2>API</h2>
<p><code>POST /submissions</code> · <code>POST /submissions/{{id}}/gate1</code> ·
<code>POST /submissions/{{id}}/gate2</code> · <code>GET /stats</code> ·
<code>GET /audit/export</code> · <code>POST /verify</code> · <code>GET /registry/{{code}}</code></p>
<p>Demo roles via headers: <code>X-User-Id</code>, <code>X-User-Name</code>, <code>X-Role</code> (creator|gate1|gate2).</p>
</body></html>"""
