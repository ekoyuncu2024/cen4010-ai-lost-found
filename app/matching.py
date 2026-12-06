from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import math
import re
from typing import Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

APPROVED_FIELDS = ("category","color","brand","event_date","location","identifying_details","description")

@dataclass
class FramedCandidate:
    found_report: dict[str, Any]
    score: float
    strength: str
    evidence: list[dict[str, Any]]

_WORD = re.compile(r"[a-z0-9]+")
COLOR_ALIASES = {"grey":"gray","charcoal":"gray","metallic":"silver"}
TOKEN_ALIASES = {"decal":"sticker","decals":"sticker","stickers":"sticker","flask":"bottle"}

def norm(v: str | None) -> str:
    if not v: return ""
    words=_WORD.findall(v.lower())
    return " ".join(TOKEN_ALIASES.get(w,w) for w in words)

def toks(v: str | None) -> set[str]:
    return set(norm(v).split())

def jaccard(a: str | None, b: str | None) -> float:
    aa,bb=toks(a),toks(b)
    if not aa or not bb: return 0.0
    return len(aa & bb)/len(aa | bb)

def parse_date(v: str | None):
    try: return date.fromisoformat(v or "")
    except Exception: return None

def semantic_scores(lost: dict[str,Any], found_reports: list[dict[str,Any]]) -> list[float]:
    docs=[norm(lost.get("description"))]+[norm(f.get("description")) for f in found_reports]
    if len(docs)<=1: return []
    try:
        m=TfidfVectorizer(ngram_range=(1,2), stop_words="english").fit_transform(docs)
        sims=cosine_similarity(m[0:1],m[1:]).ravel().tolist()
        return [float(x) for x in sims]
    except ValueError:
        return [0.0 for _ in found_reports]

def classify_pair(field: str, lv: str | None, fv: str | None, desc_sim: float) -> tuple[str,str,float]:
    if field == "description":
        if not lv or not fv: return "UNKNOWN","one description is missing",0.0
        overlap=jaccard(lv,fv)
        combined=max(desc_sim, overlap)
        if desc_sim >= .10 or overlap >= .18:
            return "SUPPORT",f"semantic/term similarity {desc_sim:.2f}/{overlap:.2f}",combined
        return "UNKNOWN",f"low semantic/term similarity {desc_sim:.2f}/{overlap:.2f}; not treated as proof of mismatch",combined
    if not lv or not fv: return "UNKNOWN","one or both values are missing",0.0
    a,b=norm(lv),norm(fv)
    if field=="color":
        a=COLOR_ALIASES.get(a,a); b=COLOR_ALIASES.get(b,b)
        if a==b: return "SUPPORT","normalized colors agree",1.0
        if {a,b} <= {"gray","silver"}: return "UNKNOWN","gray/silver terminology is treated as ambiguous rather than ownership evidence",0.35
        return "CONFLICT","reported colors differ",0.0
    if field=="event_date":
        da,db=parse_date(lv),parse_date(fv)
        if not da or not db: return "UNKNOWN","date could not be compared",0.0
        delta=abs((da-db).days)
        if delta<=3: return "SUPPORT",f"dates are within {delta} day(s)",1.0
        if delta>14: return "CONFLICT",f"dates differ by {delta} days",0.0
        return "UNKNOWN",f"dates differ by {delta} days",0.3
    if field=="location":
        sim=jaccard(lv,fv)
        if a==b or sim>=.45: return "SUPPORT","location terms overlap",max(sim,.8)
        return "UNKNOWN","location wording does not establish a conflict",sim
    if field=="identifying_details":
        sim=jaccard(lv,fv)
        if a==b or sim>=.35: return "SUPPORT","distinctive detail terms overlap",max(sim,.8)
        return "CONFLICT","both reports provide different identifying details",0.0
    if a==b: return "SUPPORT",f"{field} values agree",1.0
    return "CONFLICT",f"{field} values differ",0.0

def frame_candidates(lost: dict[str,Any], found_reports: list[dict[str,Any]], threshold: float=.28) -> list[FramedCandidate]:
    # Context boundary: category mismatch is ineligible before semantic ranking.
    eligible=[f for f in found_reports if norm(f.get("category"))==norm(lost.get("category"))]
    sims=semantic_scores(lost,eligible)
    out=[]
    weights={"category":.25,"color":.10,"brand":.08,"event_date":.04,"location":.03,"identifying_details":.20,"description":.30}
    for found,desc_sim in zip(eligible,sims):
        evidence=[]; score=0.0; conflicts=0
        for field in APPROVED_FIELDS:
            assessment,rationale,raw=classify_pair(field,lost.get(field),found.get(field),desc_sim)
            evidence.append({"field_name":field,"lost_value":lost.get(field),"found_value":found.get(field),"assessment":assessment,"origin":"AI_ASSISTED_LOCAL_SEMANTIC","rationale":rationale})
            if assessment=="SUPPORT": score += weights[field] * max(raw,.65)
            elif assessment=="CONFLICT": conflicts += 1; score -= weights[field]*.45
            else: score += weights[field]*raw*.15
        score=max(0.0,min(1.0,score))
        if score >= threshold:
            strength="STRONG" if score>=.62 and conflicts<=1 else "MODERATE" if score>=.42 else "WEAK"
            out.append(FramedCandidate(found,score,strength,evidence))
    out.sort(key=lambda c:(-c.score,c.found_report["report_id"]))
    return out
