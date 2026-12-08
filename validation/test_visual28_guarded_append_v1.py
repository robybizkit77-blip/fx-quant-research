import copy
import unittest
from datetime import date,timedelta
from validation.visual28_guarded_append_v1 import update_row,assemble,blob,CONTRACTS

class AppendGuard(unittest.TestCase):
    def setUp(self):
        self.key=("AUD","AU_FCMYGBAG5D_history_FCMYGBAG5D")
        source=CONTRACTS[self.key][0]
        dates=[(date(2026,1,1)+timedelta(days=i)).isoformat() for i in range(25)]
        self.site=dict(engine_series_id=self.key[1],frequency="daily",unit="% p.a.",source_series_id=source,source_url="https://www.rba.gov.au/statistics/tables/csv/f2-data.csv",dates=dates[:24],values=[4.0]*24,last_date=dates[23],last_value=4.0,observation_count=24)
        self.up=dict(id=self.key[1],dates=dates,values=[4.0]*24+[4.1],last_date=dates[-1],last_value=4.1,rba_f2_official_history_bridge=dict(series_id=source,csv_url=self.site["source_url"],xlsx_url="https://www.rba.gov.au/statistics/tables/xls/f02d.xlsx",observation_date=dates[-1],publication_date=dates[-1],no_interpolation=True,first_release_PIT_certified=False,current_market_quote=False,csv_sha256="a"*64,xlsx_sha256="b"*64))
        self.cutoff=date(2026,1,25)
    def run_update(self,site=None,up=None,cutoff=None):
        return update_row(site if site is not None else self.site,up if up is not None else self.up,self.key,cutoff or self.cutoff,"c"*40)
    def test_append_and_idempotency(self):
        before=copy.deepcopy(self.site)
        out,n,k=self.run_update()
        self.assertEqual((n,k),(24,1))
        self.assertEqual(out["values"][:-1],before["values"])
        self.assertEqual(self.site,before)
        self.assertEqual(self.run_update(site=out),(out,25,0))
    def test_revision(self):
        self.up["values"][0]=9
        with self.assertRaises(ValueError):self.run_update()
    def test_internal_gap(self):
        self.up["dates"].pop(5);self.up["values"].pop(5)
        with self.assertRaises(ValueError):self.run_update()
    def test_future(self):
        with self.assertRaises(ValueError):self.run_update(cutoff=date(2026,1,24))
    def test_source_change(self):
        self.up["rba_f2_official_history_bridge"]["series_id"]="other"
        with self.assertRaises(ValueError):self.run_update()
    def test_insufficient_overlap(self):
        self.up["dates"]=self.up["dates"][-5:];self.up["values"]=self.up["values"][-5:]
        with self.assertRaises(ValueError):self.run_update()
    def test_duplicate(self):
        self.up["dates"][1]=self.up["dates"][0]
        with self.assertRaises(ValueError):self.run_update()
    def test_hash_missing(self):
        self.up["rba_f2_official_history_bridge"]["csv_sha256"]="unknown"
        with self.assertRaises(ValueError):self.run_update()
    def test_new_source_receipt_required(self):
        self.site["staging_update_receipt"]={"source_csv_sha256":"a"*64}
        with self.assertRaises(ValueError):self.run_update()
    def test_unapproved_html(self):
        with self.assertRaises(ValueError):assemble(b"bad",b"{}",blob(b"{}"),self.cutoff)


class SharedRates(unittest.TestCase):
    def fixture(self):
        from validation.visual28_guarded_append_v1 import SHARED_RATES
        data={"macro":{},"rates":{}}
        for (c,k),ident in SHARED_RATES.items():
            src={"engine_series_id":ident,"unit":"Percent","source_url":"source","dates":["2026-01-01","2026-01-02"],"values":[1,2],"last_date":"2026-01-02","last_value":2}
            view={"unit":"Percent","source_url":"source","dates":["2026-01-01"],"values":[1],"last_date":"2026-01-01","last_value":1,"observation_count":1,"label":"keep"}
            data["macro"].setdefault(c,[]).append(src)
            data["rates"].setdefault(c,{"untouched":{"value":3}})[k]=view
        return data
    def test_exact_prefix_append_and_repeat(self):
        from validation.visual28_guarded_append_v1 import align_shared_rates
        data=self.fixture(); before=copy.deepcopy(data)
        rows=align_shared_rates(data)
        self.assertEqual(sum(r["added"] for r in rows),4)
        self.assertEqual(data["macro"],before["macro"])
        for c in data["rates"]:
            self.assertEqual(data["rates"][c]["untouched"],before["rates"][c]["untouched"])
        self.assertEqual(data["rates"]["USD"]["term_premium"]["label"],"keep")
        self.assertEqual(sum(r["added"] for r in align_shared_rates(data)),0)
    def test_history_revision_block(self):
        from validation.visual28_guarded_append_v1 import align_shared_rates
        data=self.fixture()
        data["rates"]["USD"]["term_premium"].update(values=[9],last_value=9)
        with self.assertRaises(ValueError):align_shared_rates(data)
    def test_unit_mismatch_block(self):
        from validation.visual28_guarded_append_v1 import align_shared_rates
        data=self.fixture()
        data["rates"]["USD"]["term_premium"]["unit"]="bp"
        with self.assertRaises(ValueError):align_shared_rates(data)
    def test_registry_missing(self):
        from validation.visual28_guarded_append_v1 import verify_shared_registry
        with self.assertRaises(ValueError):verify_shared_registry(b"",self.fixture())


    def test_shorter_view_window_keeps_original_start(self):
        from validation.visual28_guarded_append_v1 import align_shared_rates
        data=self.fixture()
        src=next(x for x in data["macro"]["USD"] if x["engine_series_id"]=="US_DFII10_history_DFII10")
        src["dates"].insert(0,"2025-12-31");src["values"].insert(0,0.9)
        align_shared_rates(data)
        self.assertEqual(data["rates"]["USD"]["real"]["dates"],["2026-01-01","2026-01-02"])

class FredExtension(unittest.TestCase):
    def fixture(self,source):
        from validation.visual28_guarded_append_v1 import FRED_CONTRACTS
        unit, freq, site_freq, label, route=FRED_CONTRACTS[source]
        key=next(k for k,v in CONTRACTS.items() if v==(source,"FRED"))
        step=7 if freq=="W" else 1
        ds=[(date(2025,1,1)+timedelta(days=i*step)).isoformat() for i in range(25)]
        url="https://fred.stlouisfed.org/series/"+source
        site=dict(engine_series_id=key[1],frequency=site_freq,unit=unit,label=label,source_url=url if route=="direct" else "https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json",fred_series_id=source,dates=ds[:-1],values=[1.0]*24,last_date=ds[-2],last_value=1.0,observation_count=24)
        up=dict(id=key[1],unit=unit,frequency=freq,dates=ds,values=[1.0]*24+[1.1],last_date=ds[-1],last_value=1.1,current_vintage_provenance=dict(status="FRED_PUBLISHED_CURRENT_REVISED_HISTORY_NOT_PIT",source_series_id=source,source_url=url,source_series_first_release_PIT_certified=False,runner_first_seen_utc="2025-12-01T10:00:00Z",source_units_verified=unit.lower()+" , not seasonally adjusted",source_csv_sha256="a"*64,source_metadata_sha256="b"*64))
        return key,site,up
    def test_four_fred_contracts_and_no_model_estimate_mislabel(self):
        for source in ("MORTGAGE30US","DTWEXBGS","T10YIE","DFII10"):
            with self.subTest(source=source):
                key,site,up=self.fixture(source)
                out,n,k=update_row(site,up,key,date(2025,12,2),"c"*40)
                self.assertEqual((n,k),(24,1))
                self.assertFalse(out["staging_update_receipt"]["model_estimate_not_market_quote"])
                self.assertEqual(out["dates"][:-1],site["dates"])
    def test_wrong_weekly_frequency_block(self):
        key,site,up=self.fixture("MORTGAGE30US")
        up["frequency"]="D"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,12,2),"c"*40)
    def test_wrong_index_unit_block(self):
        key,site,up=self.fixture("DTWEXBGS")
        up["unit"]="Percent"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,12,2),"c"*40)
    def test_wrong_direct_source_block(self):
        key,site,up=self.fixture("DFII10")
        site["fred_series_id"]="DGS10"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,12,2),"c"*40)


class EurozoneExtension(unittest.TestCase):
    def fixture(self):
        from validation.visual28_guarded_append_v1 import ENGINE_URL
        key=("EUR","EA_HICP_CORE_YOY_history_value")
        ds=[f"{2023+i//12}-{i%12+1:02d}" for i in range(25)]
        source="TOT_X_NRG_FOOD"
        filters={"freq":"M","unit":"RCH_A","coicop18":source,"geo":"EA"}
        site=dict(engine_series_id=key[1],frequency="monthly",unit="Percent YoY",label="HICP core",source_series_id=key[1],source_url=ENGINE_URL,dates=[d+"-01" for d in ds[:-1]],values=[2]*24,last_date=ds[-2]+"-01",last_value=2,observation_count=24)
        up=dict(id=key[1],frequency="M",unit="Percent YoY",dates=ds,values=[2]*24+[2.1],last_date=ds[-1],last_value=2.1,current_vintage_provenance=dict(status="OFFICIAL_CURRENT_REVISED_HISTORY_NOT_PIT",source_url="https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr?freq=M&unit=RCH_A&coicop18="+source+"&geo=EA",definition=dict(dataset="prc_hicp_minr",filters=filters,geography="EA changing composition"),source_json_sha256="a"*64,runner_first_seen_utc="2025-02-01T10:00:00Z",source_series_first_release_PIT_certified=False))
        return key,site,up
    def test_monthly_normalization_and_finality(self):
        key,site,up=self.fixture()
        out,n,k=update_row(site,up,key,date(2025,2,2),"c"*40)
        self.assertEqual((n,k),(24,1))
        self.assertEqual(out["last_date"],"2025-01-01")
        self.assertEqual(out["staging_update_receipt"]["release_finality"],"NOT_CERTIFIED")
        self.assertEqual(update_row(out,up,key,date(2025,2,2),"c"*40),(out,25,0))
    def test_wrong_geography(self):
        key,site,up=self.fixture()
        up["current_vintage_provenance"]["definition"]["filters"]["geo"]="EU"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,2,2),"c"*40)
    def test_unreleased_month(self):
        key,site,up=self.fixture()
        up["current_vintage_provenance"]["runner_first_seen_utc"]="2025-01-20T10:00:00Z"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,2,2),"c"*40)
    def test_normalized_duplicate(self):
        key,site,up=self.fixture()
        up["dates"][1]=up["dates"][0]+"-01"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,2,2),"c"*40)
    def test_week_and_midnight_formats(self):
        from validation.visual28_guarded_append_v1 import euro_period,euro_end
        self.assertEqual(euro_period("2026-12-06T00:00:00Z","D"),"2026-12-06")
        self.assertEqual(euro_end(euro_period("2026-W48","W"),"W"),date(2026,11,29))
        with self.assertRaises(ValueError):euro_period("2026-W54","W")
        with self.assertRaises(ValueError):euro_period("2026-12-06T12:00:00Z","D")
    def test_liquidity_preserves_view(self):
        from validation.visual28_guarded_append_v1 import align_euro_liquidity,ENGINE_URL
        row=dict(label="Liquidità in eccesso",unit="EUR millions",source_url=ENGINE_URL,dates=["2026-01-01","2026-01-02"],values=[1,2],last_date="2026-01-02",last_value=2,observation_count=2)
        src=copy.deepcopy(row);src["engine_series_id"]="EA_EXCESS_LIQUIDITY_history_value"
        src["dates"].append("2026-01-03");src["values"].append(3);src.update(last_date="2026-01-03",last_value=3,observation_count=3)
        data={"macro":{"EUR":[src]},"liq":{"EUR":{"liquidity":row}}}
        self.assertEqual(align_euro_liquidity(data)["added"],1)
        self.assertEqual(row["values"],[1,2,3])
        self.assertEqual(align_euro_liquidity(data)["added"],0)
        row["values"][0]=9
        with self.assertRaises(ValueError):align_euro_liquidity(data)


class UKIADBExtension(unittest.TestCase):
    def fixture(self):
        from validation.visual28_guarded_append_v1 import ENGINE_URL
        import calendar
        key=("GBP","UK_SECURED_LENDING_YOY_history_value")
        months=[(2023+i//12,1+i%12) for i in range(25)]
        ds=[date(y,m,calendar.monthrange(y,m)[1]).strftime("%d %b %Y") for y,m in months]
        site=dict(engine_series_id=key[1],frequency="monthly",unit="Percent",label="Credito garantito / secured lending YoY",source_url=ENGINE_URL,dates=[f"{y}-{m:02d}-01" for y,m in months[:-1]],values=[3]*24,last_date="2024-12-01",last_value=3,observation_count=24)
        up=dict(id=key[1],frequency="M",unit="Percent",dates=ds,values=[3]*24+[3.1],last_date=ds[-1],last_value=3.1,current_vintage_provenance=dict(status="BOE_IADB_CURRENT_REVISED_HISTORY_NOT_PIT",source_series_id="LPMVTYI",source_url="https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&SeriesCodes=LPMVTYI",source_csv_sha256="a"*64,runner_first_seen_utc="2025-02-01T10:00:00Z",source_series_first_release_PIT_certified=False))
        return key,site,up
    def test_uk_append_and_idempotency(self):
        key,site,up=self.fixture()
        out,n,k=update_row(site,up,key,date(2025,2,2),"c"*40)
        self.assertEqual((n,k),(24,1))
        self.assertEqual(out["last_date"],"2025-01-01")
        self.assertEqual(update_row(out,up,key,date(2025,2,2),"c"*40),(out,25,0))
    def test_uk_wrong_source(self):
        key,site,up=self.fixture()
        up["current_vintage_provenance"]["source_series_id"]="other"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,2,2),"c"*40)
    def test_uk_revision_block(self):
        key,site,up=self.fixture()
        up["values"][0]=9
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,2,2),"c"*40)
    def test_uk_unreleased_month(self):
        key,site,up=self.fixture()
        up["current_vintage_provenance"]["runner_first_seen_utc"]="2025-01-20T10:00:00Z"
        with self.assertRaises(ValueError):update_row(site,up,key,date(2025,2,2),"c"*40)
    def test_uk_format_rules(self):
        from validation.visual28_guarded_append_v1 import uk_period,uk_format
        self.assertEqual(uk_period("28 Feb 2026","M"),"2026-02")
        self.assertEqual(uk_format("2026-11","31 Oct 2026","M"),"30 Nov 2026")
        self.assertEqual(uk_period("2026-12-02","W"),"2026-12-02")
        with self.assertRaises(ValueError):uk_period("27 Feb 2026","M")
        with self.assertRaises(ValueError):uk_period("2026-02-15","M")
    def test_uk_shared_views(self):
        from validation.visual28_guarded_append_v1 import align_uk_liquidity,ENGINE_URL
        data={"macro":{"GBP":[]},"liq":{"GBP":{}}}
        for k,i,ds in [("credit","UK_SECURED_LENDING_YOY_history_value",["2025-01-01","2025-02-01"]),("liquidity","UK_BOE_RESERVE_BALANCES_history_value",["2025-01-01","2025-01-08"])]:
            view=dict(label=k,unit="Percent",source_url=ENGINE_URL,dates=ds[:1],values=[1],last_date=ds[0],last_value=1,observation_count=1)
            src=copy.deepcopy(view);src.update(engine_series_id=i,dates=ds,values=[1,2],last_date=ds[-1],last_value=2,observation_count=2)
            data["macro"]["GBP"].append(src);data["liq"]["GBP"][k]=view
        self.assertEqual(sum(r["added"] for r in align_uk_liquidity(data)),2)
        self.assertEqual(sum(r["added"] for r in align_uk_liquidity(data)),0)
        data["liq"]["GBP"]["credit"]["values"][0]=8
        with self.assertRaises(ValueError):align_uk_liquidity(data)

class JapanBOJLoanExtension(unittest.TestCase):
    def fixture(self):
        from validation.visual28_guarded_append_v1 import ENGINE_URL
        key=("JPY","JP_NEW_LOANS_RATE_history_value")
        source="DLLR2CIDBNL1"
        ds=[f"{2023+i//12}-{i%12+1:02d}" for i in range(25)]
        site=dict(engine_series_id=key[1],source_series_id=key[1],source_url=ENGINE_URL,frequency="monthly",unit="Percent per annum",label="Tasso nuovi prestiti",dates=ds[:-1],values=[1]*24,last_date=ds[-2],last_value=1,observation_count=24)
        up=dict(id=key[1],unit="Percent per annum",frequency="M",dates=ds,values=[1]*24+[1.1],last_date=ds[-1],last_value=1.1,current_vintage_provenance=dict(status="BOJ_CURRENT_REVISED_HISTORY_NOT_PIT",source_series_id=source,source_database="IR04",source_url="https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=IR04&code="+source,source_metadata={"SERIES_CODE":source,"UNIT":"Percent per annum","FREQUENCY":"MONTHLY","NAME_OF_TIME_SERIES":"New Loans and Discounts/Total/Domestically Licensed Banks"},source_json_sha256="a"*64,source_series_first_release_PIT_certified=False,runner_first_seen_utc="2025-02-01T10:00:00Z"))
        return key,site,up
    def test_jp_append_and_idempotency(self):
        k,s,u=self.fixture()
        out,n,m=update_row(s,u,k,date(2025,2,2),"c"*40)
        self.assertEqual((n,m),(24,1))
        self.assertEqual(out["last_date"],"2025-01")
        self.assertEqual(out["dates"][:-1],s["dates"])
        self.assertEqual(update_row(out,u,k,date(2025,2,2),"c"*40),(out,25,0))
    def test_jp_revision_block(self):
        k,s,u=self.fixture()
        u["values"][0]=9
        with self.assertRaises(ValueError):update_row(s,u,k,date(2025,2,2),"c"*40)
    def test_jp_wrong_route_block(self):
        k,s,u=self.fixture()
        u["current_vintage_provenance"]["source_url"]=u["current_vintage_provenance"]["source_url"].replace("IR04","MD11")
        with self.assertRaises(ValueError):update_row(s,u,k,date(2025,2,2),"c"*40)
    def test_jp_wrong_metadata_block(self):
        k,s,u=self.fixture()
        u["current_vintage_provenance"]["source_metadata"]["UNIT"]="JPY"
        with self.assertRaises(ValueError):update_row(s,u,k,date(2025,2,2),"c"*40)
    def test_jp_unreleased_month_block(self):
        k,s,u=self.fixture()
        u["current_vintage_provenance"]["runner_first_seen_utc"]="2025-01-20T10:00:00Z"
        with self.assertRaises(ValueError):update_row(s,u,k,date(2025,2,2),"c"*40)

class StatCanRateLimit(unittest.TestCase):
    def test_retry_after(self):
        from validation.visual28_statcan_direct_bulk_v1 import retry_delay
        self.assertEqual(retry_delay(None,0),5)
        self.assertEqual(retry_delay(None,1),15)
        self.assertEqual(retry_delay("12",0),12)
        self.assertEqual(retry_delay("0",0),1)
        self.assertIsNone(retry_delay("120",0))
        self.assertIsNone(retry_delay("invalid",0))
        self.assertEqual(retry_delay("Thu, 01 Jan 1970 00:00:20 GMT",0,now=0),20)

    def test_throttle_and_retry(self):
        import io,json,urllib.error
        from unittest.mock import patch,MagicMock
        from validation import visual28_statcan_direct_bulk_v1 as wds
        err=urllib.error.HTTPError(wds.BASE+"getCodeSets",429,"Too Many Requests",{"Retry-After":"2"},None)
        response=MagicMock()
        response.__enter__.return_value=response
        response.status=200;response.url=wds.BASE+"getCodeSets";response.read.return_value=b'{"ok":true}'
        with patch.object(wds,"_WDS_NEXT",0),patch.object(wds,"_WDS_COOLDOWN",0),patch.object(wds.time,"sleep") as sleep,patch.object(wds.urllib.request,"urlopen",side_effect=[err,response]) as call:
            payload,h=wds.request("getCodeSets")
            self.assertEqual(payload,{"ok":True})
            self.assertEqual(call.call_count,2)
            self.assertIn(unittest.mock.call(2),sleep.call_args_list)

    def test_long_limit_stops_other_calls(self):
        import urllib.error
        from unittest.mock import patch
        from validation import visual28_statcan_direct_bulk_v1 as wds
        err=urllib.error.HTTPError(wds.BASE+"getCodeSets",429,"Too Many Requests",{"Retry-After":"120"},None)
        with patch.object(wds,"_WDS_NEXT",0),patch.object(wds,"_WDS_COOLDOWN",0),patch.object(wds.time,"sleep") as sleep,patch.object(wds.urllib.request,"urlopen",side_effect=err) as call:
            with self.assertRaises(urllib.error.HTTPError):wds.request("getCodeSets")
            with self.assertRaises(RuntimeError):wds.request("getCodeSets")
            self.assertEqual(call.call_count,1)
            sleep.assert_not_called()

if __name__=="__main__":unittest.main()
