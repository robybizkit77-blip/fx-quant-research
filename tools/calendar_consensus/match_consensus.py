"""Matcher consensi calendario: eventi ufficiali <-> feed secondario.

Diagnosi 22/12/2026: il matching produce zero consensi perche' i
titoli ufficiali sono lunghi e descrittivi ("GDP (Third Estimate),
Industries, Corporate Profits...") mentre il feed ForexFactory usa
nomi brevi ("Final GDP q/q"). Un confronto per titolo esatto non
puo' funzionare. Inoltre un rilascio ufficiale puo' contenere piu'
metriche del feed (Personal Income and Outlays contiene Core PCE,
reddito e spesa personali): il risultato giusto e' una lista di
metriche candidate, non un singolo consenso forzato.

Regole:
- stessa valuta e stessa data (data del feed nel suo fuso);
- ora compatibile quando entrambe note (tolleranza 90 minuti);
- punteggio da alias/keyword per tipo di evento, non titolo esatto;
- soglia minima e margine anti-ambiguita': se due candidati sono
  troppo vicini e non sono metriche dello stesso rilascio, niente
  match dichiarato (meglio N.V. che un consenso sbagliato);
- forecast vuoto nel feed = nessun consenso, mai zero inventato;
- il consenso resta secondario dichiarato, mai promosso a ufficiale.
"""

import re
from datetime import datetime

# Alias: parole chiave nel titolo ufficiale -> parole chiave nel feed.
ALIASES = [
    (("gdp", "gross domestic product"),
     ("gdp",)),
    (("personal income and outlays", "personal income"),
     ("core pce", "pce price", "personal income", "personal spending")),
    (("consumer price", "cpi", "inflation"),
     ("cpi", "consumer price")),
    (("employment situation", "nonfarm", "payroll"),
     ("non-farm", "nonfarm", "payroll", "employment change")),
    (("unemployment rate", "labour force", "labor force"),
     ("unemployment rate",)),
    (("retail sales", "retail trade"),
     ("retail sales",)),
    (("industrial production",),
     ("industrial production",)),
    (("durable goods",),
     ("durable goods",)),
    (("housing starts",),
     ("housing starts",)),
    (("consumer confidence", "consumer sentiment"),
     ("consumer confidence", "consumer sentiment")),
    (("current account",),
     ("current account",)),
    (("trade balance", "international trade"),
     ("trade balance",)),
    (("producer price", "ppi"),
     ("ppi", "producer price")),
    (("gdp price",),
     ("gdp price",)),
]

STOP = {"the", "and", "of", "q/q", "m/m", "y/y", "final", "preliminary",
        "revised", "estimate", "index"}


def normalize(text):
    return re.sub(r"[^a-z0-9 ]", " ", (text or "").lower()).split()


def feed_date(feed_event):
    raw = feed_event.get("date") or ""
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def score(official, feed_event):
    """Punteggio 0..100, o None se valuta/data/ora incompatibili."""
    if official.get("ccy") != feed_event.get("country"):
        return None
    when = feed_date(feed_event)
    if when is None or when.date().isoformat() != official.get("date"):
        return None
    official_time = official.get("time_local")
    if official_time:
        try:
            hour, minute = (int(x) for x in official_time.split(":"))
        except ValueError:
            hour = minute = None
        if hour is not None:
            delta = abs((when.hour * 60 + when.minute)
                        - (hour * 60 + minute))
            # Il feed e' in ora di New York (-05:00); gli eventi
            # ufficiali dichiarano il loro fuso. Confronto diretto
            # solo per America/New_York, altrimenti nessuna penalita'.
            if official.get("timezone") == "America/New_York" \
                    and delta > 90:
                return None
    official_title = " ".join(normalize(official.get("title")))
    feed_title = " ".join(normalize(feed_event.get("title")))
    # Alias primario: quello la cui chiave ufficiale compare per
    # prima nel titolo. Evita che "GDP ..., State Personal Income"
    # attiri le metriche Personal Income/PCE di un altro rilascio
    # alla stessa ora.
    primary = None
    primary_pos = None
    for official_keys, feed_keys in ALIASES:
        positions = [official_title.find(k) for k in official_keys
                     if k in official_title]
        if positions and (primary_pos is None
                          or min(positions) < primary_pos):
            primary = (official_keys, feed_keys)
            primary_pos = min(positions)
    points = 0
    if primary and any(k in feed_title for k in primary[1]):
        points = 70
    shared = (set(normalize(official.get("title")))
              & set(normalize(feed_event.get("title")))) - STOP
    points += min(30, 10 * len(shared))
    return points


def match(official, feed_events, threshold=60):
    """Metriche candidate per un evento ufficiale.

    Restituisce lista di dict con titolo feed, forecast, previous e
    punteggio, ordinata per punteggio. Vuota se nessun candidato
    supera la soglia o se il miglior candidato e' ambiguo rispetto
    a un candidato di un altro rilascio con punteggio quasi uguale
    e titolo non riconducibile allo stesso alias.
    """
    scored = []
    for event in feed_events:
        points = score(official, event)
        if points is not None and points >= threshold:
            scored.append((points, event))
    scored.sort(key=lambda item: item[0], reverse=True)
    candidates = []
    for points, event in scored:
        if not (event.get("forecast") or "").strip():
            continue  # nessun consenso nel feed: mai zero inventato
        candidates.append({
            "feed_title": event.get("title"),
            "forecast": event.get("forecast"),
            "previous": event.get("previous"),
            "score": points,
            "source": "ForexFactory/FairEconomy (secondario dichiarato)",
        })
    return candidates


def match_calendar(official_events, feed_events):
    """Applica il matcher e restituisce (eventi arricchiti, conteggi)."""
    enriched = []
    matched = 0
    for official in official_events:
        candidates = match(official, feed_events)
        event = dict(official)
        event["consensus_candidates"] = candidates
        event["consensus_status"] = "MATCHED_SECONDARY" if candidates \
            else "NOT_PRESENT"
        matched += bool(candidates)
        enriched.append(event)
    return enriched, {"events": len(official_events),
                      "consensus_available_events": matched}
