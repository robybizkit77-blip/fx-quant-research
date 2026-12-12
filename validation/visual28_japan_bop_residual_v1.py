"""Four Japanese official BPM6 balances; exact historical comparison, preliminary flags preserved."""
import base64,copy,csv,io,json,re
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"i\":62,\"label\":\"Partite correnti · saldo destagionalizzato\",\"unit\":\"Mld JPY, SA\",\"frequency\":\"monthly\",\"id\":\"JPMOF_CA_SA\",\"engine\":null,\"site_url\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-a/6s-a-2.csv\",\"source\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-a/6s-a-2.csv\",\"source_sha\":\"7a752cee7c39cf80b568ccbd93cd85ac63dc364a241545e87000e06274503ebe\",\"linked\":false,\"n\":369,\"overlap\":369,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"different_6dp\":0,\"examples\":[],\"added\":1,\"tail\":[[\"2026-10\",\"1183.4\"]],\"old\":\"92e9159b81f1b69ffd11e1c2b3b74e9aa7897e218909444d24f682db54ffdb77\",\"current\":\"2ad01d8cfd8ae1825cfe6fddeaa8122a6db7260947c89ca05575b007dddd9ce2\",\"column\":4,\"prior_sha\":\"260a4dabfb8935e9b220bf4d974f316305e7221d440ca598d17faf3f9cfc5b84\",\"preliminary\":[\"2026-07\",\"2026-08\",\"2026-09\",\"2026-10\"]},{\"i\":63,\"label\":\"Partite correnti · saldo non destagionalizzato\",\"unit\":\"Mld JPY, NSA\",\"frequency\":\"monthly\",\"id\":\"JPMOF_CA_NSA\",\"engine\":null,\"site_url\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-1/6s-1-4.csv\",\"source\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-1/6s-1-4.csv\",\"source_sha\":\"cb657f078b947299ebc60447d6bed1a3ef4fc56a54bb1b7d6942a56dce261293\",\"linked\":false,\"n\":369,\"overlap\":369,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"different_6dp\":0,\"examples\":[],\"added\":1,\"tail\":[[\"2026-10\",\"1903.4\"]],\"old\":\"5827e55c703e08217d46041a85a02e1f767293454e644a247303da32a97d9608\",\"current\":\"e0d3cbd27363e145e263bb10604d19f518e6d651f38f8ada6dce5c3fe47f2705\",\"column\":4,\"prior_sha\":\"e990a0b53c32180e297f72a83d8920112567390d8e1da21170a13afa4c20afcb\",\"preliminary\":[\"2026-07\",\"2026-08\",\"2026-09\",\"2026-10\"]},{\"i\":64,\"label\":\"Redditi primari · saldo destagionalizzato\",\"unit\":\"Mld JPY, SA\",\"frequency\":\"monthly\",\"id\":\"JPMOF_PRIMARY_INCOME_SA\",\"engine\":null,\"site_url\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-a/6s-a-2.csv\",\"source\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-a/6s-a-2.csv\",\"source_sha\":\"7a752cee7c39cf80b568ccbd93cd85ac63dc364a241545e87000e06274503ebe\",\"linked\":false,\"n\":369,\"overlap\":369,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"different_6dp\":0,\"examples\":[],\"added\":1,\"tail\":[[\"2026-10\",\"2715\"]],\"old\":\"41653e029e07ab86dea98b6844a06a69098a6798467c62ff9f1f2313d4350e1f\",\"current\":\"b636b8c404e1d9f74fe13e61fbf941b7fa6655a80a0d4d9104f8d066b1d4cf2b\",\"column\":10,\"prior_sha\":\"260a4dabfb8935e9b220bf4d974f316305e7221d440ca598d17faf3f9cfc5b84\",\"preliminary\":[\"2026-07\",\"2026-08\",\"2026-09\",\"2026-10\"]},{\"i\":65,\"label\":\"Bilancia beni e servizi BPM6 · saldo destagionalizzato\",\"unit\":\"Mld JPY, SA\",\"frequency\":\"monthly\",\"id\":\"JPMOF_GOODS_SERVICES_SA\",\"engine\":null,\"site_url\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-a/6s-a-2.csv\",\"source\":\"https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-a/6s-a-2.csv\",\"source_sha\":\"7a752cee7c39cf80b568ccbd93cd85ac63dc364a241545e87000e06274503ebe\",\"linked\":false,\"n\":369,\"overlap\":369,\"missing\":0,\"extra\":0,\"different\":0,\"max_abs_difference\":\"0.0\",\"different_6dp\":0,\"examples\":[],\"added\":1,\"tail\":[[\"2026-10\",\"-1108\"]],\"old\":\"b1cc971aa692ee7f6df6b61efe211c2e566e52711c895312221d85e7a4f9edf0\",\"current\":\"c75b9ca742bcda056321132c39f494c73d013a32184a404ba10de018c39a0f05\",\"column\":5,\"prior_sha\":\"260a4dabfb8935e9b220bf4d974f316305e7221d440ca598d17faf3f9cfc5b84\",\"preliminary\":[\"2026-07\",\"2026-08\",\"2026-09\",\"2026-10\"]}]")
URLS={p["source"] for p in SPECS}
def acquire(d,cutoff):
    rows={}
    for u in sorted(URLS):
        try:
            b,h=get(u);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
            rows[u]={"status":"ACQUIRED","sha":h,"b64":base64.b64encode(b).decode()}
        except Exception as e:rows[u]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"sources":rows}
def parse(ev,p):
    r=ev["sources"][p["source"]];need(r["status"]=="ACQUIRED","source unavailable")
    b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"source digest")
    try:t=list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))
    except UnicodeDecodeError:t=list(csv.reader(io.StringIO(b.decode("cp932"))))
    need("Japan's Balance of Payments" in t[6][0] and "BPM6" in str(t[:22]),"BPM6 identity")
    need(t[9][0].strip()==("Not seasonally adjusted" if p["i"]==63 else "Current account (Seasonally-adjusted)"),"seasonal adjustment")
    need("100millionYen" in re.sub(r"\s+","",t[12][0]),"official units")
    months=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    col=p["column"];year=None;v={};flags=[]
    for row in t[13:]:
        if len(row)<=col:continue
        ys=row[2].strip();m=re.fullmatch(r"("+"|".join(months)+r")(?:\(P\))?",row[3].strip())
        if re.fullmatch(r"\d{4}",ys):year=int(ys)
        if not m or year is None:continue
        k=f"{year}-{months.index(m[1])+1:02d}"
        if not row[col].strip() or row[col].strip() in {"-","--","…"}:continue
        q=Decimal(row[col].strip().replace(",",""))/10;need(q.is_finite() and k not in v,"unique month");v[k]=q
        if "(P)" in row[3]:flags.append(k)
    return v,flags,r["sha"]
def promote(d,current,receipt,linked):
    ev=receipt.get("japan_bop_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["JPY"][i];need(d["macro"]["JPY"][i]==s and ("JPY",i) not in linked,"independent scope")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"],p["site_url"]),"site identity")
            a=history(s,"M");v,flags,h=parse(ev,p);v={k:q for k,q in v.items() if ending(k,"M")<=cutoff}
            need(len(a)>=p["n"] and a=={k:q for k,q in v.items() if min(a)<=k<=max(a)},"full exact overlap")
            tail=sorted((k,q) for k,q in v.items() if k>max(a))
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k,q in tail];out["values"] += [float(q) for k,q in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"M")==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"JAPAN_BOP_RESIDUAL_VERIFIED","source_url":p["source"],"source_sha256":h,"as_of":cutoff.isoformat(),"added":len(tail),"preliminary_periods":[k for k in flags if k in v],"first_release_PIT_certified":False}
                d["macro"]["JPY"][i]=out;rows.append({"currency":"JPY","site_index":i,"label":p["label"],"state":"APPENDED","reason":"JAPAN_BOP_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
