"""Independent GitHub trigger, no source acquisition or database write.
Dispatch only the existing guarded workflow. No external credentials."""
import json,os,urllib.request,urllib.parse
from validation.visual28_daily_gate_v1 import REPO,WORKFLOW,api,daily_runs,jobs,created_local,in_afternoon,previous_success,AFTERNOON
def decision(run,runs,get_jobs):
    t=created_local(run);day=t.date()
    if day.weekday()>=5 or t.time()<AFTERNOON:return "OUTSIDE_WINDOW",None
    prior=previous_success(runs,get_jobs,day,-1,afternoon_only=True)
    if prior is not None:return "ALREADY_VERIFIED",prior
    for r in runs:
        if r.get("head_branch")!="main" or not in_afternoon(r,day):continue
        if r.get("event") in ("schedule","workflow_dispatch") and r.get("status")!="completed":
            return "ACTIVE_ACQUISITION",r["id"]
    return "RECOVERY_REQUIRED",None
def dispatch():
    url="https://api.github.com/repos/"+REPO+"/actions/workflows/"+WORKFLOW+"/dispatches"
    payload=json.dumps({"ref":"main","inputs":{"mode":"persist","scheduled_recovery":"true"}}).encode()
    req=urllib.request.Request(url,data=payload,method="POST",headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","Content-Type":"application/json","User-Agent":"FXQ recovery watchdog","X-GitHub-Api-Version":"2022-11-28"})
    with urllib.request.urlopen(req,timeout=25) as f:
        if f.status not in (200,204) or urllib.parse.urlparse(f.url).hostname!="api.github.com":raise RuntimeError("Unexpected dispatch response")
        print("WATCHDOG_DISPATCH_ACCEPTED HTTP="+str(f.status))
def main():
    if os.environ.get("GITHUB_REPOSITORY")!=REPO or os.environ.get("GITHUB_REF")!="refs/heads/main":raise RuntimeError("Repository/ref identity")
    if os.environ.get("PUBLIC_UPDATES_ENABLED")!="true":raise RuntimeError("Owner opt-in not enabled")
    run=api("/actions/runs/"+os.environ["GITHUB_RUN_ID"])
    result,related=decision(run,daily_runs(created_local(run).date()),jobs)
    print("WATCHDOG_DECISION "+json.dumps({"decision":result,"related_run":related,"trigger":run["event"],"local_time":created_local(run).isoformat()}))
    if result=="RECOVERY_REQUIRED":
        if os.environ.get("WATCHDOG_DISPATCH_ALLOWED")!="true":raise RuntimeError("Recovery required; dispatch not authorized")
        dispatch()
if __name__=="__main__":main()
