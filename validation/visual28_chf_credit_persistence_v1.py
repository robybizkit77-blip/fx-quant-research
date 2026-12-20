"""Add descriptive CHF context to the existing checkpoint RECEIPT only.
No mutation of the 1,240-series snapshot; acquisition and replay remain separate.
"""
import datetime as dt, hashlib, json
from pathlib import Path
from decimal import Decimal as D
from validation.visual28_chf_credit_context_v1 import identity, contiguous, append_only, context, DIMS, shift
from validation.visual28_chf_monthly_credit_candidates import source, get

KEY="chf_credit_context_v1"
SCHEMA="CHF_CREDIT_CONTEXT_V1"
SEED=Path(__file__).with_name("visual28_chf_credit_context_seed_v1.json")
UPDATE="https://data.snb.ch/api/cube/bakredinausbm/lastUpdate"

def seed():
    r=json.loads(SEED.read_text())
    assert r["schema"]==SCHEMA and r["initial_evidence_sha256"]=="5a91dc60e00c1dab9eec3841b649adc773e10374c34582f0ab7eb142db75bd66"
    assert len(r["protected_observations"])==141 and min(r["protected_observations"])=="2015-01" and max(r["protected_observations"])=="2026-09"
    identity(r["source"])
    contiguous({m:D(v) for m,v in r["protected_observations"].items()})
    return r

def checked_state(r):
    assert r["schema"]==SCHEMA
    identity(r["source"])
    x={m:D(v) for m,v in r["protected_observations"].items()}
    assert min(contiguous(x))=="2015-01"
    return x

def acquire(previous_receipt, as_of):
    """SNB documents lastUpdate for availability checks; fetch full history on change."""
    day=as_of.isoformat()
    prior=previous_receipt.get(KEY)
    try:
        update=get(UPDATE)
        assert 0<len(update)<=10000 and b"<html" not in update.lower(),"invalid metadata response"
        digest=hashlib.sha256(update).hexdigest()
        if prior and prior.get("last_update_digest")==digest:
            return {"status":"NO_PUBLISHER_CHANGE","as_of":day,"last_update_digest":digest}
        cutoff=shift(day[:7],-1)
        values,receipt=source("bakredinausbm",DIMS,cutoff)
        identity(receipt)
        return {"status":"DUAL_FORMAT_VERIFIED","as_of":day,"last_update_digest":digest,
                "observations":{m:str(v) for m,v in values.items()},"source":receipt}
    except Exception as e:
        return {"status":"SOURCE_UNAVAILABLE","as_of":day,"reason":str(e)[:160]}

def apply_context(previous_receipt,incoming_receipt,report):
    """Deterministic replay of authenticated same-job acquisition. Return new report."""
    previous=previous_receipt.get(KEY)
    evidence=incoming_receipt.get(KEY)
    if previous:
        checked_state(previous)
    if evidence is None:
        if previous:report[KEY]=previous
        return report
    if evidence["status"]!="DUAL_FORMAT_VERIFIED":
        if previous:report[KEY]=previous
        report["chf_credit_context_result_v1"]={"state":evidence["status"],"changed":0,"added":0}
        return report
    original=previous if previous else seed()
    baseline=checked_state(original)
    identity(evidence["source"])
    day=dt.date.fromisoformat(evidence["as_of"]).isoformat()
    cutoff=shift(day[:7],-1)
    current={m:D(v) for m,v in evidence["observations"].items()}
    assert len(current)==evidence["source"]["two_format_observations"]
    assert isinstance(evidence["last_update_digest"],str) and len(evidence["last_update_digest"])==64
    try:status,active=append_only(baseline,current,cutoff)
    except (AssertionError,ValueError) as e:
        if previous:report[KEY]=previous
        report['chf_credit_context_result_v1']={'state':'BLOCKED_HISTORY_CONTRACT','changed':0,'added':0,'reason':str(e)[:160]}
        return report
    if status["state"]=="BLOCKED_REVISION":
        if previous:report[KEY]=previous
        report["chf_credit_context_result_v1"]={**status,"changed":0}
        return report
    if previous and status["added"]==0:
        state=dict(previous,last_update_digest=evidence["last_update_digest"])
        changed=0
    else:
        state={"schema":SCHEMA,"protected_observations":{m:str(v) for m,v in active.items()},
              "source":evidence["source"],"benchmark":original["benchmark"],
              "initial_evidence_sha256":original["initial_evidence_sha256"],"as_of":day,
              "last_update_digest":evidence["last_update_digest"]}
        state["context"]=context(active,state["benchmark"],state["source"],day)
        state["context"]["benchmark_source"]=state["benchmark"]["source"]
        changed=1
    assert state["context"]["context_only"] is True and state["context"]["score_eligible"] is False
    report[KEY]=state
    report["chf_credit_context_result_v1"]={**status,"changed":changed}
    return report
