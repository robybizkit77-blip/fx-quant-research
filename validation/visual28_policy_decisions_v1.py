"""Promote explicitly reviewed official decision receipts in the existing checkpoint.
This is reviewed ingestion, NOT automatic collection of future statements."""
import argparse, copy, json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

DOMAINS={'USD':'www.federalreserve.gov','EUR':'www.ecb.europa.eu','GBP':'www.bankofengland.co.uk','JPY':'www.boj.or.jp','CHF':'www.snb.ch','CAD':'www.bankofcanada.ca','AUD':'www.rba.gov.au','NZD':'www.rbnz.govt.nz'}
FIELDS={'rate','rate_text','last_date','next_meeting','policy_change_bp','action','impulse','stance','context','official_bias','official_next','policy_decision_source','policy_calendar_source','policy_meeting_date','policy_source_review_asof','policy_rate_basis'}
RECEIPT=Path(__file__).with_name('visual28_policy_decisions_receipt_v1.json')
def need(ok,msg):
    if not ok: raise ValueError(msg)
def official(c,url):
    p=urlparse(url);return p.scheme=='https' and p.hostname==DOMAINS[c] and not p.username and not p.password
def apply(out,receipt):
    if receipt is None:return {'added':0,'rows':[]}
    need(receipt.get('schema')=='FXQ_REVIEWED_POLICY_DECISIONS_V1','policy schema')
    need(receipt.get('source_mode')=='reviewed_official_statements','reviewed decisions required')
    asof=date.fromisoformat(receipt['reviewed_as_of'])
    rows=[]
    for c,record in sorted(receipt['decisions'].items()):
        need(c in DOMAINS and c in out['banks'],'policy country')
        b=out['banks'][c]; p=record['previous']; u=record['update']
        need(set(u)==FIELDS or set(u)==FIELDS|{'official_source_url'},'policy update fields')
        need(set(p)=={'rate','last_date','next_meeting'},'previous fields')
        need(all(official(c,u[k]) for k in ('policy_decision_source','policy_calendar_source')),'official policy source')
        if 'official_source_url' in u:need(u['official_source_url']==u['policy_decision_source'],'source mismatch')
        need(date.fromisoformat(p['last_date'])<date.fromisoformat(u['last_date'])<=asof<date.fromisoformat(u['next_meeting']),'decision chronology')
        need(u['last_date']==u['policy_meeting_date']==p['next_meeting'] and u['policy_source_review_asof']==receipt['reviewed_as_of'],'meeting identity')
        need(type(u['rate']) in (float,int) and -5<=u['rate']<=30 and abs((u['rate']-p['rate'])*100-u['policy_change_bp'])<1e-8,'policy rate arithmetic')
        if b['last_date']>u['last_date']:
            continue
        if b['last_date']==u['last_date']:
            need(all(b.get(k)==v for k,v in u.items()),'same-date conflicting decision')
            continue
        need(all(b.get(k)==v for k,v in p.items()),'previous decision mismatch')
        # Preserve original decision metadata in the same canonical record.
        history=copy.deepcopy(b.get('policy_decision_history',[]))
        need(not history or history[-1]['last_date']<b['last_date'],'history chronology')
        history.append({k:copy.deepcopy(b[k]) for k in FIELDS|{'official_source_url'} if k in b})
        out['banks'][c]={**b,**copy.deepcopy(u),'policy_decision_history':history}
        rows.append({'currency':c,'date':u['last_date'],'rate':u['rate'],'previous_date':p['last_date'],'source':u['policy_decision_source']})
    return {'added':len(rows),'rows':rows}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--current',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);a=p.parse_args()
    from validation.visual28_continuity_v1 import read
    evidence=json.loads(RECEIPT.read_text())
    out=read(a.current.read_bytes()); report=apply(out,evidence)
    assembly=json.loads(a.receipt.read_text());assembly['policy_decisions_v1']=evidence
    a.receipt.write_text(json.dumps(assembly,ensure_ascii=False))
    print('REVIEWED_POLICY_DECISION_ADMISSION',json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
