"""Read-only CHF model input audit: verified official stocks vs adjusted growth.
Never imports or modifies acquisition/scoring/frontend. No ranking is generated.
Quarterly Bulletin table 5.1, publications 2/2026, 3/2026, 4/2026.
August revisions retained explicitly; no invented February or missing history.
"""
import hashlib, json, pathlib, sys, zipfile
from decimal import Decimal as D

BASE = "https://www.snb.ch/public/asset/en/www-snb-ch/publications/quarterly-bulletin/2026/"
def bulletin(q):
    return BASE+f"quartbul_2026_{q}_komplett/publications0_en/quartbul_2026_{q}_komplett.en.pdf#page=29"

# [bank loans, total; mortgage claims] percentage changes YoY, adjusted for
# bank classification changes. Latest documented vintage per observation.
VINTAGES = {
    "2026-Q2": {"source": bulletin(2), "rows": {"2026-03":[2.7,3.2],"2026-04":[2.9,3.1],"2026-05":[2.9,3.1]}},
    "2026-Q3": {"source": bulletin(3), "rows": {"2026-06":[3.0,3.0],"2026-07":[3.0,3.1],"2026-08":[3.0,3.1]}},
    "2026-Q4": {"source": bulletin(4), "rows": {"2026-08":[3.3,3.1],"2026-09":[3.5,3.1],"2026-10":[3.2,3.1]}}
}
# Source calendar: https://data.snb.ch/en (next banking publication 21 Dec 09:00).
# Portal quarterly-bulletin selected datasets index does not expose table 5.1.
SPECS = {
    "Credito ipotecario domestico": ("CH_MORTGAGE_CREDIT_DOMESTIC_history_value","EPB@SNB.babilpobm{HYP,I,T,A40}","Domestic mortgage stock, all currencies"),
    "Credito bancario": ("CH_BANK_CREDIT_CUSTOMERS_history_value","EPB@SNB.babilpobm{FKU,T,T,A40}","Amounts due from customers, domestic AND foreign, all currencies, not total domestic bank loans")
}

def audit(p):
    assert hashlib.sha256(p.read_bytes()).hexdigest()=="5dc434fa40d194d9b6851bfaf66b63f55ed44d47f0571007a84d7d69704da409", "unexpected archive digest"
    with zipfile.ZipFile(p) as z:
        assert z.namelist()==["visual28-editorial-evidence.json"]
        a=json.loads(z.read(z.namelist()[0]))
    assert a["checkpoint"]["run"]==50611115642
    rows={r["label"]:r for r in a["macro"]["CHF"]}
    latest, revisions = {}, []
    for vintage, series in VINTAGES.items():
        for month, vals in series["rows"].items():
            if month in latest and latest[month]["values"]!=vals:
                revisions.append({"month":month,"before":latest[month],"after":{"vintage":vintage,"values":vals}})
            latest[month]={"vintage":vintage,"values":vals}
    assert sorted(latest)==[f"2026-{x:02}" for x in range(3,11)]
    assert len(revisions)==1 and revisions[0]["month"]=="2026-08"
    results={}
    for label,(ident,key,definition) in SPECS.items():
        r=rows[label]
        assert r["engine_series_id"]==ident and r["unit"]=="CHF millions" and r["frequency"]=="monthly"
        obs={m[:7]:D(str(v)) for m,v in r["observations"]}
        assert r["last_date"][:7]=="2026-09"
        stock_growth={}
        for month in ("2026-08","2026-09"):
            prior=str(int(month[:4])-1)+month[4:]
            x=(obs[month]/obs[prior]-1)*100
            stock_growth[month]=round(float(x),4)
        results[label]={"identity":ident,"official_key":key,"definition":definition,
                        "last_date":r["last_date"],"unadjusted_stock_yoy_pct":stock_growth,
                        "eligible_for_original_model":False}
    assert results["Credito ipotecario domestico"]["unadjusted_stock_yoy_pct"]=={"2026-08":1.549,"2026-09":1.5315}
    assert results["Credito bancario"]["unadjusted_stock_yoy_pct"]=={"2026-08":12.6898,"2026-09":14.8083}
    housing=rows["Investimenti reali in costruzioni QoQ"]
    assert housing["source_series_id"]=="inv_constr/real/csa:QoQ"
    assert housing["unit"]=="% QoQ SA" and housing["frequency"]=="quarterly"
    q=housing["observations"][-4:]
    return {"status":"RESEARCH_ONLY_HOLD","model_changed":False,"publication_authorized":False,
            "source_vintages":VINTAGES,"official_adjusted_yoy_latest_documented":latest,"revisions":revisions,
            "canonical_stock_audit":results,
            "housing_alternative":{"definition":"Real construction investment, not mortgage finance; existing context series; methodology change requiring validation and approval",
                                   "source":housing["source_url"],"source_series_id":housing["source_series_id"],"recent_observations":q},
            "remaining":"Only eight contiguous months of adjusted credit growth documented here. No robust historical percentiles, no point-in-time certification, no monthly automated equivalent verified. A substituted feature requires a separate methodological decision.",
            "next_banking_publication":"2026-12-21T09:00:00+01:00","next_yield_publication":"2027-01-04"}

if __name__=="__main__":
    print(json.dumps(audit(pathlib.Path(sys.argv[1])),ensure_ascii=False,indent=2))
