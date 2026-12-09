"""Explicit, manually reviewed metadata contracts from direct FRED receipt 48079107758.
Every row binds currency, site index, code, exact economic label and unit to
publisher title, unit, adjustment and frequency. No generic publisher waiver.
Historical reconciliation remains a separate mandatory gate.
"""
from validation.visual28_guarded_append_v1 import need
from urllib.parse import urlparse
from validation.visual28_source_catalog_v1 import exact_fred_id
PINS=[
    ["USD",66,"RRPONTSYD","Fed · Overnight Reverse Repo","Billions of U.S. Dollars","daily","Overnight Reverse Repurchase Agreements: Treasury Securities Sold by the Federal Reserve in the Temporary Open Market Operations","Federal Reserve Bank of New York","Billions of US Dollars","Not Seasonally Adjusted","Daily",3381],
    ["USD",43,"CIVPART","Tasso di partecipazione al lavoro","Percent, SA","monthly","Labor Force Participation Rate","U.S. Bureau of Labor Statistics","Percent","Seasonally Adjusted","Monthly",946],
    ["USD",44,"LRAC64TTUSQ156S","Partecipazione al lavoro · 15–64 anni","%, SA","quarterly","Infra-Annual Labor Statistics: Labor Force Participation Rate Total: From 15 to 64 Years for United States","Organization for Economic Co-operation and Development","Percent","Seasonally Adjusted","Quarterly",87],
    ["USD",56,"ECIWAG","ECI · salari settore privato","Index Dec 2005=100, SA","quarterly","Employment Cost Index: Wages and Salaries: Private Industry Workers","U.S. Bureau of Labor Statistics","Index Dec 2005=100","Seasonally Adjusted","Quarterly",103],
    ["USD",57,"TDSP","Servizio del debito famiglie · totale","Percent of disposable personal income, SA","quarterly","Household Debt Service Payments as a Percent of Disposable Personal Income","Board of Governors of the Federal Reserve System (US)","Percent","Seasonally Adjusted","Quarterly",86],
    ["USD",58,"MDSP","Servizio del debito famiglie · mutui","Percent of disposable personal income, SA","quarterly","Mortgage Debt Service Payments as a Percent of Disposable Personal Income","Board of Governors of the Federal Reserve System (US)","Percent","Seasonally Adjusted","Quarterly",86],
    ["USD",59,"CDSP","Servizio del debito famiglie · credito al consumo","Percent of disposable personal income, SA","quarterly","Consumer Debt Service Payments as a Percent of Disposable Personal Income","Board of Governors of the Federal Reserve System (US)","Percent","Seasonally Adjusted","Quarterly",86],
    ["USD",60,"DRCCLACBS","Insolvenze · carte di credito","Percent, SA","quarterly","Delinquency Rate on Credit Card Loans, All Commercial Banks","Board of Governors of the Federal Reserve System (US)","Percent","Seasonally Adjusted","Quarterly, End of Period",143],
    ["USD",61,"DRCLACBS","Insolvenze · prestiti al consumo","Percent, SA","quarterly","Delinquency Rate on Consumer Loans, All Commercial Banks","Board of Governors of the Federal Reserve System (US)","Percent","Seasonally Adjusted","Quarterly, End of Period",159],
    ["USD",62,"AWHAETP","Ore settimanali medie · settore privato","Hours, SA","monthly","Average Weekly Hours of All Employees, Total Private","U.S. Bureau of Labor Statistics","Hours","Seasonally Adjusted","Monthly",249],
    ["USD",67,"PNFIC1","Investimenti fissi privati reali · non residenziali","Billions of Chained 2017 Dollars, SAAR","quarterly","Real Private Nonresidential Fixed Investment","U.S. Bureau of Economic Analysis","Billions of Chained 2017 Dollars","Seasonally Adjusted Annual Rate","Quarterly",79],
    ["USD",68,"PRFIC1","Investimenti fissi privati reali · residenziali","Billions of Chained 2017 Dollars, SAAR","quarterly","Real Private Residential Fixed Investment","U.S. Bureau of Economic Analysis","Billions of Chained 2017 Dollars","Seasonally Adjusted Annual Rate","Quarterly",79],
    ["USD",69,"JTSJOR","JOLTS — tasso posti vacanti","Rate, seasonally adjusted","monthly","Job Openings: Total Nonfarm","U.S. Bureau of Labor Statistics","Rate","Seasonally Adjusted","Monthly",311],
    ["USD",70,"JTSLDR","JOLTS — tasso licenziamenti","Rate, seasonally adjusted","monthly","Layoffs and Discharges: Total Nonfarm","U.S. Bureau of Labor Statistics","Rate","Seasonally Adjusted","Monthly",311],
    ["USD",72,"MSACSR","Nuove abitazioni · mesi di offerta","Months of Supply, SA","monthly","Monthly Supply of New Houses in the United States","U.S. Census Bureau, U.S. Department of Housing and Urban Development","Months' Supply","Seasonally Adjusted","Monthly",766],
    ["USD",73,"HPIPONM226S","Prezzi abitazioni · FHFA purchase-only","Index Jan 1991=100, SA","monthly","Purchase Only House Price Index for the United States","U.S. Federal Housing Finance Agency","Index Jan 1991=100","Seasonally Adjusted","Monthly",429],
    ["USD",74,"DRTSCIS","SLOOS — standard credito piccole imprese","Net percent, NSA","quarterly","Net Percentage of Domestic Banks Tightening Standards for Commercial and Industrial Loans to Small Firms","Board of Governors of the Federal Reserve System (US)","Percent","Not Seasonally Adjusted","Quarterly",147],
    ["USD",75,"DRTSCLCC","SLOOS — standard carte di credito","Net percent, NSA","quarterly","Net Percentage of Domestic Banks Tightening Standards for Credit Card Loans","Board of Governors of the Federal Reserve System (US)","Percent","Not Seasonally Adjusted","Quarterly",124],
    ["USD",76,"DRSDCILM","SLOOS — domanda credito grandi e medie imprese","Net percent, NSA","quarterly","Net Percentage of Domestic Banks Reporting Stronger Demand for Commercial and Industrial Loans From Large and Middle-Market Firms","Board of Governors of the Federal Reserve System (US)","Percent","Not Seasonally Adjusted","Quarterly",141],
    ["USD",77,"DRSDCIS","SLOOS — domanda credito piccole imprese","Net percent, NSA","quarterly","Net Percentage of Domestic Banks Reporting Stronger Demand for Commercial and Industrial Loans From Small Firms","Board of Governors of the Federal Reserve System (US)","Percent","Not Seasonally Adjusted","Quarterly",141],
    ["USD",78,"U6RATE","Sottoccupazione · U6","Percent, SA","monthly","Total Unemployed, Plus All Persons Marginally Attached to the Labor Force, Plus Total Employed Part Time for Economic Reasons, as a Percent of the Civilian Labor Force Plus All Persons Marginally Attached to the Labor Force (U-6)","U.S. Bureau of Labor Statistics","Percent","Seasonally Adjusted","Monthly",394],
    ["GBP",34,"LRAC64TTGBQ156S","Partecipazione al lavoro · 15–64 anni","%, SA","quarterly","Infra-Annual Labor Statistics: Labor Force Participation Rate Total: From 15 to 64 Years for United Kingdom","Organization for Economic Co-operation and Development","Percent","Seasonally Adjusted","Quarterly",86],
    ["GBP",37,"PRCNTO01GBQ657S","Produzione costruzioni · crescita trimestrale","% QoQ","quarterly","Production: Construction: Total for United Kingdom","Organization for Economic Co-operation and Development","Growth rate previous period","Seasonally Adjusted","Quarterly",65],
    ["JPY",35,"LRAC64TTJPQ156S","Partecipazione al lavoro · 15–64 anni","%, SA","quarterly","Infra-Annual Labor Statistics: Labor Force Participation Rate Total: From 15 to 64 Years for Japan","Organization for Economic Co-operation and Development","Percent","Seasonally Adjusted","Quarterly",87],
    ["CHF",29,"LRAC64TTCHQ156S","Partecipazione al lavoro · 15–64 anni","%, SA","quarterly","Infra-Annual Labor Statistics: Labor Force Participation Rate Total: From 15 to 64 Years for Switzerland","Organization for Economic Co-operation and Development","Percent","Seasonally Adjusted","Quarterly",66],
    ["CHF",40,"BCOBLV02CHM460S","Ordini correnti costruzioni · survey OCSE (proxy edilizia)","Saldo %, SA","monthly","Business Tendency Surveys: Order Books: Economic Activity: Construction: Current for Switzerland","Organization for Economic Co-operation and Development","Percentage balance","Seasonally Adjusted","Monthly",384],
    ["CHF",41,"CHEBSEMFT02STSAM","Occupazione attesa manifattura · survey OCSE (proxy)","Saldo %, SA","monthly","Business Tendency Surveys: Employment: Economic Activity: Manufacturing: Future Tendency for Switzerland","Organization for Economic Co-operation and Development","Percentage balance","Seasonally Adjusted","Monthly",93],
    ["CHF",44,"CSINFT02CHQ460S","Famiglie · attese qualitative sui prezzi OCSE (proxy)","Saldo %, SA","quarterly","Consumer Opinion Surveys: Consumer Prices: Future Tendency for Switzerland","Organization for Economic Co-operation and Development","Percentage balance","Seasonally Adjusted","Quarterly",31],
    ["CAD",32,"LRAC64TTCAQ156S","Partecipazione al lavoro · 15–64 anni","%, SA","quarterly","Infra-Annual Labor Statistics: Labor Force Participation Rate Total: From 15 to 64 Years for Canada","Organization for Economic Co-operation and Development","Percent","Seasonally Adjusted","Quarterly",87],
    ["CAD",33,"LCEAMN01CAQ659S","Salari orari manifatturieri · crescita annua","% YoY","quarterly","Labor Compensation: Earnings: Manufacturing: Hourly for Canada","Organization for Economic Co-operation and Development","Growth rate same period previous year","Seasonally Adjusted","Quarterly",86],
    ["CAD",35,"ODCNPI03CAQ659S","Permessi residenziali · crescita annua OCSE","% YoY","quarterly","Orders: Construction: Permits Issued: Dwellings and Residential Buildings for Canada","Organization for Economic Co-operation and Development","Growth rate same period previous year","Seasonally Adjusted","Quarterly",86],
    ["AUD",29,"LRAC64TTAUQ156S","Partecipazione al lavoro · 15–64 anni","%, SA","quarterly","Infra-Annual Labor Statistics: Labor Force Participation Rate Total: From 15 to 64 Years for Australia","Organization for Economic Co-operation and Development","Percent","Seasonally Adjusted","Quarterly",87],
    ["NZD",31,"NAEXKP01NZQ657S","PIL reale · crescita trimestrale","% QoQ SA","quarterly","National Accounts: GDP by Expenditure: Constant Prices: Gross Domestic Product: Total for New Zealand","Organization for Economic Co-operation and Development","Growth rate previous period","Seasonally Adjusted","Quarterly",86],
    ["NZD",37,"NAEXKP02NZQ657S","Consumi privati reali · crescita trimestrale (conti nazionali)","% QoQ, SA","quarterly","National Accounts: GDP by Expenditure: Constant Prices: Private Final Consumption Expenditure for New Zealand","Organization for Economic Co-operation and Development","Growth rate previous period","Seasonally Adjusted","Quarterly",86],
    ["NZD",38,"LRAC64TTNZQ156S","Partecipazione al lavoro · 15–64 anni","%, SA","quarterly","Infra-Annual Labor Statistics: Labor Force Participation Rate Total: From 15 to 64 Years for New Zealand","Organization for Economic Co-operation and Development","Percent","Seasonally Adjusted","Quarterly",87],
    ["NZD",41,"ODCNPI03NZQ657S","Permessi residenziali · crescita trimestrale OCSE","% QoQ","quarterly","Orders: Construction: Permits Issued: Dwellings and Residential Buildings for New Zealand","Organization for Economic Co-operation and Development","Growth rate previous period","Seasonally Adjusted","Quarterly",85],
    ["USD",63,"T5YIE","Breakeven 5Y","Percent","daily","5-Year Breakeven Inflation Rate","Federal Reserve Bank of St. Louis","Percent","Not Seasonally Adjusted","Daily",5985],
    ["USD",64,"T5YIFR","Inflazione attesa di mercato 5Y5Y","Percent","daily","5-Year, 5-Year Forward Inflation Expectation Rate","Federal Reserve Bank of St. Louis","Percent","Not Seasonally Adjusted","Daily",5985],
    ["USD",65,"WDTGAL","Treasury General Account · TGA","Millions of U.S. Dollars","weekly","Liabilities and Capital: Liabilities: Deposits with F.R. Banks, Other Than Reserve Balances: U.S. Treasury, General Account: Wednesday Level","Board of Governors of the Federal Reserve System (US)","Millions of U.S. Dollars","Not Seasonally Adjusted","Weekly, As of Wednesday",1251]
]
CONTRACTS={(p[0],p[1],p[2]):p[3:] for p in PINS}
def reviewed(s,c,i,code,meta,overlap):
    key=(c,i,code)
    if key not in CONTRACTS:return False
    label,unit,f,title,publisher,live_unit,sa,live_f,min_overlap=CONTRACTS[key]
    need(not s.get("engine_series_id") and exact_fred_id(s,urlparse(s["source_url"]))==code and s.get("fred_series_id") in (None,"",code),"reviewed FRED identity")
    need((s["label"],s["unit"],s["frequency"])==(label,unit,f),"reviewed FRED site definition changed")
    need((meta["Series ID"],meta["Title"],meta["Source"],meta["Units"],meta["Seasonal Adjustment"],meta["Frequency"])==(code,title,publisher,live_unit,sa,live_f),"reviewed FRED publisher definition changed")
    need(overlap>=min_overlap,"reviewed FRED historical coverage shrank")
    route=s.get("external_sync_route") or {}
    need(route.get("series_code") in (None,"",code),"conflicting prior series code")
    need(route.get("transform") in (None,"","identity","identity candidate"),"nonidentity prior transform")
    return True
def selftest():
    from copy import deepcopy
    p=PINS[0];c,i,code,label,unit,f,title,publisher,live_unit,sa,live_f,n=p
    s={"label":label,"unit":unit,"frequency":f,"source_url":"https://fred.stlouisfed.org/series/"+code}
    m=dict(zip(("Series ID","Title","Source","Units","Seasonal Adjustment","Frequency"),(code,title,publisher,live_unit,sa,live_f)))
    need(len(CONTRACTS)==len(PINS)==39 and reviewed(s,c,i,code,m,n),"reviewed FRED contract inventory")
    for field in ("Title","Source","Units","Seasonal Adjustment","Frequency"):
        x=deepcopy(m);x[field]+=" changed"
        try:reviewed(s,c,i,code,x,n)
        except ValueError:pass
        else:raise AssertionError("changed metadata accepted "+field)
    for field in ("label","unit","frequency"):
        x=deepcopy(s);x[field]+=" changed"
        try:reviewed(x,c,i,code,m,n)
        except ValueError:pass
        else:raise AssertionError("changed site metadata accepted "+field)
    try:reviewed(s,c,i,code,m,n-1)
    except ValueError:pass
    else:raise AssertionError("reduced overlap accepted")
    need(not reviewed(s,c,i+1,code,m,n),"wrong row admitted")
    from datetime import date
    from validation.visual28_fred_direct_bulk_v1 import observed_by
    for p in PINS:
        c,i,code,label,unit,f,title,publisher,live_unit,sa,live_f,n=p
        if code not in {"DRTSCIS","DRTSCLCC","DRSDCILM","DRSDCIS"}:continue
        row={"label":label,"unit":unit,"frequency":f,"source_url":"https://fred.stlouisfed.org/series/"+code,"observation_count":n}
        md=dict(zip(("Series ID","Title","Source","Units","Seasonal Adjustment","Frequency"),(code,title,publisher,live_unit,sa,live_f)))
        md["Last Updated"]="Nov 9, 2026 2:00 PM CST"
        cutoff=date(2026,12,9)
        need(observed_by(row,c,i,code,md,"2026-10-01",cutoff),"published within-quarter survey")
        need(not observed_by(row,c,i,code,md,"2027-01-01",cutoff),"future survey admitted")
        need(not observed_by(row,c,i,code,md,"2026-10-01",date(2026,11,8)),"post-cutoff survey admitted")
        need(not observed_by(row,c,i+100,code,md,"2026-10-01",cutoff),"non-pinned quarterly aggregate admitted")
        md["Last Updated"]="2026-11-02 1:02 PM CST"
        need(observed_by(row,c,i,code,md,"2026-10-01",cutoff),"ISO date format of FRED data tables")
        need(not observed_by(row,c,i,code,md,"2027-01-01",cutoff),"future survey with ISO date admitted")
        md["Last Updated"]="invalid"
        need(not observed_by(row,c,i,code,md,"2026-10-01",cutoff),"missing update date accepted")
    print("VISUAL28_FRED_METADATA_SELFTEST=PASS",flush=True)
