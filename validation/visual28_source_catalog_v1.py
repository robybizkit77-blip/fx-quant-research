"""Read-only source-family catalog of every canonical macro row.
Exact identifiers are candidates, not permission to append. No network calls.
"""
from collections import Counter,defaultdict
from urllib.parse import urlparse,parse_qs
import re
from validation.visual28_guarded_append_v1 import need

PASS={"CONTRACT_MATCH_NO_NEW_DATA","DIRECT_SOURCE_MATCH_NO_NEW_DATA","UNPUBLISHED_SHADOW"}
FAMILIES=[
 ("FRED",("fred.stlouisfed.org","alfred.stlouisfed.org")),
 ("ECB",("data-api.ecb.europa.eu","data.ecb.europa.eu","sdw.ecb.europa.eu","ecb.europa.eu")),
 ("EUROSTAT",("ec.europa.eu","eurostat.ec.europa.eu")),
 ("OECD",("sdmx.oecd.org","stats.oecd.org","oecd.org")),
 ("ONS",("ons.gov.uk","api.beta.ons.gov.uk")),
 ("BOE",("bankofengland.co.uk",)),
 ("BOJ",("boj.or.jp","stat-search.boj.or.jp")),
 ("E_STAT",("e-stat.go.jp",)),
 ("METI",("meti.go.jp",)),
 ("SNB",("snb.ch",)),
 ("FSO",("bfs.admin.ch","statistik.admin.ch")),
 ("SECO",("seco.admin.ch","swissdatas.ch")),
 ("STATCAN",("statcan.gc.ca",)),
 ("BOC",("bankofcanada.ca",)),
 ("ABS",("abs.gov.au",)),
 ("RBA",("rba.gov.au",)),
 ("RBNZ",("rbnz.govt.nz",)),
 ("STATS_NZ",("stats.govt.nz",)),
 ("BIS",("bis.org",)),
 ("IMF",("imf.org",)),
 ("US_BLS",("bls.gov",)),
 ("US_BEA",("bea.gov",)),
 ("US_CENSUS",("census.gov",)),
 ("US_TREASURY",("treasury.gov",)),
 ("US_FED",("federalreserve.gov",)),
 ("ENGINE_GITHUB",("github.com","raw.githubusercontent.com"))]
def host_family(url):
    if not isinstance(url,str) or not url.strip():return "NO_URL",None
    try:u=urlparse(url);host=(u.hostname or "").lower()
    except ValueError:return "INVALID_URL",None
    if u.scheme not in ("http","https") or not host or u.username or u.password:return "INVALID_URL",None
    for family,domains in FAMILIES:
        if any(host==d or host.endswith("."+d) for d in domains):return family,u
    return "OTHER",u

def exact_fred_id(row,u):
    if not u or u.hostname!="fred.stlouisfed.org" or u.scheme!="https":return None
    match=re.fullmatch(r"/(?:series|data)/([A-Z0-9_]+)(?:\.txt)?/?",u.path)
    if match and not u.query:return match[1]
    if u.path=="/graph/fredgraph.csv":
        q=parse_qs(u.query)
        if set(q)<= {"id","cosd","coed"} and len(q.get("id",[]))==1 and re.fullmatch(r"[A-Z0-9_]+",q["id"][0]):return q["id"][0]
    return None

def catalog(data,up,receipt):
    states={}
    for x in receipt["rows"]:
        key=(x["currency"],x["id"])
        need(key not in states,"duplicate base receipt")
        states[key]="APPEND_TESTED_THIS_RUN" if x["added"] else "BASE_CONTRACT_MATCH"
    for name in ("liquidity_batch","neer_batch","fred_us_batch","eurostat_ecb_batch","uk_family_batch","japan_batch","swiss_batch","aunz_batch"):
        for x in receipt.get(name,[]):
            if not x.get("id") or not x.get("currency"):continue
            key=(x["currency"],x["id"])
            need(key not in states,"duplicate family receipt")
            status=x.get("status")
            if status in PASS:
                states[key]="APPEND_TESTED_THIS_RUN" if x.get("added",0)>0 else ("DIRECT_MATCH_NO_TAIL" if x.get("direct_source_checked") or x.get("official_overlap") else "CONTRACT_MATCH_NO_TAIL")
            else:states[key]="BLOCKED_CONTRACT"
    for name in ("canada_batch","canada_review","uk_family_review","japan_review","swiss_review","aunz_review"):
        default={"canada_batch":"CAD","canada_review":"CAD","uk_family_review":"GBP","japan_review":"JPY","swiss_review":"CHF"}.get(name)
        for x in receipt.get(name,[]):
            c=x.get("currency",default)
            if c and x.get("id"):
                states.setdefault((c,x["id"]),"DIRECT_REVIEW_ONLY" if name=="canada_batch" and x.get("official_overlap") else "REVIEW_ONLY")
    direct={(x["currency"],x["site_index"]):x for x in receipt.get("fred_direct_batch",[])}
    eurostat={(x["currency"],x["site_index"]):x for x in receipt.get("eurostat_direct_batch",[])}
    statcan={(x["currency"],x["site_index"]):x for x in receipt.get("statcan_direct_batch",[])}
    ons={(x["currency"],x["site_index"]):x for x in receipt.get("ons_direct_batch",[])}
    abs_rows={(x["currency"],x["site_index"]):x for x in receipt.get("abs_direct_batch",[])}
    rba_rows={(x["currency"],x["site_index"]):x for x in receipt.get("rba_direct_batch",[])}
    revisions={(x["currency"],x["site_index"]):x for x in receipt.get("revision_batch",[])}
    cb={(x["currency"],x["site_index"]):x for x in receipt.get("cb_bulk_batch",[])}
    seco={(x["currency"],x["site_index"]):x for x in receipt.get("seco_batch",[])}
    statcan_derived={(x["currency"],x["site_index"]):x for x in receipt.get("statcan_derived_batch",[])}
    statcan_recovery={(x["currency"],x["site_index"]):x for x in receipt.get("statcan_recovery_batch",[])}
    swiss_derived={(x["currency"],x["site_index"]):x for x in receipt.get("swiss_derived_batch",[])}
    statcan_remaining={(x["currency"],x["site_index"]):x for x in receipt.get("statcan_remaining_batch",[])}
    housing_gdp={(x["currency"],x["site_index"]):x for x in receipt.get("housing_gdp_batch",[])}
    cad_rates={(x["currency"],x["site_index"]):x for x in receipt.get("cad_rates_batch",[])}
    au_derived={(x["currency"],x["site_index"]):x for x in receipt.get("au_derived_batch",[])}
    fso_cpi={(x["currency"],x["site_index"]):x for x in receipt.get("fso_cpi_batch",[])}
    fso_household={(x["currency"],x["site_index"]):x for x in receipt.get("fso_household_batch",[])}
    fso_impi={(x["currency"],x["site_index"]):x for x in receipt.get("fso_impi_batch",[])}
    fso_final={(x["currency"],x["site_index"]):x for x in receipt.get("fso_final_batch",[])}
    estat_bulk={(x["currency"],x["site_index"]):x for x in receipt.get("estat_bulk_batch",[])}
    rows=[];groups=defaultdict(list);fred=defaultdict(list)
    for c,series in data["macro"].items():
        engine={r["id"]:r for r in up[c]}
        for i,s in enumerate(series):
            eid=s.get("engine_series_id")
            url=s.get("source_url")
            family,u=host_family(url)
            er=engine.get(eid,{})
            p=er.get("current_vintage_provenance") or {}
            resolved_family,_=host_family(p.get("source_url"))
            if family=="ENGINE_GITHUB" and resolved_family not in ("NO_URL","INVALID_URL","ENGINE_GITHUB"):family=resolved_family
            fid=exact_fred_id(s,u)
            explicit=s.get("fred_series_id")
            fstatus="NOT_FRED"
            if family=="FRED":
                if fid and explicit not in (None,"",fid):fstatus="FRED_ID_CONFLICT"
                elif fid:fstatus="FRED_EXACT_URL_ID"
                elif explicit:fstatus="FRED_FIELD_ONLY"
                else:fstatus="FRED_ID_REVIEW"
            state=states.get((c,eid),"ENGINE_MATCH_UNREVIEWED" if eid in engine else "NOT_CONNECTED_TO_MACRO_ENGINE")
            direct_status=direct.get((c,i),{}).get("status")
            if direct_status=="DIRECT_APPEND_TESTED":state="DIRECT_FRED_APPEND_TESTED"
            elif direct_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_FRED_CONTRACT_MATCH"
            es_status=eurostat.get((c,i),{}).get("status")
            if es_status=="DIRECT_APPEND_TESTED":state="DIRECT_EUROSTAT_APPEND_TESTED"
            elif es_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_EUROSTAT_CONTRACT_MATCH"
            sc_status=statcan.get((c,i),{}).get("status")
            if sc_status=="DIRECT_APPEND_TESTED":state="DIRECT_STATCAN_APPEND_TESTED"
            elif sc_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_STATCAN_CONTRACT_MATCH"
            ons_status=ons.get((c,i),{}).get("status")
            if ons_status=="DIRECT_APPEND_TESTED":state="DIRECT_ONS_APPEND_TESTED"
            elif ons_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_ONS_CONTRACT_MATCH"
            abs_status=abs_rows.get((c,i),{}).get("status")
            if abs_status=="DIRECT_APPEND_TESTED":state="DIRECT_ABS_APPEND_TESTED"
            elif abs_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_ABS_CONTRACT_MATCH"
            rba_status=rba_rows.get((c,i),{}).get("status")
            if rba_status=="DIRECT_APPEND_TESTED":state="DIRECT_RBA_APPEND_TESTED"
            elif rba_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_RBA_CONTRACT_MATCH"
            if revisions.get((c,i),{}).get("status")=="REVISION_VINTAGE_TESTED":state="REVISION_VINTAGE_TESTED"
            cb_status=cb.get((c,i),{}).get("status")
            if cb_status=="DIRECT_APPEND_TESTED":state="DIRECT_CB_APPEND_TESTED"
            elif cb_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_CB_CONTRACT_MATCH"
            seco_status=seco.get((c,i),{}).get("status")
            if seco_status=="DIRECT_APPEND_TESTED":state="DIRECT_SECO_APPEND_TESTED"
            elif seco_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_SECO_CONTRACT_MATCH"
            sd_status=statcan_derived.get((c,i),{}).get("status")
            if sd_status=="DIRECT_APPEND_TESTED":state="DIRECT_STATCAN_DERIVED_APPEND_TESTED"
            elif sd_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_STATCAN_DERIVED_CONTRACT_MATCH"
            sr_status=statcan_recovery.get((c,i),{}).get("status")
            if sr_status=="DIRECT_APPEND_TESTED":state="DIRECT_STATCAN_RECOVERY_APPEND_TESTED"
            elif sr_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_STATCAN_RECOVERY_CONTRACT_MATCH"
            ch_status=swiss_derived.get((c,i),{}).get("status")
            if ch_status=="DIRECT_APPEND_TESTED":state="DIRECT_SWISS_DERIVED_APPEND_TESTED"
            elif ch_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_SWISS_DERIVED_CONTRACT_MATCH"
            sm_status=statcan_remaining.get((c,i),{}).get("status")
            if sm_status=="DIRECT_APPEND_TESTED":state="DIRECT_STATCAN_REMAINING_APPEND_TESTED"
            elif sm_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_STATCAN_REMAINING_CONTRACT_MATCH"
            hg_status=housing_gdp.get((c,i),{}).get("status")
            if hg_status=="DIRECT_APPEND_TESTED":state="DIRECT_HOUSING_GDP_APPEND_TESTED"
            elif hg_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_HOUSING_GDP_CONTRACT_MATCH"
            es_status=estat_bulk.get((c,i),{}).get("status")
            if es_status=="DIRECT_APPEND_TESTED":state="DIRECT_ESTAT_APPEND_TESTED"
            elif es_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_ESTAT_CONTRACT_MATCH"
            ff_status=fso_final.get((c,i),{}).get("status")
            if ff_status=="DIRECT_APPEND_TESTED":state="DIRECT_FSO_FINAL_APPEND_TESTED"
            elif ff_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_FSO_FINAL_CONTRACT_MATCH"
            fi_status=fso_impi.get((c,i),{}).get("status")
            if fi_status=="DIRECT_APPEND_TESTED":state="DIRECT_FSO_IMPI_APPEND_TESTED"
            elif fi_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_FSO_IMPI_CONTRACT_MATCH"
            fh_status=fso_household.get((c,i),{}).get("status")
            if fh_status=="DIRECT_APPEND_TESTED":state="DIRECT_FSO_HOUSEHOLD_APPEND_TESTED"
            elif fh_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_FSO_HOUSEHOLD_CONTRACT_MATCH"
            fc_status=fso_cpi.get((c,i),{}).get("status")
            if fc_status=="DIRECT_APPEND_TESTED":state="DIRECT_FSO_CPI_APPEND_TESTED"
            elif fc_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_FSO_CPI_CONTRACT_MATCH"
            ad_status=au_derived.get((c,i),{}).get("status")
            if ad_status=="DIRECT_APPEND_TESTED":state="DIRECT_AU_DERIVED_APPEND_TESTED"
            elif ad_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_AU_DERIVED_CONTRACT_MATCH"
            cr_status=cad_rates.get((c,i),{}).get("status")
            if cr_status=="DIRECT_APPEND_TESTED":state="DIRECT_CAD_RATE_APPEND_TESTED"
            elif cr_status=="DIRECT_CONTRACT_MATCH_NO_TAIL":state="DIRECT_CAD_RATE_CONTRACT_MATCH"
            row={"currency":c,"site_index":i,"label":s.get("label"),"engine_id":eid,"source_family":family,"source_host":u.hostname if u else None,"source_url":url,"source_series_id":s.get("source_series_id"),"fred_series_id":explicit,"fred_url_id":fid,"fred_identity_status":fstatus,"unit":s.get("unit"),"frequency":s.get("frequency"),"last_date":s.get("last_date"),"observation_count":len(s["dates"]),"state":state,"metadata_keys":sorted(k for k in s if k not in ("dates","values"))}
            rows.append(row);groups[family].append(row)
            if fstatus=="FRED_EXACT_URL_ID":fred[fid].append(row)
    need(len(rows)==1240,"source catalog site inventory")
    active={"APPEND_TESTED_THIS_RUN","BASE_CONTRACT_MATCH","DIRECT_MATCH_NO_TAIL","CONTRACT_MATCH_NO_TAIL","DIRECT_FRED_APPEND_TESTED","DIRECT_FRED_CONTRACT_MATCH","DIRECT_EUROSTAT_APPEND_TESTED","DIRECT_EUROSTAT_CONTRACT_MATCH","DIRECT_STATCAN_APPEND_TESTED","DIRECT_STATCAN_CONTRACT_MATCH","DIRECT_ONS_APPEND_TESTED","DIRECT_ONS_CONTRACT_MATCH","DIRECT_ABS_APPEND_TESTED","DIRECT_ABS_CONTRACT_MATCH","DIRECT_RBA_APPEND_TESTED","DIRECT_RBA_CONTRACT_MATCH","REVISION_VINTAGE_TESTED","DIRECT_CB_APPEND_TESTED","DIRECT_CB_CONTRACT_MATCH","DIRECT_SECO_APPEND_TESTED","DIRECT_SECO_CONTRACT_MATCH","DIRECT_STATCAN_DERIVED_APPEND_TESTED","DIRECT_STATCAN_DERIVED_CONTRACT_MATCH","DIRECT_STATCAN_RECOVERY_APPEND_TESTED","DIRECT_STATCAN_RECOVERY_CONTRACT_MATCH","DIRECT_SWISS_DERIVED_APPEND_TESTED","DIRECT_SWISS_DERIVED_CONTRACT_MATCH","DIRECT_STATCAN_REMAINING_APPEND_TESTED","DIRECT_STATCAN_REMAINING_CONTRACT_MATCH","DIRECT_HOUSING_GDP_APPEND_TESTED","DIRECT_HOUSING_GDP_CONTRACT_MATCH","DIRECT_CAD_RATE_APPEND_TESTED","DIRECT_CAD_RATE_CONTRACT_MATCH","DIRECT_AU_DERIVED_APPEND_TESTED","DIRECT_AU_DERIVED_CONTRACT_MATCH","DIRECT_FSO_CPI_APPEND_TESTED","DIRECT_FSO_CPI_CONTRACT_MATCH","DIRECT_FSO_HOUSEHOLD_APPEND_TESTED","DIRECT_FSO_HOUSEHOLD_CONTRACT_MATCH","DIRECT_FSO_IMPI_APPEND_TESTED","DIRECT_FSO_IMPI_CONTRACT_MATCH","DIRECT_FSO_FINAL_APPEND_TESTED","DIRECT_FSO_FINAL_CONTRACT_MATCH","DIRECT_ESTAT_APPEND_TESTED","DIRECT_ESTAT_CONTRACT_MATCH"}
    summary={}
    for family,rs in groups.items():
        pending=[r for r in rs if r["state"] not in active]
        summary[family]={"total":len(rs),"configured_currently_matching":len(rs)-len(pending),"pending":len(pending),"unconnected":sum(r["state"]=="NOT_CONNECTED_TO_MACRO_ENGINE" for r in rs),"explicit_source_id":sum(bool(r["source_series_id"]) for r in rs),"missing_unit":sum(not r["unit"] for r in rs),"frequency":dict(Counter(str(r["frequency"]) for r in rs))}
    pending_inventory=[{k:r[k] for k in ("currency","site_index","label","source_family","source_series_id","engine_id","unit","frequency","last_date","state")} for r in rows if r["state"] not in active]
    need(len(pending_inventory)+sum(r["state"] in active for r in rows)==1240,"pending inventory conservation")
    fred_candidates=[r for r in rows if r["fred_identity_status"]=="FRED_EXACT_URL_ID" and r["state"]=="NOT_CONNECTED_TO_MACRO_ENGINE"]
    fred_counts=Counter(r["fred_url_id"] for r in fred_candidates)
    examples=[{k:r[k] for k in ("currency","label","fred_url_id","source_series_id","unit","frequency","last_date","observation_count")} for r in fred_candidates[:12]]
    return {"publication":False,"new_admissions":0,"total":len(rows),"observations":sum(r["observation_count"] for r in rows),"states":dict(Counter(r["state"] for r in rows)),"configured_currently_matching":sum(r["state"] in active for r in rows),"direct_fred_configured":sum(r["state"] in ("DIRECT_FRED_APPEND_TESTED","DIRECT_FRED_CONTRACT_MATCH") for r in rows),"direct_eurostat_configured":sum(r["state"] in ("DIRECT_EUROSTAT_APPEND_TESTED","DIRECT_EUROSTAT_CONTRACT_MATCH") for r in rows),"direct_statcan_configured":sum(r["state"] in ("DIRECT_STATCAN_APPEND_TESTED","DIRECT_STATCAN_CONTRACT_MATCH") for r in rows),"direct_ons_configured":sum(r["state"] in ("DIRECT_ONS_APPEND_TESTED","DIRECT_ONS_CONTRACT_MATCH") for r in rows),"direct_abs_configured":sum(r["state"] in ("DIRECT_ABS_APPEND_TESTED","DIRECT_ABS_CONTRACT_MATCH") for r in rows),"direct_rba_configured":sum(r["state"] in ("DIRECT_RBA_APPEND_TESTED","DIRECT_RBA_CONTRACT_MATCH") for r in rows),"revision_vintage_configured":sum(r["state"]=="REVISION_VINTAGE_TESTED" for r in rows),"families":summary,"pending_inventory":pending_inventory,"fred_exact_url_unconnected_rows":len(fred_candidates),"fred_exact_url_unconnected_unique_ids":len(fred_counts),"fred_duplicate_ids":sum(n>1 for n in fred_counts.values()),"fred_examples":examples,"metadata_key_counts":dict(Counter(k for r in rows for k in r["metadata_keys"])),"rows":rows}
