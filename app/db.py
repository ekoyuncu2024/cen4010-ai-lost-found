from __future__ import annotations
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS reports (
  report_id TEXT PRIMARY KEY,
  report_type TEXT NOT NULL CHECK(report_type IN ('LOST','FOUND')),
  category TEXT NOT NULL,
  description TEXT NOT NULL,
  color TEXT,
  brand TEXT,
  event_date TEXT,
  location TEXT,
  identifying_details TEXT,
  status TEXT NOT NULL DEFAULT 'OPEN',
  current_version INTEGER NOT NULL DEFAULT 1,
  data_classification TEXT NOT NULL DEFAULT 'SYNTHETIC',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS report_versions (
  report_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  snapshot_json TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY(report_id, version),
  FOREIGN KEY(report_id) REFERENCES reports(report_id)
);
CREATE TABLE IF NOT EXISTS comparison_runs (
  run_id TEXT PRIMARY KEY,
  lost_report_id TEXT NOT NULL,
  lost_version INTEGER NOT NULL,
  rules_version TEXT NOT NULL,
  model_version TEXT NOT NULL,
  status TEXT NOT NULL,
  mode TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  FOREIGN KEY(lost_report_id) REFERENCES reports(report_id)
);
CREATE TABLE IF NOT EXISTS comparison_sources (
  run_id TEXT NOT NULL,
  found_report_id TEXT NOT NULL,
  found_version INTEGER NOT NULL,
  PRIMARY KEY(run_id, found_report_id),
  FOREIGN KEY(run_id) REFERENCES comparison_runs(run_id),
  FOREIGN KEY(found_report_id) REFERENCES reports(report_id)
);
CREATE TABLE IF NOT EXISTS candidates (
  candidate_id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL,
  found_report_id TEXT NOT NULL,
  found_version INTEGER NOT NULL,
  rank INTEGER NOT NULL,
  score REAL NOT NULL,
  strength TEXT NOT NULL,
  review_status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
  freshness_status TEXT NOT NULL DEFAULT 'CURRENT',
  created_at TEXT NOT NULL,
  FOREIGN KEY(run_id) REFERENCES comparison_runs(run_id),
  FOREIGN KEY(found_report_id) REFERENCES reports(report_id)
);
CREATE TABLE IF NOT EXISTS evidence_entries (
  evidence_id TEXT PRIMARY KEY,
  candidate_id TEXT NOT NULL,
  field_name TEXT NOT NULL,
  lost_value TEXT,
  found_value TEXT,
  assessment TEXT NOT NULL CHECK(assessment IN ('SUPPORT','CONFLICT','UNKNOWN')),
  origin TEXT NOT NULL,
  rationale TEXT NOT NULL,
  FOREIGN KEY(candidate_id) REFERENCES candidates(candidate_id)
);
CREATE TABLE IF NOT EXISTS review_events (
  event_id TEXT PRIMARY KEY,
  candidate_id TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  actor_role TEXT NOT NULL,
  action TEXT NOT NULL,
  old_status TEXT NOT NULL,
  new_status TEXT NOT NULL,
  note TEXT,
  timestamp TEXT NOT NULL,
  FOREIGN KEY(candidate_id) REFERENCES candidates(candidate_id)
);
CREATE TABLE IF NOT EXISTS verification_events (
  event_id TEXT PRIMARY KEY,
  candidate_id TEXT NOT NULL,
  found_report_id TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  result TEXT NOT NULL,
  method_ref TEXT NOT NULL,
  verified_at TEXT NOT NULL,
  FOREIGN KEY(candidate_id) REFERENCES candidates(candidate_id)
);
CREATE TABLE IF NOT EXISTS audit_events (
  event_id TEXT PRIMARY KEY,
  request_id TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT,
  outcome TEXT NOT NULL,
  details_json TEXT NOT NULL,
  config_version TEXT NOT NULL,
  timestamp TEXT NOT NULL
);
"""

def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def connect(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db(path: str) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)
        conn.commit()

def rowdict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None

def report_snapshot(report: dict[str, Any]) -> dict[str, Any]:
    keys = ["report_id","report_type","category","description","color","brand","event_date","location","identifying_details","status","current_version","data_classification"]
    return {k: report.get(k) for k in keys}

def next_report_id(conn: sqlite3.Connection, report_type: str) -> str:
    prefix = "L" if report_type == "LOST" else "F"
    rows = conn.execute("SELECT report_id FROM reports WHERE report_type=?", (report_type,)).fetchall()
    nums = []
    for r in rows:
        try: nums.append(int(r["report_id"].split("-")[-1]))
        except Exception: pass
    return f"{prefix}-{max(nums, default=0)+1:03d}"

def insert_report(conn: sqlite3.Connection, payload: dict[str, Any], actor_id: str, report_id: str | None = None) -> dict[str, Any]:
    report_type = payload["report_type"].upper()
    rid = report_id or next_report_id(conn, report_type)
    now = utcnow()
    values = {
        "report_id": rid, "report_type": report_type,
        "category": payload["category"].strip(), "description": payload["description"].strip(),
        "color": (payload.get("color") or "").strip() or None,
        "brand": (payload.get("brand") or "").strip() or None,
        "event_date": (payload.get("event_date") or "").strip() or None,
        "location": (payload.get("location") or "").strip() or None,
        "identifying_details": (payload.get("identifying_details") or "").strip() or None,
        "status": payload.get("status", "OPEN"), "current_version": 1,
        "data_classification": payload.get("data_classification", "SYNTHETIC"),
        "created_at": now, "updated_at": now,
    }
    conn.execute("""INSERT INTO reports(report_id,report_type,category,description,color,brand,event_date,location,identifying_details,status,current_version,data_classification,created_at,updated_at)
                  VALUES(:report_id,:report_type,:category,:description,:color,:brand,:event_date,:location,:identifying_details,:status,:current_version,:data_classification,:created_at,:updated_at)""", values)
    conn.execute("INSERT INTO report_versions(report_id,version,snapshot_json,actor_id,reason,created_at) VALUES(?,?,?,?,?,?)",
                 (rid,1,json.dumps(report_snapshot(values),sort_keys=True),actor_id,"initial submission",now))
    return values

def get_report(conn: sqlite3.Connection, report_id: str) -> dict[str, Any] | None:
    return rowdict(conn.execute("SELECT * FROM reports WHERE report_id=?", (report_id,)).fetchone())

def list_reports(conn: sqlite3.Connection, report_type: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
    q="SELECT * FROM reports WHERE 1=1"; params=[]
    if report_type: q += " AND report_type=?"; params.append(report_type)
    if status: q += " AND status=?"; params.append(status)
    q += " ORDER BY report_id"
    return [dict(r) for r in conn.execute(q,params).fetchall()]

def update_report(conn: sqlite3.Connection, report_id: str, changes: dict[str, Any], actor_id: str, reason: str, expected_version: int) -> dict[str, Any]:
    current = get_report(conn, report_id)
    if not current: raise KeyError(report_id)
    if current["current_version"] != expected_version: raise ValueError("stale_version")
    allowed={"category","description","color","brand","event_date","location","identifying_details","status"}
    updates={k:v for k,v in changes.items() if k in allowed}
    new=current.copy(); new.update(updates); new["current_version"]=current["current_version"]+1; new["updated_at"]=utcnow()
    sets=", ".join([f"{k}=?" for k in updates] + ["current_version=?","updated_at=?"])
    conn.execute(f"UPDATE reports SET {sets} WHERE report_id=?", [*updates.values(),new["current_version"],new["updated_at"],report_id])
    conn.execute("INSERT INTO report_versions(report_id,version,snapshot_json,actor_id,reason,created_at) VALUES(?,?,?,?,?,?)",
                 (report_id,new["current_version"],json.dumps(report_snapshot(new),sort_keys=True),actor_id,reason,new["updated_at"]))
    conn.execute("""UPDATE candidates SET freshness_status='STALE' WHERE candidate_id IN (
      SELECT c.candidate_id FROM candidates c JOIN comparison_runs r ON c.run_id=r.run_id
      WHERE r.lost_report_id=? OR c.found_report_id=?
    )""", (report_id, report_id))
    return get_report(conn, report_id)

def audit(conn: sqlite3.Connection, *, event_id: str, request_id: str, actor_id: str, action: str, target_type: str, target_id: str | None, outcome: str, details: dict[str, Any], config_version: str) -> None:
    conn.execute("INSERT INTO audit_events VALUES(?,?,?,?,?,?,?,?,?,?)",
        (event_id,request_id,actor_id,action,target_type,target_id,outcome,json.dumps(details,sort_keys=True),config_version,utcnow()))
