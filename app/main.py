from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .config import SETTINGS
from .db import init_db, connect, insert_report, get_report, list_reports, update_report, audit
from .seed import seed_demo
from .services import run_comparison, get_comparison, get_candidate, review_candidate, record_verification, release_found_item, uid, config_version

BASE=Path(__file__).resolve().parent
app=FastAPI(title="AI-Assisted Lost-and-Found Matching System",version="1.0.0")
templates=Jinja2Templates(directory=str(BASE/"templates"))
app.mount("/static",StaticFiles(directory=str(BASE/"static")),name="static")

class ReportIn(BaseModel):
    report_type: str; category: str; description: str
    color: str|None=None; brand: str|None=None; event_date: str|None=None; location: str|None=None; identifying_details: str|None=None
class CompareIn(BaseModel): lost_report_id: str
class ReviewIn(BaseModel): new_status: str; note: str|None=""
class VerifyIn(BaseModel): result: str; method_ref: str="demo ownership checklist"

def db():
    init_db(SETTINGS.database_path)
    conn=connect(SETTINGS.database_path); seed_demo(conn); return conn

def actor(request: Request) -> tuple[str,str]:
    user=request.headers.get("X-Demo-User") or request.cookies.get("demo_user") or "staff1"
    roles={"staff1":"staff","supervisor1":"supervisor","viewer1":"viewer"}
    return user,roles.get(user,"viewer")

@app.get("/health")
def health(): return {"status":"ok","rules_version":SETTINGS.rules_version,"model_version":SETTINGS.model_version}

@app.get("/",response_class=HTMLResponse)
def dashboard(request: Request, run_id: str|None=None, notice: str|None=None):
    conn=db(); user,role=actor(request)
    lost=list_reports(conn,"LOST","OPEN"); found=list_reports(conn,"FOUND","OPEN")
    run=None
    if run_id:
        try: run=get_comparison(conn,run_id)
        except KeyError: run=None
    recent_audit=[dict(r) for r in conn.execute("SELECT * FROM audit_events ORDER BY timestamp DESC LIMIT 8").fetchall()]
    conn.close()
    return templates.TemplateResponse(request,"index.html",{"lost":lost,"found":found,"run":run,"user":user,"role":role,"audit":recent_audit,"settings":SETTINGS,"notice":notice})

@app.post("/demo-user")
def set_demo_user(user: str=Form(...)):
    r=RedirectResponse("/",303); r.set_cookie("demo_user",user,httponly=True,samesite="lax"); return r

@app.post("/compare")
def compare_form(request: Request,lost_report_id: str=Form(...)):
    user,role=actor(request)
    if role not in {"staff","supervisor"}: return RedirectResponse("/?notice=Action+denied:+authorized+staff+role+required",303)
    conn=db()
    try: run=run_comparison(conn,lost_report_id,user); conn.commit(); rid=run["run_id"]
    finally: conn.close()
    return RedirectResponse(f"/?run_id={rid}",303)

@app.post("/candidate/{candidate_id}/review")
def review_form(request: Request,candidate_id: str,new_status: str=Form(...),note: str=Form(""),run_id: str=Form(...)):
    user,role=actor(request); conn=db()
    try:
        try: review_candidate(conn,candidate_id,user,role,new_status,note); conn.commit()
        except PermissionError: conn.commit(); return RedirectResponse(f"/?run_id={run_id}&notice=Action+denied+by+policy",303)
    finally: conn.close()
    return RedirectResponse(f"/?run_id={run_id}",303)

@app.post("/candidate/{candidate_id}/verify")
def verify_form(request: Request,candidate_id: str,result: str=Form(...),method_ref: str=Form(...),run_id: str=Form(...)):
    user,role=actor(request); conn=db()
    try:
        try: record_verification(conn,candidate_id,user,role,result,method_ref); conn.commit()
        except PermissionError: conn.commit(); return RedirectResponse(f"/?run_id={run_id}&notice=Verification+denied+by+policy",303)
    finally: conn.close()
    return RedirectResponse(f"/?run_id={run_id}",303)

@app.post("/candidate/{candidate_id}/release")
def release_form(request: Request,candidate_id: str,run_id: str=Form(...)):
    user,role=actor(request); conn=db()
    try:
        try: release_found_item(conn,candidate_id,user,role); conn.commit()
        except PermissionError: conn.commit(); return RedirectResponse(f"/?run_id={run_id}&notice=Release+denied+by+policy",303)
    finally: conn.close()
    return RedirectResponse(f"/?run_id={run_id}",303)

@app.post("/api/reports",status_code=201)
def api_create_report(request: Request,payload: ReportIn):
    user,role=actor(request)
    if role not in {"staff","supervisor"}: raise HTTPException(403,"unauthorized")
    if not payload.category.strip() or not payload.description.strip(): raise HTTPException(400,"category and description required")
    conn=db()
    try:
        r=insert_report(conn,payload.model_dump(),user); conn.commit(); return r
    finally: conn.close()

@app.patch("/api/reports/{report_id}")
def api_update_report(request: Request,report_id: str,payload: dict[str,Any]):
    user,role=actor(request)
    if role not in {"staff","supervisor"}: raise HTTPException(403,"unauthorized")
    expected=payload.pop("expected_version",None); reason=payload.pop("reason","staff correction")
    if not isinstance(expected,int): raise HTTPException(400,"expected_version required")
    conn=db()
    try:
        try: r=update_report(conn,report_id,payload,user,reason,expected); conn.commit(); return r
        except KeyError: raise HTTPException(404,"report not found")
        except ValueError: raise HTTPException(409,"stale version")
    finally: conn.close()

@app.post("/api/comparisons")
def api_compare(request: Request,payload: CompareIn):
    user,role=actor(request)
    if role not in {"staff","supervisor"}: raise HTTPException(403,"unauthorized")
    conn=db()
    try:
        try: out=run_comparison(conn,payload.lost_report_id,user); conn.commit(); return out
        except ValueError as e: raise HTTPException(422,str(e))
    finally: conn.close()

@app.get("/api/comparisons/{run_id}")
def api_get_comparison(request: Request,run_id: str):
    _,role=actor(request)
    if role not in {"staff","supervisor"}: raise HTTPException(403,"unauthorized")
    conn=db()
    try:
        try: return get_comparison(conn,run_id)
        except KeyError: raise HTTPException(404,"run not found")
    finally: conn.close()

@app.post("/api/candidates/{candidate_id}/review")
def api_review(request: Request,candidate_id: str,payload: ReviewIn):
    user,role=actor(request); conn=db()
    try:
        try: r=review_candidate(conn,candidate_id,user,role,payload.new_status,payload.note); conn.commit(); return r
        except KeyError: raise HTTPException(404,"candidate not found")
        except PermissionError as e: conn.commit(); raise HTTPException(409 if str(e)=="stale_source" else 403,str(e))
    finally: conn.close()

@app.post("/api/candidates/{candidate_id}/verify")
def api_verify(request: Request,candidate_id: str,payload: VerifyIn):
    user,role=actor(request); conn=db()
    try:
        try: r=record_verification(conn,candidate_id,user,role,payload.result,payload.method_ref); conn.commit(); return r
        except PermissionError as e: conn.commit(); raise HTTPException(403,str(e))
    finally: conn.close()

@app.post("/api/candidates/{candidate_id}/release")
def api_release(request: Request,candidate_id: str):
    user,role=actor(request); conn=db()
    try:
        try: r=release_found_item(conn,candidate_id,user,role); conn.commit(); return r
        except PermissionError as e: conn.commit(); raise HTTPException(403,str(e))
    finally: conn.close()

@app.get("/api/reports/{report_id}/history")
def api_history(request: Request,report_id: str):
    _,role=actor(request)
    if role not in {"staff","supervisor"}: raise HTTPException(403,"unauthorized")
    conn=db()
    try:
        if not get_report(conn,report_id): raise HTTPException(404,"report not found")
        return [dict(r) for r in conn.execute("SELECT * FROM report_versions WHERE report_id=? ORDER BY version",(report_id,)).fetchall()]
    finally: conn.close()

@app.get("/api/audit")
def api_audit(request: Request):
    _,role=actor(request)
    if role not in {"staff","supervisor"}: raise HTTPException(403,"unauthorized")
    conn=db()
    try: return [dict(r) for r in conn.execute("SELECT * FROM audit_events ORDER BY timestamp DESC LIMIT 200").fetchall()]
    finally: conn.close()
