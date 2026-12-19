"""ECB financial stress and effective exchange rate, reviewed official revisions and preserved prior history."""
import base64,copy,csv,io,json
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_reviewed_dec18_vintages_v1 import approved,PINS,REVIEW_RUN,ARCHIVE_RUN,archived_row
from validation.visual28_eurostat_ecb_v1 import history as daily_history,period,datestr
from validation.visual28_eurostat_full_revision_v1 import fingerprint
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"currency\":\"EUR\",\"i\":15,\"label\":\"CISS — stress finanziario\",\"unit\":\"Index\",\"frequency\":\"daily\",\"id\":null,\"engine\":\"EA_CISS_history_value\",\"site_url\":\"https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json\",\"source\":\"https://data-api.ecb.europa.eu/service/data/CISS/D.U2.Z0Z.4F.EC.SS_CIN.IDX?format=csvdata&startPeriod=2026-10-05&endPeriod=2026-12-12\",\"source_sha\":\"be5067b5508cbcb09156d6c4b1b399ad5b41d585492b29ac9f7176a5495c4259\",\"linked\":false,\"provenance\":{\"status\":\"ECB_CURRENT_REVISED_HISTORY_NOT_PIT\"},\"n\":38,\"overlap\":38,\"missing\":0,\"extra\":0,\"different\":38,\"max_abs_difference\":\"0.000058820739734671\",\"examples\":[[\"2026-11-20\",\"0.02262097281164032\",\"0.02256929881225104\"],[\"2026-11-23\",\"0.027663314181409288\",\"0.027665049961300217\"],[\"2026-11-24\",\"0.028929188884891373\",\"0.028954724001515986\"],[\"2026-11-25\",\"0.03806786870828527\",\"0.038119683288000146\"]],\"tail\":[[\"2026-12-04\",\"0.03130770750710667\"],[\"2026-12-07\",\"0.027034484411420163\"],[\"2026-12-08\",\"0.02526617311174356\"],[\"2026-12-09\",\"0.023104345133539737\"],[\"2026-12-10\",\"0.015515333653500466\"]],\"added\":11,\"old\":\"6b35a20e76d5b71449fac7aef0925d5f713f9f9966c5b1f3f7cfa8054b329500\",\"current\":\"866f689e51008fd9ceed8980036c5708b9042d409d038e2ea659751b9a466073\",\"key\":\"CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX\",\"meta\":{\"TITLE\":\"NEW CISS - Composite Indicator of Systemic Stress.\",\"TITLE_COMPL\":\"Euro area (changing composition), New Composite Indicator of Systemic Stress (CISS), Index\",\"UNIT\":\"PURE_NUMB\",\"UNIT_MULT\":\"0\",\"FREQ\":\"D\",\"DECIMALS\":\"4\"}},{\"currency\":\"EUR\",\"i\":16,\"label\":\"EUR effective exchange rate\",\"unit\":\"Index\",\"frequency\":\"daily\",\"id\":null,\"engine\":\"EA_EER40_NOMINAL_history_value\",\"site_url\":\"https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json\",\"source\":\"https://data-api.ecb.europa.eu/service/data/EXR/D.E03.EUR.EN00.A?format=csvdata&startPeriod=2026-10-07&endPeriod=2026-12-12\",\"source_sha\":\"9367542dc394fd2dc0142e4c5a56661cd7abe3f3bac4fea25ef2d7c11527d078\",\"linked\":false,\"provenance\":{\"status\":\"ECB_CURRENT_REVISED_HISTORY_NOT_PIT\"},\"n\":38,\"overlap\":38,\"missing\":0,\"extra\":0,\"different\":1,\"max_abs_difference\":\"0.0006\",\"examples\":[[\"2026-11-27\",\"125.6517\",\"125.6511\"]],\"tail\":[[\"2026-12-07\",\"125.1456\"],[\"2026-12-08\",\"125.1012\"],[\"2026-12-09\",\"125.3172\"],[\"2026-12-10\",\"125.2193\"],[\"2026-12-11\",\"125.0834\"]],\"added\":10,\"old\":\"6928f96eccd8fd185fe0b52c629d6028b69a909d632bce6f514280ab3a564d3f\",\"current\":\"4deb3c834eb6e3a9c0130fc8428a6180bf79d863acbbeabe51e238cbc299fa87\",\"key\":\"EXR.D.E03.EUR.EN00.A\",\"meta\":{\"TITLE\":\"Euro nominal effective exchange rate against broad group of trading partners (EER-40), nominal\",\"TITLE_COMPL\":\"Euro nominal effective exchange rate against broad group of trading partners (EER-40), nominal\",\"UNIT\":\"POINTS\",\"UNIT_MULT\":\"0\",\"FREQ\":\"D\",\"DECIMALS\":\"4\"}}]")
STATUS="ECB_FINANCIAL_REVIEWED_VERIFIED"
# Explicit second reviewed edition; no general automatic revision permission.
ACTIVE={15:{"old":"866f689e51008fd9ceed8980036c5708b9042d409d038e2ea659751b9a466073","current":"07fc615368c6eb22f741ef3a9a51812e1f3b59b895ec53ef5176d12f870f3adf","sha":"f5309300db8a80a0ee78b8bc2cc28d149d6ed24c378651b7a3864752137b437c","revised":15,"added":1},16:{"old":"4deb3c834eb6e3a9c0130fc8428a6180bf79d863acbbeabe51e238cbc299fa87","current":"0f534a5dfe41f6bd6b936731e12545f8f00edf603a435d6d044d9e3839412a19","sha":"0fb7ee585931ebed514e5ec8e314e2c31170b7fe3000af4e2560d7a8668e76fd","revised":1,"added":1}}
ACTIVE_NEXT={15:{"old":"07fc615368c6eb22f741ef3a9a51812e1f3b59b895ec53ef5176d12f870f3adf","current":"2e74a0b482803121a9291d88a7b46ff6362d699dee69ed078fb4e182498b7417","sha":"42539d2b1819e59fb8e7a7a7d1705e672bbd8cd44146d400ec0f1fcb7ae2151b","revised":2,"added":0}}
DEC15_EXR={"sha":"01d594a16a16e1a905db7edf5db7eba548006ea3598c90fd9eb738db051f6b9e","old":"0f534a5dfe41f6bd6b936731e12545f8f00edf603a435d6d044d9e3839412a19","current":"87c16bdeb1acba0091710e99316345ade3784ba3bf99b11864253dc3368072e6","revised":1,"added":1}
def history(s):return {k:Decimal(str(v)) for k,v in daily_history(s,"D").items()}
def route(p,a,cutoff):
    return "https://data-api.ecb.europa.eu/service/data/"+p["key"].replace(".","/",1)+"?"+urlencode({"format":"csvdata","startPeriod":min(a),"endPeriod":cutoff.isoformat()})
def acquire(d,cutoff):
    rows={}
    for p in SPECS:
        i=p["i"]
        try:
            u=route(p,history(d["macro"]["EUR"][i]),cutoff);raw,h=get(u);need(0<len(raw)<=4000000 and sha(raw)==h,"source digest")
            rows[str(i)]={"status":"ACQUIRED","url":u,"sha":h,"b64":base64.b64encode(raw).decode()}
        except Exception as e:rows[str(i)]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return recover_exchange({"cutoff":cutoff.isoformat(),"rows":rows},d)
def promote(d,current,receipt,linked):
    ev=receipt.get("ecb_financial_reviewed_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["EUR"][i];need(d["macro"]["EUR"][i]==s and ("EUR",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["site_url"]),"site identity")
            need(s["current_vintage_provenance"]==p["provenance"],"pinned provenance")
            a=history(s);r=ev["rows"][str(i)];source_cutoff=cutoff
            if "archived_checkpoint_run" in r:
                pin=PINS["ecb_financial_reviewed:16"]
                need(i==16 and r["archived_checkpoint_run"]==ARCHIVE_RUN and r["archived_cutoff"]=="2026-12-18" and r["sha"]==pin["digests"]["sha"] and fingerprint(a)==pin["old"],"ECB archive provenance")
                source_cutoff=date.fromisoformat(r["archived_cutoff"]);need(source_cutoff<=cutoff,"archive cutoff")
            need(r["status"]=="ACQUIRED" and r["url"]==route(p,a,source_cutoff),"source route")
            raw=base64.b64decode(r["b64"],validate=True);need(0<len(raw)<=4000000 and sha(raw)==r["sha"],"source digest")
            v={}
            for x in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
                need(x["KEY"]==p["key"] and all(x.get(k)==q for k,q in p["meta"].items()),"publisher identity")
                if not x["OBS_VALUE"]:continue
                k=x["TIME_PERIOD"];q=Decimal(x["OBS_VALUE"]);need(k not in v and q.is_finite() and min(a)<=k and date.fromisoformat(k)<=source_cutoff,"unique eligible observation");v[k]=q
            normalized={k:Decimal(str(float(q))) for k,q in v.items()}
            b={k:q for k,q in normalized.items() if k<=max(a)};need(set(a)==set(b),"complete period coverage")
            delta=[k for k in a if a[k]!=b[k]];tail=sorted(k for k in v if k>max(a));prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
            if first:
                need(r["sha"]==p["source_sha"] and fingerprint(a)==p["old"] and fingerprint(v)==p["current"] and len(delta)==p["different"] and len(tail)==p["added"],"reviewed edition")
            else:
                need(fingerprint(history(prior["previous_site_history"]))==p["old"],"original vintage preservation")
                dec18=False
                if delta and fingerprint(a)==PINS["ecb_financial_reviewed:"+str(i)]["old"]:
                    pin=approved("ecb_financial_reviewed:"+str(i),a,v,{"sha":r["sha"]},comparison=normalized);dec18=True
                elif delta:
                    pin=ACTIVE_NEXT[i] if i in ACTIVE_NEXT and fingerprint(a)==ACTIVE_NEXT[i]["old"] else ACTIVE[i]
                    if i==16 and fingerprint(a)==DEC15_EXR["old"]:pin=DEC15_EXR
                    need(fingerprint(a)==pin["old"] and fingerprint(v)==pin["current"] and r["sha"]==pin["sha"] and len(delta)==pin["revised"] and len(tail)==pin["added"],"active revision requires review")
            if delta or tail:
                out=copy.deepcopy(s);out["dates"] += [datestr(k,"D",s["last_date"]) for k in tail];out["values"]=[float(v[period(k,"D")]) for k in out["dates"]]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out)==normalized,"float representation roundtrip")
                rec=copy.deepcopy(prior) if not first else {"status":STATUS,"reviewed_run":49018595904,"original_archive_bytes_verified":False,"first_release_PIT_certified":False,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt")}
                if delta and not first:
                    rec.setdefault("reviewed_active_vintages",[]).append({"reviewed_run":REVIEW_RUN if dec18 else 49601848532 if pin is DEC15_EXR else 49586425995 if pin is ACTIVE_NEXT.get(i) else 49337845970,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"source_sha256":r["sha"]})
                rec.setdefault("events",[]).append({**({"archived_checkpoint_run":ARCHIVE_RUN,"source_archive_cutoff":source_cutoff.isoformat()} if "archived_checkpoint_run" in r else {}),"as_of":source_cutoff.isoformat(),"source_url":r["url"],"source_sha256":r["sha"],"raw_decimal_fingerprint":fingerprint(v),"added":len(tail),"revised":len(delta)})
                out["staging_update_receipt"]=rec;d["macro"]["EUR"][i]=out
                rows.append({"currency":"EUR","site_index":i,"label":p["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
            reports.append({"i":i,"status":"VERIFIED" if first or tail or delta else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"revised":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}

def recover_exchange(p,current):
    if fingerprint(history(current["macro"]["EUR"][16]))!=PINS["ecb_financial_reviewed:16"]["old"]:return p
    # Prefer the live source if its reviewed identity and exact prefix pass.
    draft={"macro":{"EUR":list(current["macro"]["EUR"])}}
    _,review=promote(draft,current,{"ecb_financial_reviewed_v1":p},set())
    if not any(r["i"]==16 and r["status"]=="BLOCKED_REVIEW" for r in review["rows"]):return p
    try:
        p["rows"]["16"]=archived_row("ecb_financial_reviewed_v1",16)
        print("PINNED_ECB_ARCHIVE_RECOVERED",ARCHIVE_RUN,flush=True)
    except Exception as e:print("PINNED_ECB_ARCHIVE_UNAVAILABLE",str(e)[:200],flush=True)
    return p
