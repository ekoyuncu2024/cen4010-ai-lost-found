from __future__ import annotations
import json
import sqlite3
import uuid
from typing import Any
from .config import SETTINGS
from .db import utcnow, get_report, list_reports, audit
from .matching import frame_candidates
from .policy import authorize_review, authorize_verification, authorize_release

def uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"

def config_version() -> str:
    return f"{SETTINGS.rules_version}|{SETTINGS.model_version}"

def run_comparison(conn: sqlite3.Connection, lost_report_id: str, actor_id: str) -> dict[str,Any]:
    lost=get_report(conn,lost_report_id)
    if not lost or lost["report_type"]!="LOST" or lost["status"]!="OPEN": raise ValueError("lost_report_ineligible")
    found=list_reports(conn,"FOUND","OPEN")[:SETTINGS.max_found_reports]
    run_id=uid("RUN"); request_id=uid("REQ"); now=utcnow()
    conn.execute("INSERT INTO comparison_runs(run_id,lost_report_id,lost_version,rules_version,model_version,status,mode,started_at) VALUES(?,?,?,?,?,?,?,?)",
                 (run_id,lost_report_id,lost["current_version"],SETTINGS.rules_version,SETTINGS.model_version,"RUNNING","LOCAL_SEMANTIC",now))
    for f in found:
        conn.execute("INSERT INTO comparison_sources VALUES(?,?,?)",(run_id,f["report_id"],f["current_version"]))
    framed=frame_candidates(lost,found,SETTINGS.candidate_threshold)
    candidate_ids=[]
    for rank,fc in enumerate(framed,1):
        cid=uid("CAND"); candidate_ids.append(cid)
        conn.execute("INSERT INTO candidates(candidate_id,run_id,found_report_id,found_version,rank,score,strength,review_status,freshness_status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (cid,run_id,fc.found_report["report_id"],fc.found_report["current_version"],rank,round(fc.score,4),fc.strength,"PENDING_REVIEW","CURRENT",utcnow()))
        for e in fc.evidence:
            conn.execute("INSERT INTO evidence_entries VALUES(?,?,?,?,?,?,?,?)",(uid("E"),cid,e["field_name"],e["lost_value"],e["found_value"],e["assessment"],e["origin"],e["rationale"]))
    conn.execute("UPDATE comparison_runs SET status='COMPLETE', finished_at=? WHERE run_id=?",(utcnow(),run_id))
    audit(conn,event_id=uid("AUD"),request_id=request_id,actor_id=actor_id,action="RUN_COMPARISON",target_type="REPORT",target_id=lost_report_id,outcome="SUCCESS",details={"run_id":run_id,"candidate_count":len(candidate_ids),"found_snapshot":len(found)},config_version=config_version())
    return get_comparison(conn,run_id)

def get_comparison(conn: sqlite3.Connection, run_id: str) -> dict[str,Any]:
    run=conn.execute("SELECT * FROM comparison_runs WHERE run_id=?",(run_id,)).fetchone()
    if not run: raise KeyError(run_id)
    run=dict(run); candidates=[]
    for r in conn.execute("SELECT * FROM candidates WHERE run_id=? ORDER BY rank, found_report_id",(run_id,)).fetchall():
        c=dict(r); c["found_report"]=get_report(conn,c["found_report_id"])
        c["evidence"]=[dict(e) for e in conn.execute("SELECT * FROM evidence_entries WHERE candidate_id=? ORDER BY field_name",(c["candidate_id"],)).fetchall()]
        candidates.append(c)
    run["lost_report"]=get_report(conn,run["lost_report_id"]); run["candidates"]=candidates
    return run

def get_candidate(conn: sqlite3.Connection, candidate_id: str) -> dict[str,Any] | None:
    row=conn.execute("SELECT * FROM candidates WHERE candidate_id=?",(candidate_id,)).fetchone()
    return dict(row) if row else None

def review_candidate(conn: sqlite3.Connection, candidate_id: str, actor_id: str, role: str, new_status: str, note: str | None="") -> dict[str,Any]:
    c=get_candidate(conn,candidate_id)
    if not c: raise KeyError(candidate_id)
    p=authorize_review(role,c["review_status"],new_status,c["freshness_status"],note)
    request_id=uid("REQ")
    if not p.allowed:
        audit(conn,event_id=uid("AUD"),request_id=request_id,actor_id=actor_id,action="REVIEW_TRANSITION",target_type="CANDIDATE",target_id=candidate_id,outcome=p.code,details={"from":c["review_status"],"to":new_status,"message":p.message},config_version=config_version()); raise PermissionError(p.code)
    old=c["review_status"]
    conn.execute("UPDATE candidates SET review_status=? WHERE candidate_id=?",(new_status,candidate_id))
    conn.execute("INSERT INTO review_events VALUES(?,?,?,?,?,?,?,?,?)",(uid("REV"),candidate_id,actor_id,role,new_status,old,new_status,note or "",utcnow()))
    audit(conn,event_id=uid("AUD"),request_id=request_id,actor_id=actor_id,action="REVIEW_TRANSITION",target_type="CANDIDATE",target_id=candidate_id,outcome="SUCCESS",details={"from":old,"to":new_status},config_version=config_version())
    return get_candidate(conn,candidate_id)

def record_verification(conn: sqlite3.Connection, candidate_id: str, actor_id: str, role: str, result: str, method_ref: str) -> dict[str,Any]:
    c=get_candidate(conn,candidate_id)
    if not c: raise KeyError(candidate_id)
    p=authorize_verification(role,c); request_id=uid("REQ")
    if not p.allowed:
        audit(conn,event_id=uid("AUD"),request_id=request_id,actor_id=actor_id,action="VERIFY_OWNERSHIP",target_type="CANDIDATE",target_id=candidate_id,outcome=p.code,details={"message":p.message},config_version=config_version()); raise PermissionError(p.code)
    if result not in {"VERIFIED","FAILED"}: raise ValueError("invalid_verification_result")
    event={"event_id":uid("VER"),"candidate_id":candidate_id,"found_report_id":c["found_report_id"],"actor_id":actor_id,"result":result,"method_ref":method_ref,"verified_at":utcnow()}
    conn.execute("INSERT INTO verification_events VALUES(:event_id,:candidate_id,:found_report_id,:actor_id,:result,:method_ref,:verified_at)",event)
    audit(conn,event_id=uid("AUD"),request_id=request_id,actor_id=actor_id,action="VERIFY_OWNERSHIP",target_type="CANDIDATE",target_id=candidate_id,outcome="SUCCESS",details={"result":result,"method_ref":method_ref},config_version=config_version())
    return event

def latest_verification(conn: sqlite3.Connection, candidate_id: str) -> str | None:
    r=conn.execute("SELECT result FROM verification_events WHERE candidate_id=? ORDER BY verified_at DESC LIMIT 1",(candidate_id,)).fetchone()
    return r["result"] if r else None

def release_found_item(conn: sqlite3.Connection, candidate_id: str, actor_id: str, role: str) -> dict[str,Any]:
    c=get_candidate(conn,candidate_id)
    if not c: raise KeyError(candidate_id)
    result=latest_verification(conn,candidate_id); p=authorize_release(role,c,result); request_id=uid("REQ")
    if not p.allowed:
        audit(conn,event_id=uid("AUD"),request_id=request_id,actor_id=actor_id,action="RELEASE_ITEM",target_type="CANDIDATE",target_id=candidate_id,outcome=p.code,details={"message":p.message,"verification":result},config_version=config_version()); raise PermissionError(p.code)
    conn.execute("UPDATE reports SET status='RETURNED', updated_at=? WHERE report_id=?",(utcnow(),c["found_report_id"]))
    audit(conn,event_id=uid("AUD"),request_id=request_id,actor_id=actor_id,action="RELEASE_ITEM",target_type="REPORT",target_id=c["found_report_id"],outcome="SUCCESS",details={"candidate_id":candidate_id,"verification":result},config_version=config_version())
    return get_report(conn,c["found_report_id"])
