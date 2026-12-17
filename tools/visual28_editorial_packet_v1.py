"""Export dated evidence from the exact built site; never generate desk opinions."""
import argparse
import hashlib
import json
import re
from pathlib import Path

G8 = set("USD EUR GBP JPY CHF AUD NZD CAD".split())
MARKERS = ("fxqArchivedPricingDeskV1", "fxqArchivedCurveDeskV1", "cotArchive",
           "calendarEvents", "calendarCoverage", "fxqEditorialEditionV1")
WINDOW = {"daily": 25, "weekly": 26, "monthly": 15, "quarterly": 8,
          "annual": 6, "semiannual": 8}


def sha(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def pick(obj, keys):
    return {k: obj[k] for k in keys.split() if k in obj}


def series(obj, limit=None):
    if obj is None:
        return None
    dates, values = obj["dates"], obj["values"]
    if len(dates) != len(values):
        raise ValueError("Unpaired dates and values: " + obj.get("label", ""))
    n = limit or WINDOW.get(obj.get("frequency"), 25)
    result = pick(obj, "label category unit frequency source_name source_url "
                       "source_series_id engine_series_id last_date last_value "
                       "history_note frequency_provenance")
    result.update(observation_count=len(dates),
                  observations=list(zip(dates[-n:], values[-n:])))
    return result


def read_marker(html, name):
    marker = "const " + name + "="
    start = html.index(marker) + len(marker)
    raw = html[start:].lstrip()
    value, end = json.JSONDecoder().raw_decode(raw)
    return value, sha(raw[:end])


def packet(html, lock):
    raw = re.search(r'<script id="snapshot" type="application/json">(.*?)</script>',
                    html, re.S).group(1)
    d = json.loads(raw)
    parsed = {name: read_marker(html, name) for name in MARKERS}
    if set(d["macro"]) != G8 or sum(map(len, d["macro"].values())) != 1240:
        raise ValueError("Unexpected macro inventory")
    for group in ("rates", "liq", "banks"):
        if set(d[group]) != G8:
            raise ValueError("Incomplete G8: " + group)
    if len(d["fx"]["pairs"]) != 28:
        raise ValueError("Unexpected pair inventory")
    rates = {}
    for c, row in d["rates"].items():
        rates[c] = pick(row, "date source quality source_publication_date 2Y 10Y "
                             "tenors freshness_status freshness_note")
        rates[c].update({k: series(row.get(k)) for k in
                         ("history2", "history10", "real", "breakeven", "term_premium", "real_long")})
    cross = {}
    for c, row in d["cross"].items():
        cross[c] = pick(row, "date previous_date value previous quality publisher source_url "
                             "kind unit source_age_calendar_days not_intraday")
        cross[c]["history"] = row.get("history", [])[-25:]
    cot = {}
    for c, row in parsed["cotArchive"][0].items():
        cot[c] = {k: row[k][-104:] for k in ("dates", "net", "long", "short") if k in row}
        if len(set(map(len, cot[c].values()))) != 1:
            raise ValueError("Unpaired COT series: " + c)
    pricing = {c: pick(row, "kind instrument status nodes same_date_curve weekly_comparison_verified")
               for c, row in parsed["fxqArchivedPricingDeskV1"][0].items()}
    curves = {c: pick(row, "status from to intervals latest_a latest_b delta_a_bp delta_b_bp "
                            "spread_bp spread_change_bp latest_individual_dates")
              for c, row in parsed["fxqArchivedCurveDeskV1"][0].items()}
    # Calendar column 11 is commentary and intentionally excluded.
    calendar = [row[:11] + row[12:] for row in parsed["calendarEvents"][0]]
    return {
        "schema": 1, "status": "EVIDENCE_ONLY_NOT_ANALYSIS",
        "warning": "Archived observations and provenance, not a fresh source certification. "
                   "No editorial conclusions, recommendations or probabilities generated.",
        "checkpoint": pick(lock, "run artifact_id release_tag asset_name zip_sha256 html_sha256"),
        "html_sha256": sha(html), "snapshot_sha256": sha(raw),
        "marker_sha256": {k: v[1] for k, v in parsed.items()},
        "previous_edition": pick(parsed["fxqEditorialEditionV1"][0], "as_of snapshot_sha256 status"),
        "macro": {k: [series(row) for row in rows] for k, rows in d["macro"].items()},
        "rates": rates,
        "liquidity": {c: {"as_of": row.get("as_of"), "status": row.get("status"),
                          **{k: series(row.get(k)) for k in ("liquidity", "money", "credit", "conditions")}}
                      for c, row in d["liq"].items()},
        "banks": {c: pick(row, "bank full_name rate rate_text last_date action next_meeting "
                               "policy_decision_source policy_calendar_source policy_source_review_asof "
                               "policy_meeting_date policy_effective_date policy_rate_basis policy_change_bp")
                  for c, row in d["banks"].items()},
        "pricing": pricing, "curves": curves, "cross": cross,
        "dxy": {**pick(d["dxy"], "as_of value previous_value source source_url status not_official_ice not_intraday method"),
                "history": d["dxy"].get("history", [])[-25:]},
        "fx": {"pairs": sorted(d["fx"]["pairs"]), "price_source": d["fx"].get("price_source"),
               "price_asof": d["fx"].get("price_asof"), "prices": d["prices"][-25:]},
        "cot_latest": pick(d["cot"], "as_of currencies report_type source_receipt"),
        "cot_104w": cot,
        "calendar": {"coverage": parsed["calendarCoverage"][0], "events_without_commentary": calendar},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("html", "lock", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    html = args.html.read_bytes().decode("utf-8")
    result = packet(html, json.loads(args.lock.read_text(encoding="utf-8")))
    args.output.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2),
                           encoding="utf-8")
    print("Evidence only: 1240 macro series, 8 currencies, 28 pairs; no website alteration.")


if __name__ == "__main__":
    main()
