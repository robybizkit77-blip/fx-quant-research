"""Stats NZ quarterly real GDP. Require unchanged full published history."""
import urllib.request,calendar,copy,csv,io,html,re,urllib.error
from urllib.parse import urljoin,urlsplit
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_reviewed_dec18_vintages_v1 import approved,preserve
from validation.visual28_eurostat_direct_bulk_v1 import history
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_statsnz_cpi_v1 import quarter_add

def acquire(cutoff):
    now=f"{cutoff.year}-Q{(cutoff.month-1)//3+1}"
    for offset in (1,2):
        t=quarter_add(now,-offset)
        slug=f"gross-domestic-product-{calendar.month_name[int(t[-1])*3].lower()}-{t[:4]}-quarter"
        page="https://www.stats.govt.nz/information-releases/"+slug+"/"
        try:raw,_=get(page)
        except urllib.error.HTTPError as e:
            if e.code==404:continue
            raise
        body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
        urls={urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.rsplit("/",1)[-1]==slug+".csv"}
        need(len(urls)==1,"Stats NZ GDP attachment")
        url=urls.pop()
        need(url.startswith("https://www.stats.govt.nz/assets/Uploads/Gross-domestic-product/"),"Stats NZ host")
        with urllib.request.urlopen(url,timeout=60) as res:
            b=res.read(80_000_001)
            need(res.url==url and res.status==200 and len(b)<=80_000_000,"GDP response")
        levels={};direct={}
        for row in csv.reader(io.TextIOWrapper(io.BytesIO(b),encoding="latin1")):
            if not row or row[0] not in ("SNEQ.SG01RSC00B01","SNEQ.SG01RSC01B01AC"):continue
            if row[1]<"2015.03":continue
            need(re.fullmatch(r"\d{4}\.(03|06|09|12)",row[1]),"period")
            k=row[1][:4]+"-Q"+str(int(row[1][-2:])//3)
            pct=row[0].endswith("AC")
            a=direct if pct else levels
            need(row[4:6]==(["Percent","0"] if pct else ["Dollars","6"]) and row[7]=="Series, GDP(P), Chain volume, Seasonally adjusted, Total"+(", Percentage change" if pct else "") and row[8]=="Gross Domestic Product - production measure" and (not pct or row[9]=="Percentage change from same period previous year"),"GDP identity")
            need(k not in a,"duplicate quarter")
            a[k]=row[2]
        return dict(url=url,sha=sha(b),direct=direct,levels=levels,last=t)
    raise ValueError("GDP release unavailable")

def growth_matches_published_precision(y,level,base):
    """Check the official one-decimal growth against the displayed levels.
    Chain-volume levels are published in million-dollar units; an integer
    display can conceal sub-million precision. Do not modify the official
    growth series, infer extra precision, or waive whole-history checks.
    """
    now,prior=Decimal(level),Decimal(base)
    quantum=Decimal("0.1")
    if not all(x.is_finite() for x in (y,now,prior)) or min(now,prior)<=0 or y!=y.quantize(quantum):
        return False
    if y==((now/prior-1)*100).quantize(quantum,rounding=ROUND_HALF_UP):
        return True
    # Bound uncertainty to half the least displayed unit, capped at half
    # a million dollars. Apply only to the independently published growth.
    hn=min(Decimal("0.5"),Decimal(1).scaleb(now.as_tuple().exponent)/2)
    hp=min(Decimal("0.5"),Decimal(1).scaleb(prior.as_tuple().exponent)/2)
    if prior<=hp or now<=hn:return False
    low=((now-hn)/(prior+hp)-1)*100
    high=((now+hn)/(prior-hp)-1)*100
    return low.quantize(quantum,rounding=ROUND_HALF_UP)<=y<=high.quantize(quantum,rounding=ROUND_HALF_UP)

def promote(data,current,receipt,linked):
    try:
        ev=receipt["statsnz_gdp_v1"]
        x=current["macro"]["NZD"][0]
        need(("NZD",0) not in linked and data["macro"]["NZD"][0]==x and x["engine_series_id"]=="NZ_REAL_GDP_Q_history_value" and x["label"]=="PIL reale YoY" and x["unit"]=="percent y/y" and x["frequency"]=="quarterly","GDP site identity")
        need(ev["url"].startswith("https://www.stats.govt.nz/assets/Uploads/Gross-domestic-product/") and re.fullmatch("[0-9a-f]{64}",ev["sha"]),"GDP evidence")
        z=ev["direct"];v=ev["levels"]
        dates=[];values=[]
        for i,k in enumerate(sorted(t for t in z if t>="2016-Q1")):
            need(k==quarter_add("2016-Q1",i),"GDP gap")
            y=Decimal(z[k])
            need(growth_matches_published_precision(y,v[k],v[quarter_add(k,-4)]),"GDP invalid growth")
            dates.append(k[:4]+"-"+str(int(k[-1])*3).zfill(2)+"-01");values.append(float(y))
        n=x["observation_count"]
        need(len(dates)>=n>=42 and max(z)==max(v)==ev["last"] and x["dates"]==dates[:n] and x["last_date"]==dates[n-1],"GDP period history change")
        old=history(x,"Q");source={k:Decimal(q) for k,q in z.items() if k>=min(old)}
        delta=[k for k in old if old[k]!=source[k]]
        if delta:approved("statsnz_gdp:0",old,source,{"sha":ev["sha"]})
        else:need(x["values"]==values[:n] and x["last_value"]==values[n-1],"GDP history change")
        added=len(dates)-n
        rows=[]
        if added or delta:
            a=copy.deepcopy(x)
            a["dates"].extend(dates[n:]);a["values"]=values
            a.update(last_date=dates[-1],last_value=values[-1],observation_count=len(dates),staging_update_receipt=dict(status="STATSNZ_GDP_VERIFIED",source_url=ev["url"],source_sha256=ev["sha"],prior_receipt=x.get("staging_update_receipt"),added=added,first_release_PIT_certified=False))
            if delta:a["staging_update_receipt"].update(preserve(x),revised=len(delta))
            need(history(a,"Q")==source,"GDP exact roundtrip")
            rows.append(dict(currency="NZD",site_index=0,label=x["label"],state="REVISED" if delta else "APPENDED",reason="STATSNZ_GDP_VERIFIED",added=added,revised=len(delta)))
            data["macro"]["NZD"][0]=a
        return rows,dict(verified=1,added=added,rows=[dict(currency="NZD",site_index=0,status="VERIFIED",added=added,overlap=n,latest=dates[-1],source=ev["url"],sha=ev["sha"])])
    except Exception as e:
        return [],dict(verified=0,added=0,rows=[dict(currency="NZD",site_index=0,status="BLOCKED_REVIEW",reason=str(e)[:200],added=0)])
