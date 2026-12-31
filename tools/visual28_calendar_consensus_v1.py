"""Calendar consensus enrichment: English event names + secondary-feed consensus.

Decision Roberto 30/12/2026: event names in English (official/feed naming),
consensus extracted from the weekly FairEconomy feed only where a forecast
exists, secondary source and as-of declared in page, N.V. elsewhere.
Build never fetches: values come from the dated receipt
visual28_calendar_consensus_v1.json, refreshed by the afternoon acquisition.
"""
import json
from pathlib import Path
from tools.visual28_calendar_review_v1 import get, encode, KEYS

TITLES = {
 "Verbali FOMC": [
  "FOMC Meeting Minutes",
  "fomc_minutes"
 ],
 "Richieste iniziali di sussidio": [
  "Unemployment Claims",
  "us_claims"
 ],
 "Riserve internazionali e liquidità FX": [
  "Foreign Reserves",
  "fx_reserves"
 ],
 "Base monetaria": [
  "Monetary Base y/y",
  "boj_monetary_base"
 ],
 "CPI · inflazione al consumo": [
  "CPI y/y",
  "cpi"
 ],
 "ISM manifatturiero": [
  "ISM Manufacturing PMI",
  "ism_manufacturing"
 ],
 "Output gap e crescita potenziale BoJ": [
  "BoJ Output Gap",
  "boj_output_gap"
 ],
 "CPI · stima flash area euro": [
  "Flash CPI y/y",
  "euro_flash_cpi"
 ],
 "Riserve ufficiali RBA": [
  "RBA Official Reserve Assets",
  "rba_reserves"
 ],
 "Sintesi della discussione di politica monetaria SNB": [
  "SNB Monetary Policy Assessment",
  "snb_assessment"
 ],
 "Bilancia commerciale": [
  "Trade Balance",
  "trade_balance"
 ],
 "Bilancia commerciale merci": [
  "Merchandise Trade Balance",
  "trade_balance"
 ],
 "Disoccupazione": [
  "Unemployment Rate",
  "unemployment"
 ],
 "PPI · prezzi alla produzione": [
  "PPI m/m",
  "ppi"
 ],
 "Prezzi alla produzione": [
  "PPI y/y",
  "ppi"
 ],
 "Vendite al dettaglio": [
  "Retail Sales m/m",
  "retail_sales"
 ],
 "Indice attività dei consumi": [
  "Consumption Activity Index",
  "boj_consumption"
 ],
 "Indice attività dei consumi BoJ": [
  "Consumption Activity Index",
  "boj_consumption"
 ],
 "Credito al consumo": [
  "Consumer Credit m/m",
  "consumer_credit"
 ],
 "Decisione RBA": [
  "RBA Rate Statement",
  "cb_decision"
 ],
 "Produttività e costo del lavoro · revisione": [
  "Revised Nonfarm Productivity q/q",
  "productivity"
 ],
 "Decisione RBNZ e proiezioni": [
  "RBNZ Rate Statement",
  "cb_decision"
 ],
 "Decisione Bank of Canada": [
  "BoC Rate Statement",
  "cb_decision"
 ],
 "Decisione Fed e proiezioni": [
  "FOMC Statement",
  "cb_decision"
 ],
 "Conferenza stampa Fed": [
  "FOMC Press Conference",
  "cb_presser"
 ],
 "Decisione SNB": [
  "SNB Policy Rate",
  "cb_decision"
 ],
 "PIL mensile": [
  "GDP m/m",
  "gdp"
 ],
 "PIL mensile reale": [
  "GDP m/m",
  "gdp"
 ],
 "PIL mensile reale ": [
  "GDP m/m",
  "gdp"
 ],
 "PIL reale": [
  "Advance GDP q/q",
  "gdp"
 ],
 "PIL reale · terza stima": [
  "Final GDP q/q",
  "gdp"
 ],
 "PIL reale · t/t": [
  "GDP q/q",
  "gdp"
 ],
 "PIL · stima flash": [
  "Flash GDP q/q",
  "gdp"
 ],
 "Tankan · fiducia delle imprese": [
  "Tankan Manufacturing Index",
  "tankan"
 ],
 "Vendite manifatturiere": [
  "Manufacturing Sales m/m",
  "manufacturing_sales"
 ],
 "Produzione industriale": [
  "Industrial Production m/m",
  "industrial_production"
 ],
 "Mercato del lavoro e salari": [
  "Average Earnings Index 3m/y",
  "uk_labour"
 ],
 "Mercato del lavoro": [
  "Employment Change",
  "employment"
 ],
 "Fiducia consumatori Michigan · finale": [
  "Revised UoM Consumer Sentiment",
  "uom_sentiment"
 ],
 "Fiducia consumatori Conference Board": [
  "CB Consumer Confidence",
  "cb_confidence"
 ],
 "HICP · inflazione finale a/a": [
  "Final CPI y/y",
  "cpi"
 ],
 "Previsioni economiche SECO": [
  "SECO Economic Forecasts",
  "seco_forecasts"
 ],
 "Decisione Bank of England": [
  "MPC Official Bank Rate Votes",
  "cb_decision"
 ],
 "Decisione BCE e proiezioni": [
  "ECB Main Refinancing Rate",
  "cb_decision"
 ],
 "Decisione Bank of Japan": [
  "BoJ Policy Rate",
  "cb_decision"
 ],
 "Aggregati finanziari RBA": [
  "RBA Financial Aggregates",
  "rba_aggregates"
 ],
 "Verbali RBA": [
  "RBA Meeting Minutes",
  "rba_minutes"
 ],
 "Indicatori core CPI BoJ": [
  "BoJ Core CPI y/y",
  "boj_core_cpi"
 ],
 "Conti nazionali trimestrali · PIL rivisto": [
  "Revised GDP q/q",
  "gdp"
 ],
 "Finanze pubbliche": [
  "Public Sector Net Borrowing",
  "public_finances"
 ],
 "Bilancia dei pagamenti": [
  "Current Account",
  "current_account"
 ],
 "Investimenti delle imprese": [
  "Business Investment q/q",
  "business_investment"
 ],
 "Indicatore anticipato manifattura": [
  "Manufacturing Sales m/m",
  "manufacturing_sales"
 ],
 "Prezzi nuove abitazioni": [
  "NHPI m/m",
  "nhpi"
 ],
 "Verbali BoJ · riunione ottobre": [
  "BoJ Meeting Minutes",
  "boj_minutes"
 ],
 "Occupazione dipendente, salari e ore lavorate": [
  "Payroll Employment",
  "payroll_employment"
 ],
 "Ordini beni durevoli": [
  "Core Durable Goods Orders m/m",
  "durable_goods"
 ],
 "Redditi, spesa e deflatore PCE": [
  "Core PCE Price Index m/m",
  "pce"
 ],
 "Vendite di nuove abitazioni": [
  "New Home Sales",
  "new_home_sales"
 ],
 "Prezzi alla produzione dei servizi": [
  "SPPI y/y",
  "sppi"
 ],
 "Intervento del governatore Ueda": [
  "BoJ Gov Ueda Speaks",
  "cb_speech"
 ],
 "Sintesi delle opinioni BoJ": [
  "BoJ Summary of Opinions",
  "boj_summary"
 ],
 "Riserve bancarie e bilancio Fed (H.4.1)": [
  "Fed H.4.1 Balance Sheet",
  "fed_h41"
 ],
 "Permessi edilizi": [
  "Building Consents m/m",
  "building_consents"
 ],
 "Massa monetaria": [
  "M2 Money Stock y/y",
  "money_stock"
 ],
 "Indicatori demografia delle imprese": [
  "Business Demography",
  "business_demography"
 ],
 "Indicatori occupazionali": [
  "Employment Indicators",
  "employment_indicators"
 ],
 "Indici selezionati dei prezzi": [
  "Selected Price Indexes m/m",
  "selected_prices"
 ],
 "Pagamenti elettronici": [
  "Electronic Card Retail Sales m/m",
  "card_retail"
 ],
 "Intervento SNB": [
  "SNB Chairman Speaks",
  "cb_speech"
 ],
 "Indice prezzi materie prime RBA": [
  "RBA Commodity Prices y/y",
  "rba_commodity"
 ],
 "Costi della vita delle famiglie": [
  "Household Living-Costs Price Indexes q/q",
  "living_costs"
 ]
}

def english(title):
    return TITLES.get(title.strip(), (title, "unmapped"))

def enrich(events, receipt):
    """Rename titles to English; fill consensus/previous only from receipt."""
    matched = receipt["matched"]
    out = []
    for r in events:
        r = list(r)
        en, _family = english(r[3])
        r[3] = en
        key = "|".join((r[0], r[2], en))
        hit = matched.get(key)
        if hit and hit.get("consensus"):
            r[7] = hit["consensus"]
            r[8] = hit.get("previous")
            r[9] = "faireconomy"  # key into calendarSources, added in integrate
            r[12] = (r[12] + " Consenso da fonte secondaria dichiarata ("
                     + receipt["source"] + ", as-of " + receipt["as_of"] + ").").strip()
        out.append(r)
    return out

def integrate_calendar_consensus(out, root=Path(__file__).parent):
    path = root / "visual28_calendar_consensus_v1.json"
    if not path.exists():
        return out
    receipt = json.loads(path.read_text())
    if receipt.get("schema") != 1 or not receipt.get("as_of") or not receipt.get("source"):
        raise ValueError("Invalid calendar consensus receipt")
    for key, hit in receipt["matched"].items():
        if not hit.get("consensus"):
            raise ValueError("Consensus receipt without forecast: " + key)
    events, raw = get(out, KEYS[0])
    coverage, craw = get(out, KEYS[1])
    sources, sraw = get(out, KEYS[2])
    sources = {**sources, "faireconomy": [receipt["source"] + ", letto " + receipt["as_of"],
                                           "https://www.forexfactory.com/calendar"]}
    enriched = enrich(events, receipt)
    note = (" Nomi eventi in inglese. Ultima lettura consensi: " + receipt["as_of"]
            + ". Consenso/precedente da " + receipt["source"]
            + ", letto il " + receipt["as_of"] + ", solo dove il feed settimanale "
            "riporta una previsione; altrove N.V. dichiarato.")
    if note not in coverage["quality"]:
        coverage = {**coverage, "quality": coverage["quality"] + note}
    marker = ("const " + KEYS[0] + "=").encode()
    out = out.replace(marker + raw, marker + encode(enriched), 1)
    marker = ("const " + KEYS[1] + "=").encode()
    out = out.replace(marker + craw, marker + encode(coverage), 1)
    marker = ("const " + KEYS[2] + "=").encode()
    out = out.replace(marker + sraw, marker + encode(sources), 1)
    return out
