"""Official release calendar ingestion, independent of market observations."""
import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from tools.visual28_calendar_review_v1 import get, encode, KEYS

ROME = ZoneInfo("Europe/Rome")
NY = ZoneInfo("America/New_York")
BEA = "https://apps.bea.gov/API/signup/release_dates.json"
BLS = "https://www.bls.gov/schedule/news_release/bls.ics"
FAMILIES = {
    "Gross Domestic Product": ("PIL reale", "crescita", True),
    "Personal Income and Outlays": ("Redditi, spesa e deflatore PCE", "inflazione", True),
    "U.S. International Trade in Goods and Services": ("Bilancia commerciale", "crescita", False),
    "Employment Situation": ("Occupazione (Employment Situation)", "lavoro", True),
    "Consumer Price Index": ("CPI · inflazione al consumo", "inflazione", True),
    "Producer Price Index": ("PPI · prezzi alla produzione", "inflazione", False),
    "Job Openings and Labor Turnover Survey": ("JOLTS · offerte di lavoro", "lavoro", False),
    "Employment Cost Index": ("Costo del lavoro", "lavoro", False),
}
BEA_KEYS = tuple(FAMILIES)[:3]
BLS_KEYS = tuple(FAMILIES)[3:]
SOURCES = {"cal_auto_bea": ["BEA", BEA], "cal_auto_bls": ["BLS", BLS]}
START = "2026-12-20"

def download(url):
    with urlopen(Request(url, headers={"User-Agent": "FXQuantResearch calendar verification/1.0 calendar contact GitHub robybizkit77-blip"}), timeout=30) as response:
        if response.status != 200: raise ValueError(f"HTTP {response.status}")
        raw = response.read(4000001)
    if not raw or len(raw)>4000000: raise ValueError("Invalid source size")
    return raw

def event(family, instant, source, period="Periodo da verificare"):
    if instant.tzinfo is None: raise ValueError("Timezone missing")
    local = instant.astimezone(ROME)
    label, cat, priority = FAMILIES[family]
    return {"family": family, "row": [local.date().isoformat(), local.strftime("%H:%M"), "USD", label, period, source, priority, None, None, None, cat, "", "Data e ora da calendario ufficiale; consenso non verificato"]}

def parse_bea(raw):
    obj = json.loads(raw)
    result = []
    for family in BEA_KEYS:
        dates = obj[family]["release_dates"]
        if not isinstance(dates, list) or not dates: raise ValueError(f"No releases for {family}")
        for value in set(dates):
            instant = dt.datetime.fromisoformat(value)
            result.append(event(family, instant, "cal_auto_bea"))
    return result

def parse_bls(raw):
    data = re.sub(r"\r?\n[ \t]", "", raw.decode("utf-8-sig"))
    if "BEGIN:VCALENDAR" not in data or "END:VCALENDAR" not in data: raise ValueError("Not an iCalendar feed")
    result = []
    for block in re.findall(r"BEGIN:VEVENT\r?\n(.*?)\r?\nEND:VEVENT", data, re.S):
        props = {}
        for line in block.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                props[key] = value
        summary = props.get("SUMMARY", "").replace("\\,", ",")
        family = next((f for f in BLS_KEYS if re.search(r"(?<![A-Za-z])"+re.escape(f)+r"(?![A-Za-z])", summary, re.I)), None)
        if not family: continue
        if family == "Employment Situation" and re.search(r"state|metro", summary, re.I): continue
        if props.get("STATUS") == "CANCELLED": continue
        times = [(k, v) for k,v in props.items() if k.split(";")[0] == "DTSTART"]
        if len(times)!=1: raise ValueError("Ambiguous DTSTART")
        key, val = times[0]
        if val.endswith("Z"):
            instant = dt.datetime.strptime(val,"%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        elif "TZID=America/New_York" in key or "TZID=US/Eastern" in key:
            instant = dt.datetime.strptime(val,"%Y%m%dT%H%M%S").replace(tzinfo=NY)
        else:
            raise ValueError("Unverified BLS timezone: "+key)
        result.append(event(family, instant, "cal_auto_bls"))
    return result

def collect(today):
    end = (dt.date.fromisoformat(today)+dt.timedelta(days=45)).isoformat()
    result = {"schema":1,"checked":today,"end":end,"sources":{},"not_enabled":{"BLS":"HTTP 403 on GitHub runner; not certified"}}
    for key,url,parser,families in (("cal_auto_bea",BEA,parse_bea,BEA_KEYS),):
        raw=download(url)
        rows=parser(raw)
        for family in families:
            if not any(r["family"]==family and today<=r["row"][0] for r in rows):
                raise ValueError("Missing future "+family)
        rows=[r for r in rows if START<=r["row"][0]<=end]
        rows=sorted({(r["family"],r["row"][0],r["row"][1]):r for r in rows}.values(),key=lambda r:(r["row"][0],r["row"][1],r["family"]))
        result["sources"][key]={"sha256":hashlib.sha256(raw).hexdigest(),"events":rows}
        print(key, len(rows), "parsed events", json.dumps(rows,ensure_ascii=False))
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",required=True)
    p.add_argument("--previous")
    args=p.parse_args()
    today=dt.datetime.now(ROME).date().isoformat()
    receipt=collect(today)
    if args.previous and Path(args.previous).exists():
        previous=json.loads(Path(args.previous).read_text())
        if previous["checked"]>today: raise ValueError("Receipt date went backwards")
        for source, value in receipt["sources"].items():
            previous_rows=previous["sources"][source]["events"]
            past=[r for r in previous_rows if r["row"][0]<today]
            current=[r for r in value["events"] if r["row"][0]>=today]
            value["events"]=past+current
    Path(args.output).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n")

if __name__=="__main__": main()
