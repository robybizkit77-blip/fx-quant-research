"""Anteprima lente settori: rilevanza per valuta, slot dichiarati."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load():
    return json.loads((HERE / "sector_lens.json").read_text())


def active_sectors(config, currency, minimum="media"):
    order = {"bassa": 0, "media": 1, "alta": 2}
    return [sector for sector, level
            in config["relevance"][currency].items()
            if order[level] >= order[minimum]]


def render(config):
    lines = ["# Lente settori macro per valuta — anteprima", "",
             config["rule"], "",
             f"Stato inventario: {config['inventory_status']}", ""]
    for currency in config["relevance"]:
        lines.append(f"## {currency}")
        for sector in active_sectors(config, currency):
            spec = config["sectors"][sector]
            level = config["relevance"][currency][sector]
            lines.append(
                f"- {sector} ({level}): {spec['leading']} -> "
                f"{spec['coincident']} -> {spec['stress']} "
                f"[canale: {spec['channel']}; fonte: da inventariare]")
        lines.append("")
    return "\n".join(lines)
