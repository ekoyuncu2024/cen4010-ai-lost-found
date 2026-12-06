from __future__ import annotations
from dataclasses import dataclass
from typing import Any

ALLOWED_ROLES={"staff","supervisor"}
REVIEW_TRANSITIONS={
    "PENDING_REVIEW": {"NEEDS_INFORMATION","REJECTED","ACCEPTED_FOR_VERIFICATION","ESCALATED"},
    "NEEDS_INFORMATION": {"PENDING_REVIEW","ESCALATED"},
    "ACCEPTED_FOR_VERIFICATION": {"REJECTED","ESCALATED"},
    "ESCALATED": {"PENDING_REVIEW","REJECTED","ACCEPTED_FOR_VERIFICATION"},
    "REJECTED": set(),
}

@dataclass
class PolicyResult:
    allowed: bool
    code: str
    message: str

def authorize_review(role: str, old: str, new: str, freshness: str, note: str | None) -> PolicyResult:
    if role not in ALLOWED_ROLES: return PolicyResult(False,"unauthorized","staff or supervisor role required")
    if freshness != "CURRENT": return PolicyResult(False,"stale_source","candidate is stale; rerun comparison")
    if new not in REVIEW_TRANSITIONS.get(old,set()): return PolicyResult(False,"policy_denied",f"transition {old} -> {new} is not permitted")
    if old=="ESCALATED" and role!="supervisor": return PolicyResult(False,"policy_denied","supervisor role required to resolve escalation")
    if new=="ESCALATED" and not (note or "").strip(): return PolicyResult(False,"validation_failure","escalation requires a note")
    return PolicyResult(True,"allowed","review transition permitted")

def authorize_verification(role: str, candidate: dict[str,Any]) -> PolicyResult:
    if role not in ALLOWED_ROLES: return PolicyResult(False,"unauthorized","authorized staff required")
    if candidate["freshness_status"]!="CURRENT": return PolicyResult(False,"stale_source","candidate is stale")
    if candidate["review_status"]!="ACCEPTED_FOR_VERIFICATION": return PolicyResult(False,"policy_denied","candidate must be Accepted for Verification")
    return PolicyResult(True,"allowed","verification may be recorded")

def authorize_release(role: str, candidate: dict[str,Any], verification_result: str | None) -> PolicyResult:
    if role not in ALLOWED_ROLES: return PolicyResult(False,"unauthorized","authorized staff required")
    if candidate["freshness_status"]!="CURRENT": return PolicyResult(False,"stale_source","candidate is stale")
    if candidate["review_status"]!="ACCEPTED_FOR_VERIFICATION": return PolicyResult(False,"policy_denied","candidate must remain Accepted for Verification")
    if verification_result!="VERIFIED": return PolicyResult(False,"policy_denied","a separate current VERIFIED ownership event is required")
    return PolicyResult(True,"allowed","release gate passed by human evidence")
