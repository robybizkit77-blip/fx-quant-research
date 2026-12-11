"""Four Japanese government yield curves: merge official history and latest CSV, atomic rates views."""
import base64,copy,csv,io,json,re
from datetime import date,datetime
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_daily_yields_residual_v1 import hist,append
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"c\":\"JPY\",\"i\":16,\"label\":\"Rendimento 10Y\",\"unit\":\"%\",\"frequency\":\"daily\",\"id\":\"10Y\",\"engine\":\"JPY_RATES_2016_2026_10Y\",\"source\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"linked\":true,\"registry\":[{\"section\":\"rates\",\"c\":\"JPY\",\"k\":\"history10\",\"label\":\"Rendimento 10Y\",\"macro_identity\":{\"label\":\"Rendimento 10Y\",\"unit\":\"%\",\"source_url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"source_series_id\":\"10Y\",\"engine_series_id\":\"JPY_RATES_2016_2026_10Y\",\"frequency\":\"daily\"},\"view_identity\":{\"label\":\"Rendimento 10Y\",\"unit\":\"%\",\"source_url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"source_series_id\":\"10Y\",\"engine_series_id\":null,\"frequency\":null}}],\"metadata\":{\"tenor\":\"10Y\",\"header\":[\"Date\",\"1Y\",\"2Y\",\"3Y\",\"4Y\",\"5Y\",\"6Y\",\"7Y\",\"8Y\",\"9Y\",\"10Y\",\"15Y\",\"20Y\",\"25Y\",\"30Y\",\"40Y\"]},\"url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"sha\":\"85710e5037db557a8e1a81455f477c0e07738e3b041c7dda6d7c8248eda15908\",\"n\":1932,\"overlap\":1927,\"missing\":5,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.000\",\"examples\":[],\"added\":0,\"tail\":[],\"old\":\"3ce6b178a6fe3daf00a979765b566a54492c10ab7fb8e70eac316e875870d1fc\",\"current\":\"0bc67eeb6033ca6501d9dd4b245a2596fb6e540557f3c915431776651540a156\",\"publication\":false},{\"c\":\"JPY\",\"i\":17,\"label\":\"Rendimento 2Y\",\"unit\":\"%\",\"frequency\":\"daily\",\"id\":\"2Y\",\"engine\":\"JPY_RATES_2016_2026_2Y\",\"source\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"linked\":true,\"registry\":[{\"section\":\"rates\",\"c\":\"JPY\",\"k\":\"history2\",\"label\":\"Rendimento 2Y\",\"macro_identity\":{\"label\":\"Rendimento 2Y\",\"unit\":\"%\",\"source_url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"source_series_id\":\"2Y\",\"engine_series_id\":\"JPY_RATES_2016_2026_2Y\",\"frequency\":\"daily\"},\"view_identity\":{\"label\":\"Rendimento 2Y\",\"unit\":\"%\",\"source_url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"source_series_id\":\"2Y\",\"engine_series_id\":null,\"frequency\":null}}],\"metadata\":{\"tenor\":\"2Y\",\"header\":[\"Date\",\"1Y\",\"2Y\",\"3Y\",\"4Y\",\"5Y\",\"6Y\",\"7Y\",\"8Y\",\"9Y\",\"10Y\",\"15Y\",\"20Y\",\"25Y\",\"30Y\",\"40Y\"]},\"url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"sha\":\"85710e5037db557a8e1a81455f477c0e07738e3b041c7dda6d7c8248eda15908\",\"n\":1932,\"overlap\":1927,\"missing\":5,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.000\",\"examples\":[],\"added\":0,\"tail\":[],\"old\":\"46a0c5fa5b9938afdff977179aad61cc472a6bd457e733f323a2a2618de6ed2a\",\"current\":\"f4b5ffbe1fd163ef3280476edc830734f3309db500e08c69b17e3ea74966e8a7\",\"publication\":false},{\"c\":\"JPY\",\"i\":18,\"label\":\"Rendimento 30Y\",\"unit\":\"%\",\"frequency\":\"daily\",\"id\":\"30Y\",\"engine\":\"JPY_RATES_2016_2026_30Y\",\"source\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"linked\":false,\"registry\":[],\"metadata\":{\"tenor\":\"30Y\",\"header\":[\"Date\",\"1Y\",\"2Y\",\"3Y\",\"4Y\",\"5Y\",\"6Y\",\"7Y\",\"8Y\",\"9Y\",\"10Y\",\"15Y\",\"20Y\",\"25Y\",\"30Y\",\"40Y\"]},\"url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"sha\":\"85710e5037db557a8e1a81455f477c0e07738e3b041c7dda6d7c8248eda15908\",\"n\":1932,\"overlap\":1927,\"missing\":5,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.000\",\"examples\":[],\"added\":0,\"tail\":[],\"old\":\"d8730916dd9cba11c586a54e688c0a005780b66336cd00d696da4974cc8dbe07\",\"current\":\"aeee64453ede747afe9a82b7c0c2642483ac03891051fae548a5045ac9d0e6b4\",\"publication\":false},{\"c\":\"JPY\",\"i\":19,\"label\":\"Rendimento 5Y\",\"unit\":\"%\",\"frequency\":\"daily\",\"id\":\"5Y\",\"engine\":\"JPY_RATES_2016_2026_5Y\",\"source\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"linked\":false,\"registry\":[],\"metadata\":{\"tenor\":\"5Y\",\"header\":[\"Date\",\"1Y\",\"2Y\",\"3Y\",\"4Y\",\"5Y\",\"6Y\",\"7Y\",\"8Y\",\"9Y\",\"10Y\",\"15Y\",\"20Y\",\"25Y\",\"30Y\",\"40Y\"]},\"url\":\"https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv\",\"sha\":\"85710e5037db557a8e1a81455f477c0e07738e3b041c7dda6d7c8248eda15908\",\"n\":1932,\"overlap\":1927,\"missing\":5,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.000\",\"examples\":[],\"added\":0,\"tail\":[],\"old\":\"36224bd60fbaa81642df213e2e5ca3297d2ea743b316fc54e7630781251ba233\",\"current\":\"49da0632cc3e65b7b57c5547b140df377975f258c67825143aaa713325b65264\",\"publication\":false}]")
URLS=["https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv","https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"]
def acquire(d,cutoff):
    try:
        sources={}
        for u in URLS:
            b,h=get(u);need(0<len(b)<=8_000_000 and sha(b)==h,"source digest")
            sources[u]={"sha":h,"b64":base64.b64encode(b).decode()}
        return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"sources":sources}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def parse(ev,cutoff):
    need(ev["status"]=="ACQUIRED" and set(ev["sources"])==set(URLS),"official source pair")
    v={p["id"]:{} for p in SPECS}
    for u in URLS:
        r=ev["sources"][u];b=base64.b64decode(r["b64"],validate=True)
        need(0<len(b)<=8_000_000 and sha(b)==r["sha"],"source digest")
        try:t=list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))
        except UnicodeDecodeError:t=list(csv.reader(io.StringIO(b.decode("cp932"))))
        header=SPECS[0]["metadata"]["header"]
        heads=[i for i,x in enumerate(t) if [z.strip() for z in x]==header]
        need(len(heads)==1 and "(Unit : %)" in t[heads[0]-1],"official rates header")
        seen=set()
        for row in t[heads[0]+1:]:
            if not row or not row[0].strip():continue
            if row[0].strip()=="※If you cannot download the latest csv data, please clear the browser's cache and download again.":
                need(u==URLS[1] and not any(x.strip() for x in row[1:]),"known footer");continue
            k=datetime.strptime(row[0].strip(),"%Y/%m/%d").date().isoformat()
            need(k not in seen and len(row)==len(header),"daily row shape");seen.add(k)
            if date.fromisoformat(k)>cutoff:continue
            for tenor in v:
                x=row[header.index(tenor)].strip()
                if x in {"","-","--","NA","N/A"}:continue
                q=Decimal(x);need(q.is_finite() and (k not in v[tenor] or v[tenor][k]==q),"official file overlap");v[tenor][k]=q
    return v
def promote(d,current,receipt,linked,regs):
    ev=receipt.get("jgb_direct_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);source=parse(ev,cutoff)
    except Exception as e:return [],{"verified":0,"added":0,"rows":[{"i":p["i"],"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]} for p in SPECS]}
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and (("JPY",i) in linked)==p["linked"],"scope")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["source"]),"site identity")
            a=hist(s);v=source[p["id"]];need(len(a)>=p["n"] and a=={k:q for k,q in v.items() if min(a)<=k<=max(a)},"full exact overlap")
            tail=sorted((k,q) for k,q in v.items() if k>max(a));refs=[x for x in regs if x["c"]=="JPY" and x["label"]==p["label"] and same(s,x["macro_identity"])]
            need(refs==p["registry"],"registry identity")
            views=[]
            for ref in refs:
                sec,k=ref["section"],ref["k"];old=current[sec]["JPY"][k]
                need(sec=="rates" and same(old,ref["view_identity"]) and d[sec]["JPY"][k]==old,"view identity")
                h=hist(old);need(max(h)==max(a) and h=={k:q for k,q in a.items() if min(h)<=k<=max(h)},"view overlap")
                if tail:views.append((sec,k,append(old,tail)))
            if tail:
                out=append(s,tail);out["staging_update_receipt"]={"status":"JGB_DIRECT_RESIDUAL_VERIFIED","source_sha256":{u:r["sha"] for u,r in ev["sources"].items()},"source_series_id":p["id"],"as_of":cutoff.isoformat(),"first_release_PIT_certified":False,"added":len(tail)}
                d["macro"]["JPY"][i]=out
                for sec,k,view in views:d[sec]["JPY"][k]=view
                rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"APPENDED","reason":"JGB_DIRECT_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
