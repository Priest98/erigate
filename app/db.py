"""SQLite storage for the approval-layer prototype.

Tables:
  submissions  - one row per creator submission (video + script + metadata)
  decisions    - append-only audit log of gate decisions (approve/edit_request/reject)
  registry     - fingerprint registry entries for signed, published videos

Design notes (board conditions):
  * Gate 1 (content expert) and Gate 2 (editor) decisions are logged separately.
  * Registry stores fingerprints + approval metadata only (approver display names,
    timestamps, verdict code). No farmer identity / plot data (NDPA 2023).
"""
import json
import sqlite3
import time
import uuid
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "approval.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS submissions (
    id TEXT PRIMARY KEY,
    creator_id TEXT NOT NULL,
    creator_name TEXT NOT NULL,
    title TEXT NOT NULL,
    script TEXT NOT NULL,
    ai_tools TEXT NOT NULL,
    source_reference TEXT NOT NULL,
    soil_group TEXT,
    original_path TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending_gate1',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL REFERENCES submissions(id),
    gate INTEGER NOT NULL CHECK (gate IN (1,2)),
    approver_id TEXT NOT NULL,
    approver_name TEXT NOT NULL,
    approver_role TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approve','edit_request','reject')),
    notes TEXT NOT NULL DEFAULT '',
    source TEXT,
    version TEXT,
    uncertainty TEXT,
    decided_at REAL NOT NULL,
    review_seconds REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS review_opens (
    submission_id TEXT NOT NULL REFERENCES submissions(id),
    gate INTEGER NOT NULL CHECK (gate IN (1,2)),
    reviewer_id TEXT NOT NULL,
    opened_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS registry (
    id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL REFERENCES submissions(id),
    verify_code TEXT NOT NULL UNIQUE,
    signed_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    frame_hashes TEXT NOT NULL,          -- JSON list of 64-bit pHashes (hex)
    gate1_approver TEXT NOT NULL,
    gate2_approver TEXT NOT NULL,
    badge_text TEXT NOT NULL,
    c2pa_validation TEXT NOT NULL,        -- JSON validation summary at signing time
    registered_at REAL NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def now() -> float:
    return time.time()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def create_submission(conn, *, creator_id, creator_name, title, script, ai_tools,
                      source_reference, soil_group, original_path) -> dict:
    sid = new_id("sub")
    ts = now()
    conn.execute(
        "INSERT INTO submissions (id, creator_id, creator_name, title, script, ai_tools,"
        " source_reference, soil_group, original_path, status, created_at, updated_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,'pending_gate1',?,?)",
        (sid, creator_id, creator_name, title, script, ai_tools, source_reference,
         soil_group, original_path, ts, ts),
    )
    conn.commit()
    return get_submission(conn, sid)


def get_submission(conn, sid: str):
    row = conn.execute("SELECT * FROM submissions WHERE id=?", (sid,)).fetchone()
    return dict(row) if row else None


def list_submissions(conn, status: str | None = None):
    if status:
        rows = conn.execute("SELECT * FROM submissions WHERE status=? ORDER BY created_at", (status,))
    else:
        rows = conn.execute("SELECT * FROM submissions ORDER BY created_at")
    return [dict(r) for r in rows]


def set_status(conn, sid: str, status: str):
    conn.execute("UPDATE submissions SET status=?, updated_at=? WHERE id=?", (status, now(), sid))
    conn.commit()


def record_open(conn, *, submission_id: str, gate: int, reviewer_id: str,
                opened_at: float | None = None) -> None:
    """Log that a reviewer opened the video. Review time is counted from here."""
    conn.execute(
        "INSERT INTO review_opens (submission_id, gate, reviewer_id, opened_at) VALUES (?,?,?,?)",
        (submission_id, gate, reviewer_id, opened_at if opened_at is not None else now()))
    conn.commit()


def review_opened_at(conn, sid: str, gate: int, reviewer_id: str) -> float | None:
    """When this reviewer first opened the video in the current review round.

    updated_at is set each time the submission changes status, so it marks the
    start of the round. Opens from an earlier round (an older cut of the video)
    do not count. First open is used because video players request a file in
    several parts, and each part would otherwise restart the clock.
    """
    row = conn.execute(
        "SELECT MIN(o.opened_at) AS t FROM review_opens o JOIN submissions s ON s.id=o.submission_id"
        " WHERE o.submission_id=? AND o.gate=? AND o.reviewer_id=? AND o.opened_at>=s.updated_at",
        (sid, gate, reviewer_id)).fetchone()
    return row["t"]


def record_decision(conn, *, submission_id, gate, approver_id, approver_name, approver_role,
                    decision, notes="", source=None, version=None, uncertainty=None,
                    decided_at: float | None = None) -> dict:
    decided_at = decided_at if decided_at is not None else now()
    opened = review_opened_at(conn, submission_id, gate, approver_id)
    if opened is None:
        raise ValueError("reviewer has not opened the video in this round")
    review_seconds = max(0.0, decided_at - opened)
    did = new_id("dec")
    conn.execute(
        "INSERT INTO decisions (id, submission_id, gate, approver_id, approver_name, approver_role,"
        " decision, notes, source, version, uncertainty, decided_at, review_seconds)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (did, submission_id, gate, approver_id, approver_name, approver_role, decision,
         notes, source, version, uncertainty, decided_at, review_seconds),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM decisions WHERE id=?", (did,)).fetchone()
    return dict(row)


def decisions_for(conn, sid: str):
    rows = conn.execute(
        "SELECT * FROM decisions WHERE submission_id=? ORDER BY decided_at", (sid,))
    return [dict(r) for r in rows]


def latest_approval(conn, sid: str, gate: int):
    row = conn.execute(
        "SELECT * FROM decisions WHERE submission_id=? AND gate=? AND decision='approve'"
        " ORDER BY decided_at DESC LIMIT 1", (sid, gate)).fetchone()
    return dict(row) if row else None


def register(conn, *, submission_id, verify_code, signed_path, sha256, frame_hashes,
             gate1_approver, gate2_approver, badge_text, c2pa_validation) -> dict:
    rid = new_id("reg")
    conn.execute(
        "INSERT INTO registry (id, submission_id, verify_code, signed_path, sha256, frame_hashes,"
        " gate1_approver, gate2_approver, badge_text, c2pa_validation, registered_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (rid, submission_id, verify_code, signed_path, sha256, json.dumps(frame_hashes),
         gate1_approver, gate2_approver, badge_text, json.dumps(c2pa_validation), now()),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM registry WHERE id=?", (rid,)).fetchone()
    return dict(row)


def registry_entries(conn):
    rows = conn.execute("SELECT * FROM registry ORDER BY registered_at")
    out = []
    for r in rows:
        d = dict(r)
        d["frame_hashes"] = json.loads(d["frame_hashes"])
        d["c2pa_validation"] = json.loads(d["c2pa_validation"])
        out.append(d)
    return out


def registry_by_code(conn, code: str):
    row = conn.execute("SELECT * FROM registry WHERE verify_code=?", (code,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["frame_hashes"] = json.loads(d["frame_hashes"])
    d["c2pa_validation"] = json.loads(d["c2pa_validation"])
    return d
