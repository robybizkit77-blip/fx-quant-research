"""Prevent redundant scheduled production acquisition; never gate manual diagnostics.
A successful preflight or a skipped persistence job does not count as an update.
The single workflow concurrency group serializes primary and recovery events.
"""
import json,os,urllib.request,urllib.parse
from datetime import datetime,time,timedelta
from zoneinfo import ZoneInfo
REPO="robybizkit77-blip/fx-quant-research"
WORKFLOW="pricing-extended-acquisition-v2.yml"
ROME=ZoneInfo("Europe/Rome")
UTC=ZoneInfo("UTC")
AFTERNOON=time(15,15)
def created_local(run):
    return datetime.fromisoformat(run["created_at"].replace("Z","+00:00")).astimezone(ROME)
def in_afternoon(run,day):
    t=created_local(run)
    return t.date()==day and t.time()>=AFTERNOON
def same_day(run,day):
    return datetime.fromisoformat(run["created_at"].replace("Z","+00:00")).astimezone(ROME).date()==day
def completed_persist(jobs):
    return any(j.get("name")=="visual28_persist_checkpoint" and j.get("status")=="completed" and j.get("conclusion")=="success" for j in jobs)
def previous_success(runs,get_jobs,day,current,afternoon_only=False):
    for r in runs:
        if r["id"]==current or r.get("head_branch")!="main" or not same_day(r,day):continue
        if afternoon_only and not in_afternoon(r,day):continue
        if r.get("status")!="completed" or r.get("conclusion")!="success":continue
        js=get_jobs(r['id'])
        if completed_persist(js) or any(j.get('name')=='visual28_request_pages' and j.get('status')=='completed' and j.get('conclusion')=='success' for j in js):return r['id']
    return None
def api(path):
    req=urllib.request.Request("https://api.github.com/repos/"+REPO+path,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","User-Agent":"FXQ daily acquisition guard","X-GitHub-Api-Version":"2022-11-28"})
    with urllib.request.urlopen(req,timeout=25) as f:
        if f.status!=200 or urllib.parse.urlparse(f.url).hostname!="api.github.com":raise RuntimeError("Unexpected GitHub response")
        raw=f.read(8_000_001)
        if len(raw)>8_000_000:raise RuntimeError("Response too large")
        return json.loads(raw)
def collect(path,key,params):
    result=[]
    for page in range(1,21):
        data=api(path+"?"+urllib.parse.urlencode(dict(params,per_page=100,page=page)))[key]
        result.extend(data)
        if len(data)<100:return result
    raise RuntimeError("Pagination incomplete; do not assume acquisition was not run")
def daily_runs(day):
    start=datetime.combine(day,time.min,tzinfo=ROME).astimezone(UTC)
    end=datetime.combine(day+timedelta(days=1),time.min,tzinfo=ROME).astimezone(UTC)
    created=start.strftime("%Y-%m-%dT%H:%M:%SZ")+".."+end.strftime("%Y-%m-%dT%H:%M:%SZ")
    return collect("/actions/workflows/"+WORKFLOW+"/runs","workflow_runs",{"branch":"main","created":created})
def jobs(rid):
    return collect("/actions/runs/"+str(rid)+"/jobs","jobs",{})
def scheduled_decision(run,runs,get_jobs,current):
    local=created_local(run);day=local.date()
    if day.weekday()>=5 or local.time()<AFTERNOON:
        return False,None,"OUTSIDE_AFTERNOON_WINDOW"
    prior=previous_success(runs,get_jobs,day,current,afternoon_only=True)
    if prior is not None:return False,prior,"AFTERNOON_ALREADY_VERIFIED"
    # Persistence succeeded but the final delivery did not. Reuse the locked
    # checkpoint instead of downloading and updating all sources again.
    for r in runs:
        if r["id"]==current or r.get("head_branch")!="main" or not in_afternoon(r,day):continue
        if r.get("status")=="completed" and r.get("conclusion")!="success" and completed_persist(get_jobs(r["id"])):
            return False,r["id"],"RECOVER_PUBLICATION"
    return True,None,"ACQUIRE"
def main():
    if os.environ.get("GITHUB_REPOSITORY")!=REPO:raise RuntimeError("Repository identity")
    event=os.environ["GITHUB_EVENT_NAME"]
    current=int(os.environ["GITHUB_RUN_ID"])
    prior=None;acquire=True;reason="MANUAL_OR_PUSH"
    recovery=os.environ.get("FXQ_SCHEDULED_RECOVERY","").lower()=="true"
    if recovery and (event!="workflow_dispatch" or os.environ.get("FXQ_MODE")!="persist"):
        raise RuntimeError("Recovery must be a persist dispatch")
    if event=="schedule" or recovery:
        if os.environ["GITHUB_REF"]!="refs/heads/main":raise RuntimeError("Scheduled ref")
        run=api("/actions/runs/"+str(current))
        day=created_local(run).date()
        acquire,prior,reason=scheduled_decision(run,daily_runs(day),jobs,current)
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        f.write("acquire="+str(acquire).lower()+"\n")
        f.write("recover_publication_run="+(str(prior) if reason=="RECOVER_PUBLICATION" else "")+"\n")
    print("DAILY_GATE "+json.dumps({"event":event,"recovery":recovery,"acquire":acquire,"reason":reason,"previous_successful_persist_run":prior}))
if __name__=="__main__":main()
