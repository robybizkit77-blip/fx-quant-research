"""Selected official G8 release dates. No forecast values or market observations."""
import datetime as dt
import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
from tools.visual28_calendar_review_v1 import get,encode,KEYS

ROME=ZoneInfo("Europe/Rome")
START="2026-12-20"
CONFIG={
 "cal_auto_ons":("ONS","https://www.ons.gov.uk/calendar/releasecalendar","GBP"),
 "cal_auto_eurostat":("Eurostat","https://ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=0&category=2","EUR"),
 "cal_auto_rba":("RBA","https://www.rba.gov.au/schedules-events/schedule.html","AUD"),
 "cal_auto_boj":("BoJ","https://www.boj.or.jp/en/about/calendar/index.htm","JPY"),
 "cal_auto_snb":("SNB","https://www.snb.ch/en/services-events/digital-services/event-schedule","CHF"),
 "cal_auto_statcan":("Statistics Canada","https://www150.statcan.gc.ca/n1/dai-quo/cal2-eng.htm","CAD"),
 "cal_auto_statsnz":("Stats NZ","https://www.stats.govt.nz/release-calendar/calendar-export","NZD"),
}
# Fixed selection with Italian labels; patterns refer to the authority's original title.
RULES={
 "cal_auto_ons":[
 (r"^GDP quarterly national accounts","Conti nazionali trimestrali · PIL rivisto","crescita",True),
 (r"^GDP monthly estimate","PIL mensile reale","crescita",True),
 (r"^GDP first quarterly estimate","PIL trimestrale · prima stima","crescita",True),
 (r"^Public sector finances","Finanze pubbliche","fiscale",False),
 (r"^Consumer price inflation","CPI · inflazione al consumo","inflazione",True),
 (r"^Labour market overview","Mercato del lavoro","lavoro",True),
 (r"^Retail sales, Great Britain","Vendite al dettaglio","crescita",True),
 (r"^Balance of payments","Bilancia dei pagamenti","crescita",False),
 (r"^Business investment in the UK","Investimenti delle imprese","crescita",False),
 (r"^Producer price inflation","PPI · prezzi alla produzione","inflazione",False)],
 "cal_auto_eurostat":[
 (r"flash estimate.*inflation|inflation.*flash estimate","CPI · stima flash area euro","inflazione",True),
 (r"annual inflation|inflation rate|harmonised.*consumer prices","CPI · inflazione al consumo","inflazione",True),
 (r"unemployment","Disoccupazione","lavoro",True),
 (r"flash estimate.*GDP|GDP.*flash estimate","PIL · stima flash","crescita",True),
 (r"industrial production","Produzione industriale","crescita",False),
 (r"retail trade","Vendite al dettaglio","crescita",False),
 (r"international trade in goods","Bilancia commerciale","crescita",False),
 (r"producer prices","PPI · prezzi alla produzione","inflazione",False)],
 "cal_auto_rba":[
 (r"^Minutes of Monetary Policy Meeting$","Verbali RBA","comunicazione",True),
 (r"^Financial Aggregates$","Aggregati finanziari RBA","credito",False),
 (r"^Index of Commodity Prices$","Indice prezzi materie prime RBA","inflazione",False),
 (r"^Official Reserve Assets$","Riserve ufficiali RBA","liquidita",False),
 (r"^International Reserves & Foreign Currency Liquidity$","Riserve internazionali e liquidità FX","liquidita",False)],
 "cal_auto_boj":[
 (r"^Minutes of the Monetary Policy Meeting","Verbali BoJ · riunione ottobre","comunicazione",False),
 (r"^Summary of Opinions at the Monetary Policy Meeting","Sintesi delle opinioni BoJ","comunicazione",True),
 (r"^Speech by Governor UEDA","Intervento del governatore Ueda","comunicazione",False),
 (r"^Services Producer Price Index","Prezzi alla produzione dei servizi","inflazione",False),
 (r"^Indicators for Core CPI","Indicatori core CPI BoJ","inflazione",False),
 (r"^Monetary Base \(","Base monetaria","liquidita",False),
 (r"^Money Stock","Massa monetaria","liquidita",False),
 (r"^Corporate Goods Price Index","PPI · prezzi alla produzione","inflazione",False),
 (r"^Output Gap, Potential Growth Rate","Output gap e crescita potenziale BoJ","crescita",False),
 (r"^Consumption Activity Index","Indice attività dei consumi BoJ","crescita",False)],
 "cal_auto_snb":[
 (r"^Swiss balance of payments","Bilancia dei pagamenti","crescita",False),
 (r"^Summary of monetary policy discussion","Sintesi della discussione di politica monetaria SNB","comunicazione",True),
 (r"^Monetary policy assessment.*press release","Decisione SNB","decisione",True),
 (r"^Speech by","Intervento SNB","comunicazione",False)],
 "cal_auto_statsnz":[
 (r"^Consumers price index:","CPI · inflazione al consumo","inflazione",True),
 (r"^Selected price indexes:","Indici selezionati dei prezzi","inflazione",False),
 (r"^Household living-costs price indexes:","Costi della vita delle famiglie","inflazione",False),
 (r"^Labour market statistics:","Mercato del lavoro","lavoro",True),
 (r"^Employment indicators:","Indicatori occupazionali","lavoro",False),
 (r"^Building consents issued:","Permessi edilizi","crescita",False),
 (r"^Business count indicators:","Indicatori demografia delle imprese","crescita",False),
 (r"^Electronic card transactions:","Pagamenti elettronici","consumi",False),
 (r"^Overseas merchandise trade:","Bilancia commerciale","crescita",False),
 (r"^Gross domestic product:","PIL reale","crescita",True),
 (r"^Retail trade survey:","Vendite al dettaglio","consumi",True),
 (r"^Business price indexes:","Prezzi alla produzione e delle imprese","inflazione",False),
 (r"^Balance of payments and international investment position:","Bilancia dei pagamenti","crescita",False)],
 "cal_auto_statcan":[
 (r"^Gross domestic product by industry","PIL mensile reale","crescita",True),
 (r"^Payroll employment, earnings and hours","Occupazione dipendente, salari e ore lavorate","lavoro",False),
 (r"^Labour Force Survey","Occupazione e disoccupazione","lavoro",True),
 (r"^Consumer Price Index","CPI · inflazione al consumo","inflazione",True),
 (r"^Retail trade","Vendite al dettaglio","crescita",False),
 (r"^Canadian international merchandise trade","Bilancia commerciale","crescita",False),
 (r"^Monthly Survey of Manufacturing: Advance indicator","Indicatore anticipato manifattura","crescita",False),
 (r"^New Housing Price Index","Prezzi nuove abitazioni","inflazione",False)]
}
def clean(s):return " ".join(s.replace("\ufeff","").split())
def soup(raw):
    from bs4 import BeautifulSoup
    return BeautifulSoup(raw,"html.parser")
def choose(key,title):
    title=clean(title)
    if key=="cal_auto_ons" and re.search(r"time\s*series",title,re.I):return None
    for pattern,label,cat,priority in RULES[key]:
        if re.search(pattern,title,re.I):
            if key=="cal_auto_boj" and label.startswith("Verbali") and "October" not in title:label="Verbali BoJ"
            return label,cat,priority
    return None
def make(key,title,day,clock=None,zone=None,period="Periodo da verificare",expected=False):
    selected=choose(key,title)
    if not selected:return None
    label,cat,priority=selected
    if clock is not None:
        local=dt.datetime.combine(day,clock,tzinfo=ZoneInfo(zone)).astimezone(ROME)
        day=local.date();time=local.strftime("%H:%M")
    else:time="Da definire"
    status=("Data prevista dalla fonte ufficiale" if expected else "Data da calendario ufficiale")+("; orario da definire" if clock is None else "; ora di Roma")+"; consenso non verificato"
    return {"family":label,"row":[day.isoformat(),time,CONFIG[key][2],label,period,key,priority,None,None,None,cat,"",status]}
def parse_ics(raw,key):
    s=re.sub(r"\r?\n[ \t]","",raw.decode("utf-8-sig"))
    if "BEGIN:VCALENDAR" not in s or "END:VCALENDAR" not in s:raise ValueError("Invalid calendar")
    rows=[]
    for block in re.findall(r"BEGIN:VEVENT\r?\n(.*?)\r?\nEND:VEVENT",s,re.S):
        p=dict(line.split(":",1) for line in block.splitlines() if ":" in line)
        title=p.get("SUMMARY","").replace("\\,",",").replace("\\;",";")
        if not choose(key,title):continue
        status=p.get("STATUS","").lower()
        if status=="cancelled":continue
        if key=="cal_auto_ons" and status!="confirmed":continue
        times=[(k,v) for k,v in p.items() if k.split(";")[0]=="DTSTART"]
        if len(times)!=1:raise ValueError("Missing or repeated DTSTART")
        k,v=times[0]
        if v.endswith("Z"):
            d=dt.datetime.strptime(v,"%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc).astimezone(ROME)
            row=make(key,title,d.date(),d.time(),"Europe/Rome")
        elif re.fullmatch(r"\d{8}",v) and "VALUE=DATE" in k:
            row=make(key,title,dt.datetime.strptime(v,"%Y%m%d").date())
        elif "TZID=Europe/Luxembourg" in k or "TZID=Europe/Brussels" in k:
            d=dt.datetime.strptime(v,"%Y%m%dT%H%M%S")
            row=make(key,title,d.date(),d.time(),"Europe/Luxembourg")
        elif key=="cal_auto_statsnz" and k=="DTSTART;TZID=Pacific/Auckland":
            d=dt.datetime.strptime(v,"%Y%m%dT%H%M%S")
            months=dict(zip(("January","February","March","April","May","June","July","August","September","October","November","December"),("gennaio","febbraio","marzo","aprile","maggio","giugno","luglio","agosto","settembre","ottobre","novembre","dicembre")))
            period=title.split(":",1)[1].strip()
            m=re.fullmatch(r"([A-Za-z]+) (\d{4})( quarter)?",period)
            if m and m.group(1) in months:
                period=("Trimestre concluso a " if m.group(3) else "")+months[m.group(1)]+" "+m.group(2)
            else:period="Periodo da verificare"
            row=make(key,title,d.date(),d.time(),"Pacific/Auckland",period=period)
        else:raise ValueError("Unverified DTSTART "+k+" "+v)
        rows.append(row)
    return rows
def parse_rba(raw,key):
    rows=[];headers=None;found=set()
    for tr in soup(raw).find_all("tr"):
        cells=[clean(c.get_text(" ",strip=True)) for c in tr.find_all(["td","th"],recursive=False)]
        if cells[:3]==["Release","Frequency","Time"]:
            headers=[dt.datetime.strptime(c,"%b %Y").date() for c in cells[3:]];continue
        if not headers or len(cells)!=len(headers)+3 or not choose(key,cells[0]):continue
        found.add(cells[0])
        clock=dt.datetime.strptime(cells[2],"%I.%M %p").time()
        for d,c in zip(headers,cells[3:]):
            if c in ("Released","–","-","—") or re.match(r"^[–—-] ",c):continue
            if not re.fullmatch(r"\d{1,2}",c):raise ValueError("Unknown RBA date")
            rows.append(make(key,cells[0],d.replace(day=int(c)),clock,"Australia/Sydney",expected=True))
    if not headers or len(found)<4:raise ValueError("RBA table shape")
    return rows
def parse_boj(raw,key):
    doc=soup(raw);text=clean(doc.get_text(" ",strip=True))
    m=re.search(r"last update: ([A-Za-z]+ \d{1,2}, \d{4})",text)
    if not m:raise ValueError("BoJ source date")
    asof=dt.datetime.strptime(m.group(1),"%B %d, %Y").date()
    current=None;year=asof.year;month=asof.month;rows=[]
    table=next((t for t in doc.find_all("table") if ["Date","Time","Title"]==[clean(x.get_text(" ",strip=True)) for x in t.find_all("tr")[0].find_all(["th","td"])]),None)
    if not table:raise ValueError("BoJ table missing")
    for tr in table.find_all("tr")[1:]:
        c=[clean(x.get_text(" ",strip=True)) for x in tr.find_all("td",recursive=False)]
        if len(c)!=3:raise ValueError("BoJ row shape")
        if c[0]:
            m=re.fullmatch(r"([A-Za-z]+)\.?(?:\s+)(\d{1,2})",c[0])
            if m:
                nm=dt.datetime.strptime(m.group(1)[:3],"%b").month
                if nm<month:year+=1
                month=nm;day=int(m.group(2))
            else:day=int(c[0])
            current=dt.date(year,month,day)
        if current is None:raise ValueError("No BoJ date")
        if not choose(key,c[2]):continue
        clock=dt.datetime.strptime(c[1],"%H:%M").time() if re.fullmatch(r"\d{1,2}:\d{2}",c[1]) else None
        rows.append(make(key,c[2],current,clock,"Asia/Tokyo",expected=True))
    return rows
def parse_snb(raw,key):
    rows=[]
    for a in soup(raw).select('a[href*="/public/ical/event/en/"]'):
        text=clean(a.get_text(" ",strip=True))
        m=re.fullmatch(r"(\d{2}\.\d{2}\.\d{4}) (\d{2}:\d{2}) (.+)",text)
        if not m:raise ValueError("SNB event date unrecognized")
        day=dt.datetime.strptime(m.group(1),"%d.%m.%Y").date();clock=dt.datetime.strptime(m.group(2),"%H:%M").time()
        row=make(key,m.group(3),day,clock,"Europe/Zurich")
        if row:rows.append(row)
    return rows
def parse_statcan(raw,key):
    doc=soup(raw);text=clean(doc.get_text(" ",strip=True))
    span=re.search(r"([A-Za-z]+ \d{1,2}, \d{4}) to ([A-Za-z]+ \d{1,2}, \d{4})",text)
    if not span or "8:30 a.m. Eastern" not in text:raise ValueError("StatCan dates or time absent")
    first,last=[dt.datetime.strptime(x,"%B %d, %Y").date() for x in span.groups()]
    rows=[]
    for h in doc.select("div.calendar h3.hd1"):
        month,day=clean(h.get_text()).split()
        month=dt.datetime.strptime(month,"%B").month
        d=dt.date(first.year if month>=first.month else first.year+1,month,int(day))
        if not first<=d<=last:raise ValueError("StatCan date outside stated interval")
        ol=h.find_next_sibling("ol")
        if ol is None:raise ValueError("StatCan releases missing")
        for t in ol.select(".rtitle"):
            title=clean(t.get_text(" ",strip=True))
            row=make(key,title,d,dt.time(8,30),"America/Toronto",expected=True)
            if row:rows.append(row)
    return rows
PARSERS={"cal_auto_ons":parse_ics,"cal_auto_eurostat":parse_ics,"cal_auto_rba":parse_rba,"cal_auto_boj":parse_boj,"cal_auto_snb":parse_snb,"cal_auto_statcan":parse_statcan,"cal_auto_statsnz":parse_ics}
def collect_additional(today,end,download,previous):
    def one(key):
        try:
            raw=download(CONFIG[key][1]); rows=PARSERS[key](raw,key)
            if not rows:raise ValueError("No selected events parsed")
            if not any(r["row"][0]>=today for r in rows):raise ValueError("No future selected events")
            new=[r for r in rows if today<=r["row"][0]<=end]
            past=[r for r in previous.get(key,{}).get("events",[]) if r["row"][0]<today]
            new=sorted({(r["family"],r["row"][0],r["row"][1]):r for r in new}.values(),key=lambda r:(r["row"][0],r["row"][1],r["family"]))
            value={"checked":today,"end":max((r["row"][0] for r in new),default=today),"sha256":hashlib.sha256(raw).hexdigest(),"events":past+new}
            print("G8_SOURCE_OK",key,len(new),value["end"],[(r["row"][0],r["row"][1],r["family"]) for r in new])
            return key,value,None
        except Exception as e:
            print("G8_SOURCE_FAILED",key,type(e).__name__,str(e))
            return key,previous.get(key),type(e).__name__+": "+str(e)[:200]
    with ThreadPoolExecutor(max_workers=7) as pool:results=list(pool.map(one,CONFIG))
    return {k:v for k,v,e in results if v is not None},{k:e for k,v,e in results if e}
def apply_additional(out,receipt):
    additional=receipt.get("additional",{})
    if not additional:return out
    events,raw=get(out,KEYS[0]);coverage,craw=get(out,KEYS[1]);sources,sraw=get(out,KEYS[2])
    if set(additional)-set(CONFIG):raise ValueError("Uncertified source")
    seen={(r[0],r[2],r[3]):r for r in events}
    report=[]
    for key,value in additional.items():
        name,url,currency=CONFIG[key]
        if not re.fullmatch(r"[a-f0-9]{64}",value["sha256"]) or not START<=value["checked"]<=receipt["checked"] or not value["checked"]<=value["end"]<=receipt["end"]:raise ValueError("Invalid source receipt")
        if key in sources:raise ValueError("Source collision")
        sources[key]=[name,url]
        for item in value["events"]:
            r=item["row"]
            if len(r)!=13 or r[2]!=currency or r[3]!=item["family"] or r[5]!=key or r[7:10]!=[None,None,None] or not START<=r[0]<=value["end"] or not (r[1]=="Da definire" or re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",r[1])):raise ValueError("Invalid G8 row")
            identity=(r[0],r[2],r[3])
            if identity in seen:
                # The reviewed event retains its text, priority and reference period.
                # If both times are known, refuse silent disagreement.
                old=seen[identity]
                if old[1]!=r[1] and "Da definire" not in (old[1],r[1]):raise ValueError("Conflicting official date/time "+str(identity))
                continue
            events.append(r);seen[identity]=r
        report.append(name+" "+value["checked"]+" (ultima data selezionata "+value["end"]+")")
    failures=receipt.get("additional_errors",{})
    coverage={**coverage,"end":max([coverage["end"]]+[v["end"] for v in additional.values()]),
              "quality":coverage["quality"]+" Integrazioni selettive: "+", ".join(report)+". Non equivalgono a copertura integrale delle economie G8. "+("Fonti non aggiornate in questo ciclo: "+", ".join(CONFIG[k][0] for k in failures)+"." if failures else "")}
    for name,before,value in zip(KEYS,(raw,craw,sraw),(sorted(events,key=lambda r:(r[0],r[1],r[2])),coverage,sources)):
        marker=("const "+name+"=").encode();out=out.replace(marker+before,marker+encode(value),1)
    return out
