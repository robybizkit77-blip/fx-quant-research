"""Merge only independent, receipt-backed append-only rows from a private assembly.
This is a continuity gate, not source acquisition or production publication.
The caller must supply authenticated artifacts and pin both file digests.
"""
import argparse, copy, hashlib, json, math, re
from pathlib import Path
PAT = re.compile(rb'<script id="snapshot" type="application/json">(.*?)</script>', re.S)
REG = re.compile(rb'const verifiedSharedSeries=(\[.*?\]);', re.S)
MUTABLE = {'dates','values','last_date','last_value','observation_count','staging_update_receipt'}
PASS = {'DIRECT_APPEND_TESTED','UNPUBLISHED_SHADOW'}

def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(ok, msg):
    if not ok: raise ValueError(msg)
def read(raw):
    m=list(PAT.finditer(raw)); need(len(m)==1,'snapshot marker')
    return json.loads(m[0].group(1))
def meta(row): return {k:v for k,v in row.items() if k not in MUTABLE}
def rowcheck(row):
    ds,vs=row['dates'],row['values']
    need(len(ds)==len(vs)==row['observation_count'] and len(ds)>0,'observation count')
    need(len(set(ds))==len(ds) and all(isinstance(t,str) and t for t in ds),'duplicate or invalid periods')
    need(all(type(v) in (float,int) and math.isfinite(v) for v in vs),'nonfinite observation')
    need(row['last_date']==ds[-1] and row['last_value']==vs[-1],'last observation mismatch')
def same(x,identity): return all(x.get(k)==v for k,v in identity.items())
def links(raw,data):
    rr=list(REG.finditer(raw)); need(len(rr)==1,'registry marker'); regs=json.loads(rr[0].group(1)); need(len(regs)==46,'registry count')
    linked=set()
    for r in regs:
        c,k,sec=r['c'],r['k'],r['section']; hits=[i for i,x in enumerate(data['macro'][c]) if x['label']==r['label'] and same(x,r['macro_identity'])]
        v=data[sec][c][k]; need(len(hits)==1 and same(v,r['view_identity']),'registry identity')
        x=data['macro'][c][hits[0]]; linked.add((c,hits[0])); month=x['frequency']=='monthly'
        def keys(z): return [t[:7] if month else t for t in z['dates']]
        a,b=keys(x),keys(v); av,bv=dict(zip(a,x['values'])),dict(zip(b,v['values'])); common=av.keys()&bv.keys()
        need(len(a)==len(av)==len(x['values']) and len(b)==len(bv)==len(v['values']) and common and all(av[t]==bv[t] for t in common) and a[-1]==b[-1],'registry data')
    return linked

def count(d): return sum(len(x['dates']) for rows in d['macro'].values() for x in rows)
# Narrow admission: only the two actual source-backed shared rate rows
# that passed the archived 9 Dec replay. Other dependencies stay blocked.
REVIEWED_SHARED_RATES = {
    ("USD","US_DFII10_history_DFII10","Real yield 10Y"): ("rates","real"),
    ("USD","US_T10YIE_history_T10YIE","Breakeven 10Y"): ("rates","breakeven"),
    ("CAD","CAD_RATES_2016_2026_2Y","Rendimento 2Y"): ("rates","history2"),
    ("CAD","CAD_RATES_2016_2026_10Y","Rendimento 10Y"): ("rates","history10"),
    ("CAD","CAD_RATES_2016_2026_RealLong","Rendimento Real long yield"): ("rates","real_long"),
    ("EUR","EA_EXCESS_LIQUIDITY_history_value","Liquidità in eccesso"): ("liq","liquidity"),
}
# Exact source identities with no registered separate graph.
REVIEWED_STANDALONE_RATES = {
    ("USD","US_DGS5_history_DGS5","Treasury 5Y"),
    ("USD","US_DGS30_history_DGS30","Treasury 30Y"),
    ("CAD","CAD_RATES_2016_2026_5Y","Rendimento 5Y"),
    ("CAD","CAD_RATES_2016_2026_Long","Rendimento Long bond"),
}
# Two ongoing publisher receipts from the existing guarded FRED acquisition.
# Do not generalize this admission to arbitrary non-linked series.
REVIEWED_STANDALONE_FRED = {
    ("USD","US_MORTGAGE30US_history_MORTGAGE30US","Mutuo 30Y"): ("MORTGAGE30US","Percent","weekly"),
    ("USD","US_DTWEXBGS_history_value","Dollaro trade-weighted"): ("DTWEXBGS","Index Jan 2006=100","daily"),
}
def reviewed_standalone_fred(c,x,y):
    pin=REVIEWED_STANDALONE_FRED.get((c,x.get("engine_series_id"),x.get("label")))
    if not pin:return False
    source,unit,frequency=pin
    r=y.get("staging_update_receipt") or {}
    return (x.get("unit")==unit and x.get("frequency")==frequency
            and r.get("status")=="UNPUBLISHED_SHADOW"
            and r.get("source_series_id")==source
            and r.get("source_units_verified")==unit
            and r.get("source_frequency")==frequency.capitalize()
            and r.get("first_release_PIT_certified") is False
            and r.get("model_estimate_not_market_quote") is False
            and all(re.fullmatch(r"[a-f0-9]{64}",str(r.get(k,""))) for k in ("source_csv_sha256","source_metadata_sha256"))
            and type(r.get("overlap_exact")) is int and r["overlap_exact"]>0)
# Exact identities already authenticated by guarded publisher acquisition.
# For linked rows the canonical registry must validate both histories atomically.
REVIEWED_PUBLISHER_CONTRACTS = {
    ("CHF","CH_MORTGAGE_CREDIT_DOMESTIC_history_value","Credito ipotecario domestico"):
        ("EPB@SNB.babilpobm{HYP,I,T,A40}","CHF millions","monthly",None,("source_csv_sha256","source_metadata_sha256")),
    ("CHF","CH_BANK_CREDIT_CUSTOMERS_history_value","Credito bancario"):
        ("EPB@SNB.babilpobm{FKU,T,T,A40}","CHF millions","monthly",("liq","credit"),("source_csv_sha256","source_metadata_sha256")),
    ("CHF","CH_MORTGAGE_RATE_FIXED_3_5Y_history_value","Tasso mutuo fisso 3–5Y"):
        ("EPB@SNB.zikredlauf{FH,L35J,MP0}","Percent per annum","monthly",None,("source_csv_sha256","source_metadata_sha256")),
    ("EUR","EA_EUROSYSTEM_TOTAL_ASSETS_history_value","Eurosistema — totale attivi"):
        ("ILM.W.U2.C.T000000.Z5.Z01","EUR millions","weekly",None,("source_csv_sha256",)),
    ("GBP","UK_BOE_APF_LOAN_history_value","BoE — APF loan"):
        ("RPWZ4TM","GBP millions","weekly",None,("source_csv_sha256",)),
    ("GBP","UK_BOE_RESERVE_BALANCES_history_value","BoE — reserve balances"):
        ("RPWB56A","GBP millions","weekly",("liq","liquidity"),("source_csv_sha256",)),
    ("AUD","AU_FCMYGBAG5D_history_FCMYGBAG5D","Fcmygbag5D"):
        ("FCMYGBAG5D","% p.a.","daily",None,("source_csv_sha256","source_xlsx_sha256")),
    ("AUD","AU_FCMYGBAGID_history_FCMYGBAGID","Fcmygbagid"):
        ("FCMYGBAGID","% p.a.","daily",("rates","real"),("source_csv_sha256","source_xlsx_sha256")),
}
def reviewed_publisher(c,x,y):
    contract=REVIEWED_PUBLISHER_CONTRACTS.get((c,x.get("engine_series_id"),x.get("label")))
    if not contract:return False
    source,unit,frequency,_,hashes=contract
    r=y.get("staging_update_receipt") or {}
    if c=="CHF":
        from urllib.parse import urlparse,parse_qs
        from validation.visual28_swiss_family_v1 import PUBLIC_MONTHLY
        cube,dims,key,official_unit=PUBLIC_MONTHLY[x["engine_series_id"]]
        u=urlparse(r.get("source_url",""));q=parse_qs(u.query)
        if not (r.get("review_contract")=="SNB_PUBLIC_MONTHLY_V1" and r.get("direct_source_checked") is True
                and r.get("official_overlap")==r.get("overlap_exact")==len(x["dates"])
                and r.get("official_unit")==official_unit and r.get("source_scale")=="" and r.get("conversion")=="1"
                and u.scheme=="https" and u.netloc=="data.snb.ch" and u.path=="/api/cube/"+cube+"/data/csv/en"
                and q.get("dimSel")==[",".join(k+"("+v+")" for k,v in dims.items())]
                and q.get("fromDate")==[x["dates"][0][:7]] and r.get("added")==len(y["dates"])-len(x["dates"])):
            return False
    return (x.get("unit")==unit and x.get("frequency")==frequency
            and r.get("status")=="UNPUBLISHED_SHADOW"
            and r.get("source_series_id")==source
            and r.get("first_release_PIT_certified") is False
            and all(re.fullmatch(r"[a-f0-9]{64}",str(r.get(k,""))) for k in hashes)
            and type(r.get("overlap_exact")) is int and r["overlap_exact"]>=20)
# Direct official source checks already performed by existing batch collectors.
# Exact identity only, never a generic relaxation of the continuity gate.
DIRECT_FAMILY = {
    ("USD","US_CPILFESL_history_value","CPI core"):("CPILFESL","Index 1982-1984=100","monthly",None,"FRED",None),
    ("USD","US_CPIAUCSL_history_value","CPI headline"):("CPIAUCSL","Index 1982-1984=100","monthly",None,"FRED",None),
    ("USD","US_PERMIT_history_PERMIT","Permessi edilizi"):("PERMIT","Thousands of Units","monthly",None,"FRED",None),
    ("USD","US_WALCL_history_value","Fed — totale attivi"):("WALCL","Millions of U.S. Dollars","weekly",None,"FRED",None),
    ("USD","US_WRESBAL_history_value","Riserve bancarie"):("WRESBAL","Millions of U.S. Dollars","weekly",None,"FRED",None),
    ("GBP","UK_CPI_CORE_YOY_history_value","CPI core"):("DKO8","Percent","monthly",None,"ONS",0),
    ("GBP","UK_UNEMP_RATE_history_value","Disoccupazione"):("MGSX","%","monthly",None,"ONS",1),
    ("GBP","UK_EMPLOYMENT_RATE_history_value","Tasso di occupazione"):("LF24","Percent","monthly",None,"ONS",1),
    ("AUD","AU_EXCHANGE_SETTLEMENT_BALANCES_history_value","Exchange Settlement balances"):("ARBALESBW","AUD millions","weekly",("liq","liquidity"),"RBA",None),
    ("AUD","AU_RBA_TOTAL_ASSETS_history_value","RBA — totale attivi"):("ARBAATAW","AUD millions","weekly",None,"RBA",None),
}
def reviewed_direct_family(c,x,y):
    from urllib.parse import urlparse,parse_qs
    contract=DIRECT_FAMILY.get((c,x.get("engine_series_id"),x.get("label")))
    if not contract:return False
    source,unit,frequency,_,kind,shift=contract
    r=y.get("staging_update_receipt") or {}
    overlap=r.get("overlap_exact");official=r.get("official_overlap")
    def hashes(*keys):
        return all(re.fullmatch(r"[a-f0-9]{64}",str(r.get(k,""))) for k in keys)
    if not (x.get("unit")==unit and x.get("frequency")==frequency
            and r.get("status")=="UNPUBLISHED_SHADOW" and r.get("first_release_PIT_certified") is False
            and type(overlap) is int and overlap>=20 and type(official) is int and official>=overlap
            and re.fullmatch(r"[a-f0-9]{40}",str(r.get("upstream_blob","")))):return False
    if kind=="FRED":
        url=urlparse(r.get("source_csv_url",""))
        return (r.get("direct_source_checked") is True and r.get("fred_id")==source
                and r.get("id")==x["engine_series_id"] and r.get("currency")==c
                and url.scheme=="https" and url.netloc=="fred.stlouisfed.org"
                and url.path=="/graph/fredgraph.csv" and parse_qs(url.query).get("id")==[source]
                and hashes("source_csv_sha256","engine_receipt_sha256","engine_metadata_sha256"))
    if kind=="ONS":
        return (r.get("direct_source_checked") is True and r.get("source_series_id")==source
                and r.get("id")==x["engine_series_id"] and r.get("currency")==c
                and type(r.get("period_shift_months")) is int and r["period_shift_months"]==shift
                and hashes("source_json_sha256","direct_json_sha256"))
    return (r.get("source_series_id")==source and r.get("source")=="https://www.rba.gov.au/statistics/tables/csv/a1-data.csv"
            and r.get("source_unit")==unit and r.get("source_frequency")=="W"
            and r.get("decimal_resolution")=="1" and hashes("source_csv_sha256"))
CAD_VECTOR = {"CAD_RATES_2016_2026_2Y":"v39051","CAD_RATES_2016_2026_10Y":"v39055",
    "CAD_RATES_2016_2026_5Y":"v39053","CAD_RATES_2016_2026_Long":"v39056","CAD_RATES_2016_2026_RealLong":"v39057"}
def reviewed_source(c,x,y):
    if not source_backed(y) or x.get("frequency")!="daily":return False
    r=y.get("staging_update_receipt") or {}
    if c=="CAD":
        return x.get("source_series_id")==CAD_VECTOR.get(x.get("engine_series_id")) and r.get("status")=="DIRECT_APPEND_TESTED" and r.get("different")==0 and r.get("source_unit")=="Percent"
    return True
def source_backed(row):
    r=row.get('staging_update_receipt') or {}
    return r.get('status') in PASS and any(re.fullmatch(r'[a-f0-9]{64}',str(v)) for k,v in r.items() if k.startswith('source') and k.endswith('sha256'))
def strict_tail(x,y):
    n=len(x['dates'])
    return (len(y['dates'])>n and y['dates'][:n]==x['dates'] and
            y['values'][:n]==x['values'] and meta(x)==meta(y) and
            len(y['dates'])==len(y['values']) and
            all(a<b for a,b in zip(y['dates'],y['dates'][1:])) and
            all(type(v) in (float,int) and math.isfinite(v) for v in y['values']) and
            y['last_date']==y['dates'][-1] and y['last_value']==y['values'][-1])
def reviewed_rate_update(raw,a,b,out,c,i,linked,regs):
    x,y=a['macro'][c][i],b['macro'][c][i]
    pin=REVIEWED_SHARED_RATES.get((c,x.get('engine_series_id'),x['label']))
    ident=(c,x.get('engine_series_id'),x['label'])
    fred=reviewed_standalone_fred(c,x,y)
    publisher=reviewed_publisher(c,x,y)
    direct=reviewed_direct_family(c,x,y)
    if ident in DIRECT_FAMILY:
        if not direct:return None
        pin=DIRECT_FAMILY[ident][3]
    if ident in REVIEWED_PUBLISHER_CONTRACTS:
        if not publisher:return None
        pin=REVIEWED_PUBLISHER_CONTRACTS[ident][3]
    if not (fred or publisher or direct or reviewed_source(c,x,y)) or not strict_tail(x,y):return None
    if ident in REVIEWED_STANDALONE_FRED and not fred:return None
    if ident in REVIEWED_STANDALONE_RATES or fred or ((publisher or direct) and pin is None):
        if (c,i) in linked:return None
        def duplicated(obj):
            if isinstance(obj,dict):
                if obj.get('engine_series_id')==ident[1] and 'dates' in obj:return True
                if x.get('source_series_id') and obj.get('source_series_id')==x['source_series_id'] and 'dates' in obj:return True
                return any(duplicated(v) for v in obj.values())
            if isinstance(obj,list):return any(duplicated(v) for v in obj)
            return False
        if any(duplicated(v) for k,v in a.items() if k!='macro'):return None
        staged=copy.deepcopy(out);staged['macro'][c][i]=copy.deepcopy(y)
        return staged if links(raw,staged)==linked else None
    if not pin or (c,i) not in linked:return None
    refs=[r for r in regs if r['c']==c and r['label']==x['label'] and same(x,r['macro_identity'])]
    if len(refs)!=1 or (refs[0]['section'],refs[0]['k'])!=pin:return None
    sec,k=pin
    before,after=a[sec][c][k],b[sec][c][k]
    if not strict_tail(before,after):return None
    # The full set of shared views must still agree. Commit both or neither.
    staged=copy.deepcopy(out)
    staged['macro'][c][i]=copy.deepcopy(y)
    staged[sec][c][k]=copy.deepcopy(after)
    try:
        if links(raw,staged)!=linked:return None
    except (ValueError,TypeError,KeyError):return None
    return staged
def merge(current,incoming,receipt,expected_current,expected_incoming):
    need(sha(current)==expected_current and sha(incoming)==expected_incoming,'artifact digest mismatch')
    need(receipt.get('candidate_sha256')==expected_incoming and receipt.get('publication') is False and receipt.get('shared_registry_passed')==46,'assembly receipt mismatch')
    from validation.visual28_cot_v1 import strip_archive,apply as apply_cot
    from validation.visual28_asx_pricing_v1 import strip_history,apply as apply_asx
    def frontend(raw):return strip_history(strip_archive(PAT.sub(b'',raw)))
    need(frontend(current)==frontend(incoming),'frontend differs outside reviewed data archives')
    a,b=read(current),read(incoming);need(set(a)==set(b) and set(a['macro'])==set(b['macro']),'inventory identity')
    need(sum(map(len,a['macro'].values()))==sum(map(len,b['macro'].values()))==1240,'series count')
    need(count(b)==receipt.get('observations_after'),'assembly count mismatch')
    la,lb=links(current,a),links(incoming,b);need(la==lb,'dependency registry differs')
    out=copy.deepcopy(a); rows=[]; regs=json.loads(REG.search(current).group(1))
    from validation.visual28_ecfin_batch_v1 import SPECS as ECFIN_SPECS, promote as promote_ecfin
    from validation.visual28_fred_residual_us_v1 import SPECS as FRED_US_SPECS, promote as promote_fred_us
    fred_us_indices={s[0] for s in FRED_US_SPECS}
    from validation.visual28_fred_us_revisions_v1 import SPECS as FRED_REV_SPECS, promote as promote_fred_rev
    from validation.visual28_bis_vintage_v1 import SPECS as BIS_SPECS, promote as promote_bis
    from validation.visual28_fred_precision_v1 import SPECS as PRECISION_SPECS, promote as promote_precision
    from validation.visual28_boe_surveys_v1 import CCS as BOE_CCS, DMP as BOE_DMP, promote as promote_boe
    from validation.visual28_ons_residual_v1 import SPECS as ONS_RESIDUAL_SPECS, promote as promote_ons_residual
    from validation.visual28_boj_reviewed_v1 import SPECS as BOJ_SPECS, promote as promote_boj
    from validation.visual28_rba_residual_v1 import SPECS as RBA_RESIDUAL_SPECS, promote as promote_rba_residual
    from validation.visual28_survey_exact_v1 import SPECS as SURVEY_EXACT_SPECS, promote as promote_survey_exact
    from validation.visual28_survey_nine_v1 import SPECS as SURVEY_NINE_SPECS, promote as promote_survey_nine
    from validation.visual28_abs_exact_residual_v1 import SPECS as ABS_EXACT_RESIDUAL_SPECS, promote as promote_abs_exact_residual
    from validation.visual28_abs_vintage_residual_v1 import SPECS as ABS_VINTAGE_RESIDUAL_SPECS, promote as promote_abs_vintage_residual
    from validation.visual28_fso_residual_v1 import SPECS as FSO_RESIDUAL_SPECS, promote as promote_fso_residual
    from validation.visual28_cad_cpi_archive_v1 import SPECS as CAD_CPI_TIES_SPECS, promote as promote_cad_cpi_ties
    from validation.visual28_eurostat_full_revision_v1 import SPECS as EURO_FULL_SPECS, promote as promote_euro_full
    from validation.visual28_daily_yields_residual_v1 import SPECS as DAILY_YIELD_SPECS, promote as promote_daily_yields
    from validation.visual28_boe_credit_residual_v1 import SPECS as BOE_CREDIT_SPECS, promote as promote_boe_credit
    from validation.visual28_rba_abs_revisions_v1 import SPECS as RBA_ABS_REV_SPECS, promote as promote_rba_abs_rev
    from validation.visual28_ecb_mortgage_residual_v1 import promote as promote_ecb_mortgage
    from validation.visual28_ecb_curve_residual_v1 import promote as promote_ecb_curve
    from validation.visual28_ecb_all_ratings_residual_v1 import promote as promote_ecb_all_ratings
    from validation.visual28_bls_employment_residual_v1 import promote as promote_bls_employment
    from validation.visual28_eurostat_core_residual_v1 import SPECS as EURO_CORE_SPECS, promote as promote_euro_core
    from validation.visual28_boc_boj_exact_residual_v1 import SPECS as BOC_BOJ_SPECS, promote as promote_boc_boj
    from validation.visual28_jgb_direct_residual_v1 import SPECS as JGB_SPECS, promote as promote_jgb
    from validation.visual28_japan_customs_residual_v1 import SPECS as CUSTOMS_SPECS, promote as promote_customs
    from validation.visual28_esri_growth_reviewed_v1 import SPECS as ESRI_GROWTH_SPECS, promote as promote_esri_growth
    from validation.visual28_japan_bop_residual_v1 import SPECS as BOP_SPECS, promote as promote_bop
    from validation.visual28_esri_levels_reviewed_v1 import SPECS as ESRI_LEVELS_SPECS, promote as promote_esri_levels
    from validation.visual28_rba_productivity_reviewed_v1 import SPECS as RBA_PRODUCTIVITY_SPECS, promote as promote_rba_productivity
    from validation.visual28_nyfed_sce_residual_v1 import SPECS as NYFED_SCE_SPECS, promote as promote_nyfed_sce
    from validation.visual28_ecb_financial_reviewed_v1 import SPECS as ECB_FINANCIAL_SPECS, promote as promote_ecb_financial
    from validation.visual28_boj_linked_credit_reviewed_v1 import SPECS as BOJ_LINKED_CREDIT_SPECS, promote as promote_boj_linked_credit
    from validation.visual28_jp_activity_housing_reviewed_v1 import SPECS as JP_ACTIVITY_HOUSING_SPECS, promote as promote_jp_activity_housing
    from validation.visual28_boe_savanta_residual_v1 import SPECS as SAVANTA_SPECS, promote as promote_savanta
    from validation.visual28_statcan_housing_labour_residual_v1 import SPECS as STATCAN_HL_SPECS, promote as promote_statcan_hl
    from validation.visual28_cad_permit_values_v1 import SPECS as CAD_PERMIT_SPECS, promote as promote_cad_permits
    from validation.visual28_jp_cpi_components_v1 import SPECS as JP_CPI_COMPONENT_SPECS, promote as promote_jp_cpi
    from validation.visual28_jp_machinery_orders_v1 import SPECS as JP_MACHINERY_SPECS, promote as promote_jp_machinery
    from validation.visual28_jp_esri_cycle_v1 import SPECS as JP_ESRI_CYCLE_SPECS, promote as promote_jp_esri_cycle
    from validation.visual28_cad_boc_residual_v1 import SPECS as CAD_BOC_RESIDUAL_SPECS, promote as promote_cad_boc_residual
    from validation.visual28_uk_boe_money_v1 import SPECS as UK_BOE_MONEY_SPECS, promote as promote_uk_boe_money
    from validation.visual28_uk_paye_v1 import SPECS as UK_PAYE_SPECS, promote as promote_uk_paye
    from validation.visual28_jp_financial_final_v1 import SPECS as JP_FINANCIAL_FINAL_SPECS, promote as promote_jp_financial_final
    from validation.visual28_boj_linked_m3_reviewed_v1 import SPECS as BOJ_LINKED_M3_SPECS, promote as promote_boj_linked_m3
    from validation.visual28_jp_reserve_housing_v1 import SPECS as JP_RESERVE_HOUSING_SPECS, promote as promote_jp_reserve_housing
    from validation.visual28_ca_labour_final_v1 import SPECS as CA_LABOUR_FINAL_SPECS, promote as promote_ca_labour_final
    from validation.visual28_uk_credit_final_v1 import SPECS as UK_CREDIT_FINAL_SPECS, promote as promote_uk_credit_final
    from validation.visual28_jp_tankan_forecast_v1 import SPECS as JP_TANKAN_FORECAST_SPECS, promote as promote_jp_tankan_forecast
    from validation.visual28_uk_nominal_yields_v1 import SPECS as UK_NOMINAL_YIELDS_SPECS, promote as promote_uk_nominal_yields
    from validation.visual28_uk_construction_final_v1 import SPECS as UK_CONSTRUCTION_FINAL_SPECS, promote as promote_uk_construction_final
    from validation.visual28_swiss_kof_seco_residual_v1 import SPECS as SWISS_SPECS, promote as promote_swiss
    from validation.visual28_abs_monthly_cpi_v1 import SPECS as ABS_MONTHLY_CPI_SPECS, promote as promote_abs_monthly_cpi
    from validation.visual28_abs_spending_reviewed_v1 import SPECS as ABS_SPENDING_SPECS, promote as promote_abs_spending
    from validation.visual28_seco_consumer_v1 import SPECS as SECO_CONSUMER_SPECS, promote as promote_seco_consumer
    from validation.visual28_ecb_housing_credit_standards_v1 import SPECS as ECB_HOUSING_STANDARDS_SPECS, promote as promote_ecb_housing_standards
    from validation.visual28_ecb_enterprise_demand_v1 import SPECS as ECB_ENTERPRISE_DEMAND_SPECS, promote as promote_ecb_enterprise_demand
    from validation.visual28_ecb_linked_m3_bls_v1 import SPECS as ECB_LINKED_M3_BLS_SPECS, promote as promote_ecb_linked_m3_bls
    from validation.visual28_uk_prices_residual_v1 import SPECS as UK_PRICE_SPECS, promote as promote_uk_prices
    from validation.visual28_ecb_credit_stocks_v1 import SPECS as ECB_CREDIT_STOCKS_SPECS, promote as promote_ecb_credit_stocks
    from validation.visual28_eurostat_ea21_context_v1 import SPECS as EA21_CONTEXT_SPECS, promote as promote_ea21_context
    from validation.visual28_snb_expectations_v1 import SPECS as SNB_EXPECTATIONS_SPECS, promote as promote_snb_expectations
    from validation.visual28_kof_expectations_review_v1 import SPECS as KOF_EXPECTATIONS_SPECS, promote as promote_kof_expectations
    from validation.visual28_au_cli_reviewed_v1 import promote as promote_au_cli
    from validation.visual28_ecb_final_reviewed_v1 import promote as promote_ecb_final
    independent_vintages={('NZD',46),('NZD',47),('NZD',48)}|{('CHF',4),('CHF',26),('NZD',0),('JPY',30),('USD',51),('USD',52)}|{('USD',s['i']) for s in FRED_REV_SPECS}|{(s['c'],s['i']) for s in BIS_SPECS}|{(s['c'],s['i']) for s in PRECISION_SPECS}|{('GBP',s['i']) for s in BOE_CCS+BOE_DMP+ONS_RESIDUAL_SPECS}|{('JPY',s['i']) for s in BOJ_SPECS}|{('AUD',s['i']) for s in RBA_RESIDUAL_SPECS}|{(s['c'],s['i']) for s in SURVEY_EXACT_SPECS}|{(s['c'],s['i']) for s in SURVEY_NINE_SPECS}|{('AUD',s['i']) for s in ABS_EXACT_RESIDUAL_SPECS+ABS_VINTAGE_RESIDUAL_SPECS}|{('CHF',i) for i in FSO_RESIDUAL_SPECS}|{('CAD',i) for i in CAD_CPI_TIES_SPECS}|{('EUR',i) for i in EURO_FULL_SPECS}|{(s['c'],s['i']) for s in DAILY_YIELD_SPECS}|{('GBP',s['i']) for s in BOE_CREDIT_SPECS}|{('AUD',s['i']) for s in RBA_ABS_REV_SPECS}|{('EUR',33),('EUR',17),('EUR',18),('EUR',19),('EUR',20),('USD',15),('USD',17)}|{('EUR',i) for i in EURO_CORE_SPECS}|{(s['c'],s['i']) for s in BOC_BOJ_SPECS}|{('JPY',s['i']) for s in JGB_SPECS}|{('JPY',s['i']) for s in CUSTOMS_SPECS}|{('JPY',s['i']) for s in ESRI_GROWTH_SPECS}|{('JPY',s['i']) for s in BOP_SPECS}|{('JPY',s['i']) for s in ESRI_LEVELS_SPECS}|{('AUD',s['i']) for s in RBA_PRODUCTIVITY_SPECS}|{('USD',s['i']) for s in NYFED_SCE_SPECS}|{('EUR',s['i']) for s in ECB_FINANCIAL_SPECS}|{('JPY',s['i']) for s in BOJ_LINKED_CREDIT_SPECS}|{('JPY',s['i']) for s in JP_ACTIVITY_HOUSING_SPECS}|{('GBP',s['i']) for s in SAVANTA_SPECS}|{('CAD',s['i']) for s in STATCAN_HL_SPECS}|{('CAD',s['i']) for s in CAD_PERMIT_SPECS}|{('JPY',i) for i in JP_CPI_COMPONENT_SPECS}|{('JPY',i) for i in JP_MACHINERY_SPECS}|{('JPY',i) for i in JP_ESRI_CYCLE_SPECS}|{('CAD',i) for i in CAD_BOC_RESIDUAL_SPECS}|{('GBP',i) for i in UK_BOE_MONEY_SPECS}|{('GBP',i) for i in UK_PAYE_SPECS}|{('JPY',i) for i in JP_FINANCIAL_FINAL_SPECS}|{('JPY',s['i']) for s in BOJ_LINKED_M3_SPECS}|{('JPY',i) for i in JP_RESERVE_HOUSING_SPECS}|{('CAD',i) for i in CA_LABOUR_FINAL_SPECS}|{('GBP',i) for i in UK_CREDIT_FINAL_SPECS}|{('GBP',i) for i in UK_CONSTRUCTION_FINAL_SPECS}|{('JPY',i) for i in JP_TANKAN_FORECAST_SPECS}|{('GBP',i) for i in UK_NOMINAL_YIELDS_SPECS}|{('CHF',s[0]) for s in SWISS_SPECS}|{('AUD',s[0]) for s in ABS_MONTHLY_CPI_SPECS}|{('AUD',s['i']) for s in ABS_SPENDING_SPECS}|{('CHF',s['i']) for s in SECO_CONSUMER_SPECS}|{('EUR',s['i']) for s in ECB_HOUSING_STANDARDS_SPECS}|{('EUR',s['i']) for s in ECB_ENTERPRISE_DEMAND_SPECS}|{('EUR',s['i']) for s in ECB_LINKED_M3_BLS_SPECS}|{('GBP',i) for i in UK_PRICE_SPECS}|{('EUR',s['i']) for s in ECB_CREDIT_STOCKS_SPECS}|{('EUR',s['i']) for s in EA21_CONTEXT_SPECS}|{('CHF',s['i']) for s in SNB_EXPECTATIONS_SPECS}|{('CHF',s['i']) for s in KOF_EXPECTATIONS_SPECS}|{('AUD',23),('AUD',121),('NZD',2),('NZD',33),('NZD',34),('GBP',30),('GBP',31),('EUR',7),('EUR',10),('EUR',31),('JPY',4),('CAD',50)}
    # Only explicitly reviewed linked rate series may change atomically.
    for c,series in a['macro'].items():
        need(len(series)==len(b['macro'][c]),'country inventory')
        for i,x in enumerate(series):
            y=b['macro'][c][i]; rowcheck(x); rowcheck(y)
            if x==y: continue
            if c=='EUR' and i in ECFIN_SPECS:continue  # independent reviewed source owns this cohort
            if c=='USD' and i in fred_us_indices:continue  # independently verified FRED cohort
            if (c,i) in independent_vintages:continue  # separately reviewed official vintage
            # A migrated Eurostat row is handled only by the current-edition
            # gate below; never allow the old immutable seed to replace it.
            if c=='EUR' and (x.get('staging_update_receipt') or {}).get('status')=='EUROSTAT_REVIEWED_CURRENT_VINTAGE':continue
            n=len(x['dates']); m=len(y['dates']); state='PRESERVED'; why=''; added=0
            if meta(x)!=meta(y): why='METADATA_CHANGED'
            elif m<n: why='SHORTER_HISTORY'
            elif y['dates'][:n]!=x['dates']: why='PERIODS_CHANGED'
            elif y['values'][:n]!=x['values']:
                from validation.visual28_abs_reviewed_production_v1 import promote
                reviewed=promote(c,i,x,y,receipt,la)
                if reviewed is None:why='HISTORICAL_REVISION'
                else:
                    out['macro'][c][i]=reviewed;added=m-n;state='APPENDED';why='REVIEWED_ABS_VINTAGE'
            elif m==n: why='NO_NEW_PERIOD'
            elif (c,i) in la or x.get('context_only') is not True:
                staged=reviewed_rate_update(current,a,b,out,c,i,la,regs)
                if staged is None: why='DEPENDENCY_REVIEW_REQUIRED'
                else:
                    out=staged;added=m-n;state='APPENDED';why='REVIEWED_ATOMIC_RATE'
            else:
                r=y.get('staging_update_receipt') or {}
                valid=r.get('status') in PASS and any(re.fullmatch(r'[a-f0-9]{64}',str(v)) for k,v in r.items() if k.startswith('source') and k.endswith('sha256'))
                if not valid: why='SOURCE_RECEIPT_REQUIRED'
                else:
                    out['macro'][c][i]=copy.deepcopy(y); added=m-n; state='APPENDED'
            rows.append({'currency':c,'site_index':i,'label':x['label'],'state':state,'reason':why,'added':added})
    from validation.visual28_eurostat_reviewed_production_v1 import promote as promote_eurostat
    euro_rows,euro_report=promote_eurostat(out,a,receipt,la)
    from validation.visual28_statsnz_cpi_v1 import promote as promote_nz_cpi
    nz_rows,nz_report=promote_nz_cpi(out,a,receipt,la)
    from validation.visual28_statsnz_retail_v1 import promote as promote_nz_retail
    retail_rows,retail_report=promote_nz_retail(out,a,receipt,la)
    from validation.visual28_statsnz_large_v1 import promote as promote_nz_large
    large_rows,large_report=promote_nz_large(out,a,receipt,la)
    from validation.visual28_rbnz_batch_v1 import promote as promote_rbnz
    rbnz_rows,rbnz_report=promote_rbnz(out,a,receipt,la,regs)
    from validation.visual28_statsnz_lci_v1 import promote as promote_lci
    lci_rows,lci_report=promote_lci(out,a,receipt,la)
    ecfin_rows,ecfin_report=promote_ecfin(out,a,receipt,la)
    fred_us_rows,fred_us_report=promote_fred_us(out,a,receipt,la,regs)
    fred_rev_rows,fred_rev_report=promote_fred_rev(out,a,receipt,la)
    bis_rows,bis_report=promote_bis(out,a,receipt,la)
    precision_rows,precision_report=promote_precision(out,a,receipt,la)
    boe_rows,boe_report=promote_boe(out,a,receipt,la)
    ons_residual_rows,ons_residual_report=promote_ons_residual(out,a,receipt,la)
    boj_rows,boj_report=promote_boj(out,a,receipt,la)
    rba_residual_rows,rba_residual_report=promote_rba_residual(out,a,receipt,la)
    survey_exact_rows,survey_exact_report=promote_survey_exact(out,a,receipt,la)
    survey_nine_rows,survey_nine_report=promote_survey_nine(out,a,receipt,la)
    abs_exact_residual_rows,abs_exact_residual_report=promote_abs_exact_residual(out,a,receipt,la)
    abs_vintage_residual_rows,abs_vintage_residual_report=promote_abs_vintage_residual(out,a,receipt,la)
    fso_residual_rows,fso_residual_report=promote_fso_residual(out,a,receipt,la)
    cad_cpi_ties_rows,cad_cpi_ties_report=promote_cad_cpi_ties(out,a,receipt,la)
    euro_full_rows,euro_full_report=promote_euro_full(out,a,receipt,la)
    daily_yield_rows,daily_yield_report=promote_daily_yields(out,a,receipt,la,regs)
    boe_credit_rows,boe_credit_report=promote_boe_credit(out,a,receipt,la)
    rba_abs_rev_rows,rba_abs_rev_report=promote_rba_abs_rev(out,a,receipt,la)
    ecb_mortgage_rows,ecb_mortgage_report=promote_ecb_mortgage(out,a,receipt,la)
    ecb_curve_rows,ecb_curve_report=promote_ecb_curve(out,a,receipt,la,regs)
    ecb_all_ratings_rows,ecb_all_ratings_report=promote_ecb_all_ratings(out,a,receipt,la,regs)
    bls_employment_rows,bls_employment_report=promote_bls_employment(out,a,receipt,la)
    euro_core_rows,euro_core_report=promote_euro_core(out,a,receipt,la)
    boc_boj_rows,boc_boj_report=promote_boc_boj(out,a,receipt,la,regs)
    jgb_rows,jgb_report=promote_jgb(out,a,receipt,la,regs)
    customs_rows,customs_report=promote_customs(out,a,receipt,la)
    esri_growth_rows,esri_growth_report=promote_esri_growth(out,a,receipt,la)
    bop_rows,bop_report=promote_bop(out,a,receipt,la)
    esri_levels_rows,esri_levels_report=promote_esri_levels(out,a,receipt,la)
    rba_productivity_rows,rba_productivity_report=promote_rba_productivity(out,a,receipt,la)
    nyfed_sce_rows,nyfed_sce_report=promote_nyfed_sce(out,a,receipt,la)
    from validation.visual28_jil_ratio_v1 import promote as promote_jil_ratio
    jil_ratio_rows,jil_ratio_report=promote_jil_ratio(out,a,receipt.get("jil_ratio_v1",{}),la)
    from validation.visual28_snb_jobs_v1 import promote as promote_snb_jobs
    snb_jobs_rows,snb_jobs_report=promote_snb_jobs(out,a,receipt,la)
    from validation.visual28_seco_nsa_v1 import promote as promote_seco_nsa
    seco_nsa_rows,seco_nsa_report=promote_seco_nsa(out,a,receipt,la)
    from validation.visual28_statsnz_gdp_v1 import promote as promote_statsnz_gdp
    statsnz_gdp_rows,statsnz_gdp_report=promote_statsnz_gdp(out,a,receipt,la)
    ecb_financial_rows,ecb_financial_report=promote_ecb_financial(out,a,receipt,la)
    boj_linked_credit_rows,boj_linked_credit_report=promote_boj_linked_credit(out,a,receipt,la,regs)
    jp_activity_housing_rows,jp_activity_housing_report=promote_jp_activity_housing(out,a,receipt,la)
    savanta_rows,savanta_report=promote_savanta(out,a,receipt,la)
    statcan_hl_rows,statcan_hl_report=promote_statcan_hl(out,a,receipt,la)
    cad_permit_rows,cad_permit_report=promote_cad_permits(out,a,receipt,la)
    jp_cpi_rows,jp_cpi_report=promote_jp_cpi(out,a,receipt,la)
    jp_machinery_rows,jp_machinery_report=promote_jp_machinery(out,a,receipt,la)
    jp_esri_cycle_rows,jp_esri_cycle_report=promote_jp_esri_cycle(out,a,receipt,la)
    cad_boc_residual_rows,cad_boc_residual_report=promote_cad_boc_residual(out,a,receipt,la)
    uk_boe_money_rows,uk_boe_money_report=promote_uk_boe_money(out,a,receipt,la)
    uk_paye_rows,uk_paye_report=promote_uk_paye(out,a,receipt,la)
    jp_financial_final_rows,jp_financial_final_report=promote_jp_financial_final(out,a,receipt,la)
    boj_linked_m3_rows,boj_linked_m3_report=promote_boj_linked_m3(out,a,receipt,la,regs)
    jp_reserve_housing_rows,jp_reserve_housing_report=promote_jp_reserve_housing(out,a,receipt,la,regs)
    ca_labour_final_rows,ca_labour_final_report=promote_ca_labour_final(out,a,receipt,la)
    uk_credit_final_rows,uk_credit_final_report=promote_uk_credit_final(out,a,receipt,la,regs)
    uk_construction_final_rows,uk_construction_final_report=promote_uk_construction_final(out,a,receipt,la)
    jp_tankan_forecast_rows,jp_tankan_forecast_report=promote_jp_tankan_forecast(out,a,receipt,la)
    uk_nominal_yields_rows,uk_nominal_yields_report=promote_uk_nominal_yields(out,a,receipt,la,regs)
    swiss_rows,swiss_report=promote_swiss(out,a,receipt,la)
    abs_monthly_cpi_rows,abs_monthly_cpi_report=promote_abs_monthly_cpi(out,a,receipt,la)
    abs_spending_rows,abs_spending_report=promote_abs_spending(out,a,receipt,la)
    seco_consumer_rows,seco_consumer_report=promote_seco_consumer(out,a,receipt,la)
    ecb_housing_standards_rows,ecb_housing_standards_report=promote_ecb_housing_standards(out,a,receipt,la)
    ecb_enterprise_demand_rows,ecb_enterprise_demand_report=promote_ecb_enterprise_demand(out,a,receipt,la)
    ecb_linked_m3_bls_rows,ecb_linked_m3_bls_report=promote_ecb_linked_m3_bls(out,a,receipt,la,regs)
    uk_price_rows,uk_price_report=promote_uk_prices(out,a,receipt,la)
    ecb_credit_stocks_rows,ecb_credit_stocks_report=promote_ecb_credit_stocks(out,a,receipt,la,regs)
    ea21_context_rows,ea21_context_report=promote_ea21_context(out,a,receipt,la)
    snb_expectations_rows,snb_expectations_report=promote_snb_expectations(out,a,receipt,la)
    kof_expectations_rows,kof_expectations_report=promote_kof_expectations(out,a,receipt,la)
    au_cli_rows,au_cli_report=promote_au_cli(out,a,receipt,la)
    ecb_final_rows,ecb_final_report=promote_ecb_final(out,a,receipt,la)
    from validation.visual28_ecb_volume_archive_v1 import promote as promote_ecb_volume_archive
    from validation.visual28_swiss_jobs_sdmx_v1 import promote as promote_swiss_jobs_sdmx
    from validation.visual28_bnz_pmi_rolling_v1 import promote as promote_bnz_pmi_rolling
    from validation.visual28_nab_rolling_v1 import promote as promote_nab_rolling
    from validation.visual28_anz_rolling_v1 import promote as promote_anz_rolling
    from validation.visual28_bnz_rolling_v1 import promote as promote_bnz_rolling
    ecb_volume_archive_rows,ecb_volume_archive_report=promote_ecb_volume_archive(out,a,receipt.get('ecb_volume_archive_v1',{}),la)
    swiss_jobs_sdmx_rows,swiss_jobs_sdmx_report=promote_swiss_jobs_sdmx(out,a,receipt.get('swiss_jobs_sdmx_v1',{}),la)
    bnz_pmi_rolling_rows,bnz_pmi_rolling_report=promote_bnz_pmi_rolling(out,a,receipt.get('bnz_pmi_rolling_v1',{}),la)
    nab_rolling_rows,nab_rolling_report=promote_nab_rolling(out,a,receipt.get('nab_rolling_v1',{}),la)
    anz_rolling_rows,anz_rolling_report=promote_anz_rolling(out,a,receipt.get('anz_rolling_v1',{}),la)
    bnz_rolling_rows,bnz_rolling_report=promote_bnz_rolling(out,a,receipt.get('bnz_rolling_v1',{}),la)
    from validation.visual28_chf_seco_construction_v1 import promote as promote_chf_construction
    chf_construction_rows,chf_construction_report=promote_chf_construction(out,a,receipt,la)
    from validation.visual28_chf_impi_v1 import promote as promote_chf_impi
    chf_impi_rows,chf_impi_report=promote_chf_impi(out,a,receipt,la)
    euro_rows=chf_impi_rows+chf_construction_rows+ecb_volume_archive_rows+swiss_jobs_sdmx_rows+bnz_pmi_rolling_rows+nab_rolling_rows+anz_rolling_rows+bnz_rolling_rows+euro_rows+nz_rows+retail_rows+large_rows+rbnz_rows+lci_rows+ecfin_rows+fred_us_rows+fred_rev_rows+bis_rows+precision_rows+boe_rows+ons_residual_rows+boj_rows+rba_residual_rows+survey_exact_rows+survey_nine_rows+abs_exact_residual_rows+abs_vintage_residual_rows+fso_residual_rows+cad_cpi_ties_rows+euro_full_rows+daily_yield_rows+boe_credit_rows+rba_abs_rev_rows+ecb_mortgage_rows+ecb_curve_rows+ecb_all_ratings_rows+bls_employment_rows+euro_core_rows+boc_boj_rows+jgb_rows+customs_rows+esri_growth_rows+bop_rows+esri_levels_rows+rba_productivity_rows+nyfed_sce_rows+jil_ratio_rows+snb_jobs_rows+seco_nsa_rows+statsnz_gdp_rows+ecb_financial_rows+boj_linked_credit_rows+jp_activity_housing_rows+savanta_rows+statcan_hl_rows+cad_permit_rows+jp_cpi_rows+jp_machinery_rows+jp_esri_cycle_rows+cad_boc_residual_rows+uk_boe_money_rows+uk_paye_rows+jp_financial_final_rows+boj_linked_m3_rows+jp_reserve_housing_rows+ca_labour_final_rows+uk_credit_final_rows+uk_construction_final_rows+jp_tankan_forecast_rows+uk_nominal_yields_rows+swiss_rows+abs_monthly_cpi_rows+abs_spending_rows+seco_consumer_rows+ecb_housing_standards_rows+ecb_enterprise_demand_rows+ecb_linked_m3_bls_rows+uk_price_rows+ecb_credit_stocks_rows+ea21_context_rows+snb_expectations_rows+kof_expectations_rows+au_cli_rows+ecb_final_rows
    changed={(r['currency'],r['site_index']) for r in euro_rows}
    rows=[r for r in rows if (r['currency'],r['site_index']) not in changed]+euro_rows
    added=sum(r['added'] for r in rows);need(count(out)==count(a)+added,'observation conservation')
    need(links(current,out)==la,'shared registry after merge')
    # The independent FX receipt contains the exact downloaded ECB CSV.
    # Replay against the authenticated current checkpoint, not the fixed seed.
    from validation.visual28_ecb_fx_v1 import apply_receipt
    fx_report=apply_receipt(out,receipt.get('fx_fixings_v1'))
    from validation.visual28_dxy_v1 import apply as apply_dxy
    dxy_report=apply_dxy(out,receipt.get('dxy_fixings_v1'))
    from validation.visual28_cross_v1 import apply as apply_cross
    cross_report=apply_cross(out,receipt.get('cross_fixings_v1'))
    from validation.visual28_policy_decisions_v1 import apply as apply_policy
    policy_report=apply_policy(out,receipt.get('policy_decisions_v1'))
    from validation.visual28_fx_credit_review_v1 import apply as apply_fx_credit
    fx_credit_report=apply_fx_credit(out,receipt.get('fx_credit_review_v1'))
    if added or ecb_volume_archive_rows or swiss_jobs_sdmx_rows or bnz_pmi_rolling_rows or nab_rolling_rows or anz_rolling_rows or bnz_rolling_rows or jil_ratio_rows or snb_jobs_rows or precision_rows or jp_tankan_forecast_rows or uk_nominal_yields_rows or uk_credit_final_rows or uk_construction_final_rows or uk_price_rows or ecb_credit_stocks_rows or ea21_context_rows or ecb_enterprise_demand_rows or abs_spending_rows or savanta_rows or statcan_hl_rows or cad_permit_rows or jp_esri_cycle_rows or uk_boe_money_rows or jp_financial_final_rows or boj_linked_m3_rows or jp_activity_housing_rows or ecb_financial_rows or boj_linked_credit_rows or rba_productivity_rows or esri_levels_rows or esri_growth_rows or euro_core_rows or rba_abs_rev_rows or euro_full_rows or ecfin_rows or fred_rev_rows or bis_rows or boj_rows or fx_report['added'] or dxy_report['added'] or cross_report['added'] or cross_report.get('revised',0) or policy_report['added'] or fx_credit_report['changed']:
        m=PAT.search(current); payload=json.dumps(out,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').encode()
        result=current[:m.start(1)]+payload+current[m.end(1):]
        need(PAT.sub(b'',result)==PAT.sub(b'',current) and read(result)==out,'roundtrip')
    else: result=current
    result,cot_report=apply_cot(result,receipt.get('cot_fixings_v1'))
    result,asx_report=apply_asx(result,receipt.get('asx_pricing_v1'))
    out=read(result)
    need(frontend(result)==frontend(current),'frontend changed outside data')
    need(count(out)==count(a)+added and links(result,out)==la,'post-COT continuity')
    return result,{'status':'UNPUBLISHED_CONTINUITY_CANDIDATE','publication':False,'current_sha256':expected_current,'incoming_sha256':expected_incoming,'candidate_sha256':sha(result),'observations_before':count(a),'observations_after':count(out),'added':added,'fx_fixings':fx_report,'dxy_fixings':dxy_report,'cross_fixings':cross_report,**({'policy_decisions':policy_report} if 'policy_decisions_v1' in receipt else {}),**({'fx_credit_review':fx_credit_report} if 'fx_credit_review_v1' in receipt else {}),**({'chf_seco_construction':chf_construction_report} if 'chf_seco_construction_v1' in receipt else {}),**({'chf_impi':chf_impi_report} if 'chf_impi_v1' in receipt else {}),'eurostat_reviewed_vintage':euro_report,'statsnz_cpi':nz_report,'statsnz_retail':retail_report,'statsnz_large':large_report,'rbnz_batch':rbnz_report,'statsnz_lci':lci_report,'ecfin_batch':ecfin_report,'fred_residual_us':fred_us_report,'fred_us_revisions':fred_rev_report,'bis_vintage':bis_report,'fred_precision':precision_report,'boe_surveys':boe_report,'ons_residual':ons_residual_report,'boj_reviewed':boj_report,'rba_residual':rba_residual_report,'survey_exact':survey_exact_report,'survey_nine':survey_nine_report,'abs_exact_residual':abs_exact_residual_report,'abs_vintage_residual':abs_vintage_residual_report,'fso_residual':fso_residual_report,'cad_cpi_archive':cad_cpi_ties_report,'eurostat_full_revision':euro_full_report,'daily_yields_residual':daily_yield_report,'boe_credit_residual':boe_credit_report,'rba_abs_revisions':rba_abs_rev_report,'ecb_mortgage_residual':ecb_mortgage_report,'ecb_curve_residual':ecb_curve_report,'ecb_all_ratings_residual':ecb_all_ratings_report,'bls_employment_residual':bls_employment_report,'eurostat_core_residual':euro_core_report,'boc_boj_exact_residual':boc_boj_report,'jgb_direct_residual':jgb_report,'japan_customs_residual':customs_report,'esri_growth_reviewed':esri_growth_report,'japan_bop_residual':bop_report,'esri_levels_reviewed':esri_levels_report,'rba_productivity_reviewed':rba_productivity_report,'nyfed_sce_residual':nyfed_sce_report,'ecb_volume_archive':ecb_volume_archive_report,'swiss_jobs_sdmx':swiss_jobs_sdmx_report,'bnz_pmi_rolling':bnz_pmi_rolling_report,'nab_rolling':nab_rolling_report,'anz_rolling':anz_rolling_report,'bnz_rolling':bnz_rolling_report,'jil_ratio':jil_ratio_report,'snb_jobs':snb_jobs_report,'seco_nsa':seco_nsa_report,'statsnz_gdp':statsnz_gdp_report,'ecb_financial_reviewed':ecb_financial_report,'boj_linked_credit_reviewed':boj_linked_credit_report,'jp_activity_housing_reviewed':jp_activity_housing_report,'boe_savanta_residual':savanta_report,'statcan_housing_labour_residual':statcan_hl_report,'cad_permit_values':cad_permit_report,'jp_cpi_components':jp_cpi_report,'jp_machinery_orders':jp_machinery_report,'jp_esri_cycle':jp_esri_cycle_report,'cad_boc_residual':cad_boc_residual_report,'uk_boe_money':uk_boe_money_report,'uk_paye':uk_paye_report,'jp_financial_final':jp_financial_final_report,'boj_linked_m3':boj_linked_m3_report,'jp_reserve_housing':jp_reserve_housing_report,'ca_labour_final':ca_labour_final_report,'uk_credit_final':uk_credit_final_report,'uk_construction_final':uk_construction_final_report,'jp_tankan_forecast':jp_tankan_forecast_report,'uk_nominal_yields':uk_nominal_yields_report,'swiss_kof_seco_residual':swiss_report,'abs_monthly_cpi':abs_monthly_cpi_report,'abs_spending_reviewed':abs_spending_report,'seco_consumer':seco_consumer_report,'ecb_housing_standards':ecb_housing_standards_report,'ecb_enterprise_demand':ecb_enterprise_demand_report,'ecb_linked_m3_bls':ecb_linked_m3_bls_report,'uk_prices_residual':uk_price_report,'ecb_credit_stocks':ecb_credit_stocks_report,'ea21_context':ea21_context_report,'snb_expectations':snb_expectations_report,'kof_expectations':kof_expectations_report,'au_cli_reviewed':au_cli_report,'ecb_final_reviewed':ecb_final_report,'cot_fixings':cot_report,'asx_pricing':asx_report,'shared_registry_passed':46,'rows':rows,'nonmacro_changes_preserved':[k for k in a if k!='macro' and out[k]!=b[k]],'nonmacro_sections_changed':[k for k in a if k!='macro' and out[k]!=a[k]]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('current','incoming','receipt','output','report'): p.add_argument('--'+k,type=Path,required=True)
    for k in ('current-sha','incoming-sha'): p.add_argument('--'+k,required=True)
    a=p.parse_args();need(not a.output.exists() and not a.report.exists() and a.output.resolve()!=a.report.resolve(),'new distinct output paths required')
    need(not any((x/'.git').exists() for f in (a.output,a.report) for x in f.resolve().parents),'output outside Git worktree')
    candidate,report=merge(a.current.read_bytes(),a.incoming.read_bytes(),json.loads(a.receipt.read_text()),a.current_sha,a.incoming_sha)
    with a.output.open('xb') as f:f.write(candidate)
    with a.report.open('x') as f:json.dump(report,f,ensure_ascii=False,indent=2)
if __name__=='__main__':main()
