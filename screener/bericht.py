"""Schreibt die Ergebnisse: JSON fürs Dashboard, Markdown zum Lesen, CSV als Verlauf."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .filter import REGELN

AMPEL = {"gruen": "🟢", "gelb": "🟡", "rot": "🔴"}
HINWEIS = ("Diese Liste zeigt Aktien, die festen Regeln entsprechen. Sie ist keine "
           "Kauf-Empfehlung und sagt nichts darüber, wie es weitergeht. Der Stop ist ein "
           "Rechenvorschlag aus der üblichen Tagesschwankung.")


def _zahl(wert: float, stellen: int = 1, vorzeichen: bool = False) -> str:
    text = f"{wert:+,.{stellen}f}" if vorzeichen else f"{wert:,.{stellen}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def schreibe_json(ergebnis: dict, pfad: Path) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1), encoding="utf-8")


def schreibe_markdown(ergebnis: dict, pfad: Path) -> None:
    z = [f"# Aktien-Screener: Kandidaten vom {ergebnis['datum_text']}", "",
         f"> {HINWEIS}", ""]
    for markt in ergebnis["maerkte"]:
        z += [f"## {markt['name']}", ""]
        a = markt.get("ampel")
        if a:
            z += [f"**Marktampel:** {AMPEL[a['farbe']]} {a['text']} "
                  f"(Index {_zahl(a['ueber_sma200'], 1, True)} % zur 200-Tage-Linie, "
                  f"{_zahl(a['r1m'], 1, True)} % im letzten Monat)", ""]
        z += [f"Kursstand: {markt['datum_text']}. Geprüft: {markt['geprueft']} Aktien, "
              f"alle Regeln erfüllt: {markt['treffer']}.", ""]
        if not markt["kandidaten"]:
            z += ["Heute erfüllt keine Aktie alle Regeln. Das ist ein Ergebnis und kein Fehler: "
                  "Kein Trade ist auch eine Entscheidung.", ""]
            continue
        w = markt["waehrung"]
        z += [f"| # | Aktie | Kurs ({w}) | 1 Monat | 3 Monate | unter 52W-Hoch | Gleichmäßigkeit | "
              f"Stop ({w}) | Stop-Abstand |",
              "|--:|:--|--:|--:|--:|--:|--:|--:|--:|"]
        for k in markt["kandidaten"]:
            neu = " 🆕" if k.get("neu") else ""
            link = f"[{k['ticker']}](https://finance.yahoo.com/quote/{k['ticker']})"
            z.append(f"| {k['rang']} | {link} {k['name']}{neu} | {_zahl(k['kurs'], 2)} | "
                     f"{_zahl(k['r1m'], 1, True)} % | {_zahl(k['r3m'], 1, True)} % | "
                     f"{_zahl(k['abstand_hoch'])} % | {_zahl(k['r2'], 2)} | "
                     f"{_zahl(k['stop'], 2)} | {_zahl(k['stop_abstand'])} % |")
        z += ["", "### Kursverläufe (6 Monate)", ""]
        for k in markt["kandidaten"]:
            z += [f"**{k['rang']}. {k['ticker']} · {k['name']}**", "",
                  f"![Kursverlauf {k['ticker']}](docs/{k['chart']})", ""]
    z += ["## So liest du die Liste", "",
          "- **Reihenfolge:** Trendstärke mal Gleichmäßigkeit. Oben stehen starke und zugleich ruhige Anstiege.",
          "- **Gleichmäßigkeit:** 1,00 wäre eine perfekte Linie nach oben. Unter 0,60 fliegt eine Aktie raus.",
          "- **Stop-Abstand:** So viel verlierst du pro Aktie, wenn der Stop greift. "
          "Daraus ergibt sich die Positionsgröße (Rechner im Dashboard).",
          "- **🆕:** Stand beim letzten Lauf noch nicht auf der Liste.", "",
          "## Wie viele Aktien bestehen welche Regel?", ""]
    for markt in ergebnis["maerkte"]:
        z += [f"**{markt['name']}** ({markt['geprueft']} geprüft)", ""]
        z += [f"- {text}: {markt['regel_zaehler'].get(key, 0)}" for key, text in REGELN]
        z += [""]
    z += [f"_Erstellt am {ergebnis['erstellt_text']}. Kursdaten: Yahoo Finance._", ""]
    pfad.write_text("\n".join(z), encoding="utf-8")


def schreibe_verlauf(ergebnis: dict, pfad: Path) -> None:
    """Hängt die heutigen Kandidaten an. So lässt sich später prüfen, was aus ihnen wurde."""
    kopf = ["datum", "ticker", "markt", "rang", "score", "kurs", "stop"]
    alt = []
    if pfad.exists():
        with pfad.open(newline="", encoding="utf-8") as f:
            alt = list(csv.DictReader(f))
    neu = [{"datum": m["datum"], "ticker": k["ticker"], "markt": m["schluessel"], "rang": k["rang"],
            "score": round(k["score"], 1), "kurs": round(k["kurs"], 2), "stop": round(k["stop"], 2)}
           for m in ergebnis["maerkte"] for k in m["kandidaten"]]
    heute = {(n["datum"], n["markt"]) for n in neu}
    zeilen = [a for a in alt if (a["datum"], a["markt"]) not in heute] + neu
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", newline="", encoding="utf-8") as f:
        schreiber = csv.DictWriter(f, fieldnames=kopf)
        schreiber.writeheader()
        schreiber.writerows(zeilen)
