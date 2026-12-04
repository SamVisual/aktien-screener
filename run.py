"""Startet einen kompletten Screener-Lauf.

    python run.py                 normaler Lauf
    python run.py --universum     vorher die Aktienlisten neu von Wikipedia holen
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

from screener import bericht, chart, daten, indikatoren, universum
from screener.filter import REGELN, pruefe, rangliste

WURZEL = Path(__file__).resolve().parent
JSON_PFAD = WURZEL / "docs" / "data" / "latest.json"
VERLAUF_PFAD = WURZEL / "docs" / "data" / "verlauf.csv"
MD_PFAD = WURZEL / "ERGEBNISSE.md"
CHART_ORDNER = WURZEL / "docs" / "charts"
MIN_QUOTE = 0.7  # mindestens 70 % der Aktien müssen Kurse liefern, sonst Abbruch
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]


def _datum_text(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}"


def _runde(k: dict) -> dict:
    return {s: (round(w, 4) if isinstance(w, float) else w) for s, w in k.items()}


def werte_markt_aus(schluessel: str, m: dict, aktien: pd.DataFrame, kurse: dict,
                    cfg: dict, vorher: set[str]) -> dict:
    f, top_n = cfg["filter"], cfg["ausgabe"]["top_n"]
    faktor = cfg["risiko"]["stop_atr_faktor"]
    kennzahlen = []
    for a in aktien.itertuples():
        if a.ticker not in kurse:
            continue
        k = indikatoren.berechne(kurse[a.ticker], f["trend_tage"], faktor)
        if k:
            kennzahlen.append({"ticker": a.ticker, "name": a.name, "index": a.index_name,
                               "sektor": a.sektor, **k})
    datum = max((k["datum"] for k in kennzahlen), default=None)
    if datum:  # Aktien mit veralteten Kursen (z. B. ausgesetzter Handel) aussortieren
        grenze = (datetime.strptime(datum, "%Y-%m-%d") - timedelta(days=5)).strftime("%Y-%m-%d")
        kennzahlen = [k for k in kennzahlen if k["datum"] >= grenze]

    zaehler = dict.fromkeys([regel for regel, _ in REGELN], 0)
    treffer = []
    for k in kennzahlen:
        check = pruefe(k, f, m["min_umsatz_mio"])
        for regel, ok in check.items():
            zaehler[regel] += ok
        if all(check.values()):
            treffer.append(k)
    top = rangliste(treffer, top_n)
    for k in top:
        k["neu"] = bool(vorher) and k["ticker"] not in vorher
        k["chart"] = f"charts/{k['ticker']}.svg"
        # Kürzel für TradingView. Tradegate liefert im Dashboard auch den Tagesverlauf, Xetra nur Tageskerzen
        k["tv"] = ("TRADEGATE:" + k["ticker"].split(".")[0] if schluessel == "deutschland"
                   else k["ticker"].replace("-", "."))

    ampel = indikatoren.marktampel(kurse[m["benchmark"]]) if m["benchmark"] in kurse else None
    return {"schluessel": schluessel, "name": m["name"], "waehrung": m["waehrung"],
            "datum": datum, "datum_text": _datum_text(datum) if datum else "unbekannt",
            "ampel": _runde(ampel) if ampel else None,
            "geprueft": len(kennzahlen), "treffer": len(treffer), "regel_zaehler": zaehler,
            "kandidaten": [_runde(k) for k in top]}


def main() -> int:
    cfg = yaml.safe_load((WURZEL / "config.yaml").read_text(encoding="utf-8"))
    if "--universum" in sys.argv or not universum.PFAD.exists():
        print("Aktualisiere Aktienlisten …")
        print("\n".join("  " + z for z in universum.aktualisiere()))

    aktien = universum.lade().rename(columns={"index": "index_name"})
    maerkte = {s: m for s, m in cfg["maerkte"].items() if m.get("aktiv", True)}
    aktien = aktien[aktien["markt"].isin(maerkte)]
    for t in cfg.get("eigene_ticker") or []:
        if t not in set(aktien["ticker"]):
            markt = "deutschland" if t.upper().endswith((".DE", ".F")) else "usa"
            if markt in maerkte:
                aktien.loc[len(aktien)] = [t, t, markt, "Eigene", ""]

    extra = [m["benchmark"] for m in maerkte.values()] + ["EURUSD=X"]
    print(f"Lade Kurse für {len(aktien)} Aktien …")
    kurse = daten.lade_kurse(aktien["ticker"].tolist() + extra)
    geladen = sum(t in kurse for t in aktien["ticker"])
    print(f"  {geladen} von {len(aktien)} geladen")
    if geladen < MIN_QUOTE * len(aktien):
        print("ABBRUCH: Zu wenige Kurse geladen (Yahoo vermutlich gerade nicht erreichbar). "
              "Die bisherigen Ergebnisse bleiben unverändert.")
        return 1

    vorher: dict[str, set[str]] = {}
    if JSON_PFAD.exists():
        try:
            alt = json.loads(JSON_PFAD.read_text(encoding="utf-8"))
            vorher = {m["schluessel"]: {k["ticker"] for k in m["kandidaten"]} for m in alt["maerkte"]}
        except Exception:
            pass

    jetzt = datetime.now(timezone.utc)
    lokal = jetzt.astimezone(ZoneInfo("Europe/Berlin"))
    ergebnis_maerkte = [
        werte_markt_aus(s, m, aktien[aktien["markt"] == s], kurse, cfg, vorher.get(s, set()))
        for s, m in maerkte.items()]
    stand = max((m["datum"] for m in ergebnis_maerkte if m["datum"]), default=jetzt.strftime("%Y-%m-%d"))
    eurusd = kurse.get("EURUSD=X")
    ergebnis = {
        "erstellt": jetzt.isoformat(timespec="seconds"),
        "erstellt_text": f"{_datum_text(lokal.strftime('%Y-%m-%d'))} um {lokal:%H:%M} Uhr",
        "datum": stand, "datum_text": _datum_text(stand),
        "eurusd": round(float(eurusd["Close"].iloc[-1]), 4) if eurusd is not None else None,
        "einstellungen": {"filter": cfg["filter"], "risiko": cfg["risiko"]},
        "fehlende_ticker": sorted(t for t in aktien["ticker"] if t not in kurse),
        "maerkte": ergebnis_maerkte,
    }
    chart.schreibe_alle([k for m in ergebnis_maerkte for k in m["kandidaten"]], kurse, CHART_ORDNER)
    bericht.schreibe_json(ergebnis, JSON_PFAD)
    bericht.schreibe_markdown(ergebnis, MD_PFAD)
    bericht.schreibe_verlauf(ergebnis, VERLAUF_PFAD)
    for m in ergebnis_maerkte:
        print(f"{m['name']}: {m['treffer']} Treffer aus {m['geprueft']} "
              f"→ {', '.join(k['ticker'] for k in m['kandidaten']) or 'keine'}")
    if ergebnis["fehlende_ticker"]:
        print("Ohne Kurse:", ", ".join(ergebnis["fehlende_ticker"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
