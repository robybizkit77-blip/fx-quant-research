"""Reviewed ABS real household spending vintage. Preserve original mixed vintage."""
import base64,copy
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from urllib.parse import urljoin
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_abs_inventory_v1 import archive,Links,scan,HOST
from validation.visual28_abs_exact_residual_v1 import workbook
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
STATUS="ABS_SPENDING_REVIEWED_VINTAGE"
SPECS=[{"i":38},{"i":24}]
BASE="https://www.abs.gov.au/statistics/economy/finance/monthly-household-spending-indicator/sep-2026/"
FILES=[("5682015.xlsx","A130271111R","Household spending ;  Total (Household Spending Categories) ;  Australia ;  Chain Volume Measures ;","$ Millions","53e1dd44a8ae4b4a226e62c8c5928bd765c9a868e9f31b3ced8115a1bacb5002"),("5682016.xlsx","A130271112T","Percentage change from previous quarter ;  Total (Household Spending Categories) ;  Australia ;  Chain Volume Measures ;","Percent","e99f386089bf23037dba106f167ff2608e4f3aafd204ea326c1715ab4b187eb7")]
OLD="1bcd9934e3703b3331fb3b9f83ed6f9d252ef7b2f65f13230638b0d23b7c2056"
REVIEWED="aba59f6923a34e0d7d67921e818ed674d9d9e9206c7ff3df3059417442cf3d4f"
def quarter_pages(cutoff):
    months=("jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec")
    root,_=archive(BASE+FILES[0][0])
    q=(cutoff.year*12+cutoff.month-1)//3*3-1
    for n in range(5):
        y,m=divmod(q-3*n,12)
        yield "https://"+HOST+root+"/"+months[m]+"-"+str(y)
def discover(raw,page,source):
    root,name=archive(source);parser=Links();parser.feed(raw.decode("utf-8-sig"))
    matches=set()
    for href in parser.links:
        u=urljoin(page,href)
        try:
            if archive(u)==(root,name) and u.rsplit("/",1)[0]==page:matches.add(u)
        except Exception:continue
    return matches
def _acquire_spending(cutoff):
    errors=[]
    for page in quarter_pages(cutoff):
        try:
            raw,ph=get(page);need(sha(raw)==ph,"release page digest")
            links=[discover(raw,page,BASE+f[0]) for f in FILES]
            need(all(len(x)==1 for x in links),"quarterly workbook pair unavailable")
            rows={}
            for (file,*_),matches in zip(FILES,links):
                u=next(iter(matches));b,h=get(u);need(sha(b)==h,"source digest")
                rows[file]={"status":"ACQUIRED","url":u,"sha":h,"page_url":page,"page_sha":ph,"page_b64":base64.b64encode(raw).decode(),"b64":base64.b64encode(b).decode()}
            return {"cutoff":cutoff.isoformat(),"rows":rows,"quarter_page":page,"unavailable_newer_pages":errors}
        except Exception as e:errors.append({"page":page,"reason":str(e)[:250]})
    return {"cutoff":cutoff.isoformat(),"rows":{},"unavailable_newer_pages":errors}
def quarter_workbook(r,source,cutoff):
    from openpyxl import load_workbook
    import io
    need(r["page_url"] in set(quarter_pages(cutoff)),"quarter release identity")
    page=base64.b64decode(r["page_b64"],validate=True)
    need(sha(page)==r["page_sha"] and discover(page,r["page_url"],source)=={r["url"]},"release link replay")
    raw=base64.b64decode(r["b64"],validate=True);need(sha(raw)==r["sha"],"workbook digest")
    return load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
def ordinal(k):return int(k[:4])*4+int(k[-1])
def _promote_spending(d,current,receipt,linked):
    ev=receipt.get("abs_spending_reviewed_v1") or {};rows=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);i=38;s=current["macro"]["AUD"][i]
        need(d["macro"]["AUD"][i]==s and ("AUD",i) not in linked and s.get("context_only") is True,"independent scope")
        need(s["source_series_id"]=="ABS_MHSI_CHAIN_VOLUME_QOQ" and s["unit"]=="% QoQ reale, SA" and s["frequency"]=="quarterly","site identity")
        a=history(s,"Q");result=[];evidence=[]
        for file,code,title,unit,digest in FILES:
            r=ev["rows"][file];need(r["page_url"]==ev["quarter_page"],"same quarterly release");wb=quarter_workbook(r,BASE+file,cutoff)
            try:found=scan(wb,[(i,{"source_series_id":code})])
            finally:wb.close()
            need(len(found[code])==1,"unique source");x=found[code][0]
            need(x["title"]==title and x["unit"]==unit and x["type"]=="Seasonally Adjusted" and x["frequency"]=="Quarter","publisher definition")
            z={}
            for dt,val in x["values"]:
                k=f"{dt.year}-Q{(dt.month-1)//3+1}";q=Decimal(str(val))
                need(k not in z and q.is_finite(),"unique period")
                if ending(k,"Q")<=cutoff:z[k]=q
            result.append(z);evidence.append({"url":r["url"],"sha256":r["sha"],"series_id":code,"page_sha256":r["page_sha"]})
        levels,rates=result;keys=sorted(levels);calc={}
        for p,q in zip(keys,keys[1:]):
            need(ordinal(q)==ordinal(p)+1 and levels[p]>0,"volume continuity")
            calc[q]=((levels[q]/levels[p]-1)*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
        b={k:v for k,v in rates.items() if k>=min(a)}
        need(set(a)<=set(b) and all(k in calc and calc[k]==v for k,v in b.items()),"full published/derived agreement")
        delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in b if k>max(a))
        need(set(b)==set(a)|set(tail) and all(ordinal(q)==ordinal(p)+1 for p,q in zip([max(a)]+tail,tail)),"quarter continuity")
        prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
        if first:
            need(len(a)==24 and fingerprint(a)==OLD and fingerprint(b)==REVIEWED and len(delta)==20 and not tail,"reviewed scope")
            need(all(ev["rows"][file]["sha"]==digest and ev["rows"][file]["url"]==BASE+file for file,_,_,_,digest in FILES),"reviewed source edition")
        else:
            need(fingerprint(history(prior["previous_site_history"],"Q"))==OLD and not delta,"new revision requires review")
        if first or tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail]
            out["values"]=[float(b[k]) for k in sorted(b)];out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
            need(history(out,"Q")==b,"numeric roundtrip")
            rec=copy.deepcopy(prior) if not first else {"status":STATUS,"first_release_PIT_certified":False,"original_site_history_mixed_vintage":True,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
            rec.setdefault("events",[]).append({"as_of":cutoff.isoformat(),"sources":evidence,"added":len(tail),"revised":len(delta),"published_vs_calculated_differences":0})
            out["staging_update_receipt"]=rec;d["macro"]["AUD"][i]=out
            rows.append({"currency":"AUD","site_index":i,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"verified":1,"added":len(tail),"revised":len(delta),"rows":[{"i":i,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a)}]}
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":38,"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}

# Use the existing independently reviewed ABS receipt and continuity path.
def acquire(cutoff):
    from validation.visual28_abs_dwelling_approvals_v1 import acquire as acquire_approvals
    r=_acquire_spending(cutoff)
    r["dwelling_approvals"]=acquire_approvals(cutoff)
    return r
def promote(d,current,receipt,linked):
    from validation.visual28_abs_dwelling_approvals_v1 import promote as promote_approvals
    rows,report=_promote_spending(d,current,receipt,linked)
    ev=(receipt.get("abs_spending_reviewed_v1") or {}).get("dwelling_approvals")
    if ev is None:return rows,report
    extra,check=promote_approvals(d,current,ev,linked)
    report["rows"].append(check)
    report["verified"]+=int(check["status"].startswith("VERIFIED"))
    report["added"]+=check["added"];report["revised"]+=check["revised"]
    return rows+extra,report
