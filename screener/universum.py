"""Aktienliste (Universum): welche Aktien überhaupt geprüft werden.

Die Liste liegt in data/universum.csv. S&P 500, Nasdaq 100 und DAX werden
automatisch von Wikipedia aktualisiert. Der MDAX wird von Hand gepflegt,
weil es dafür keine verlässliche Tabelle mit Börsenkürzeln gibt.
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import requests

PFAD = Path(__file__).resolve().parent.parent / "data" / "universum.csv"
SPALTEN = ["ticker", "name", "markt", "index", "sektor"]
KOPF = {"User-Agent": "aktien-screener/1.0 (privates Hobbyprojekt)"}

QUELLEN = [
    # (Index, Markt, URL, Ticker-Spalte, Namens-Spalte, Sektor-Spalte)
    ("S&P 500", "usa", "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
     "Symbol", "Security", "GICS Sector"),
    ("Nasdaq 100", "usa", "https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies",
     "Ticker", "Company", "ICB Industry"),
    ("DAX", "deutschland", "https://en.wikipedia.org/wiki/DAX",
     "Ticker", "Company", "Prime Standard Sector"),
]


def _tabelle(url: str, ticker_spalte: str, name_spalte: str) -> pd.DataFrame:
    html = requests.get(url, headers=KOPF, timeout=30).text
    for t in pd.read_html(io.StringIO(html)):
        t.columns = [str(c).split("[")[0].strip() for c in t.columns]
        if ticker_spalte in t.columns and name_spalte in t.columns and len(t) >= 30:
            return t
    raise ValueError(f"Keine passende Tabelle auf {url}")


def _hole_index(index, markt, url, ticker_spalte, name_spalte, sektor_spalte) -> pd.DataFrame:
    t = _tabelle(url, ticker_spalte, name_spalte)
    ticker = t[ticker_spalte].astype(str).str.strip()
    if markt == "usa":
        ticker = ticker.str.replace(".", "-", regex=False)  # BRK.B → BRK-B (Yahoo-Schreibweise)
    sektor = t[sektor_spalte].astype(str) if sektor_spalte in t.columns else ""
    return pd.DataFrame({"ticker": ticker, "name": t[name_spalte].astype(str).str.strip(),
                         "markt": markt, "index": index, "sektor": sektor})


def lade(pfad: Path = PFAD) -> pd.DataFrame:
    return pd.read_csv(pfad, dtype=str).fillna("")


def aktualisiere(pfad: Path = PFAD) -> list[str]:
    """Holt die Indexlisten neu. Schlägt eine Quelle fehl, bleibt der alte Stand erhalten."""
    alt = lade(pfad) if pfad.exists() else pd.DataFrame(columns=SPALTEN)
    teile, meldungen = [], []
    for index, markt, *rest in QUELLEN:
        bisher = alt[alt["index"] == index]
        try:
            neu = _hole_index(index, markt, *rest)
            if len(neu) < 0.8 * len(bisher):
                raise ValueError(f"nur {len(neu)} statt bisher {len(bisher)} Einträge")
            teile.append(neu)
            meldungen.append(f"{index}: {len(neu)} Aktien aktualisiert")
        except Exception as fehler:  # Netzwerk, geänderte Wikipedia-Seite …
            teile.append(bisher)
            meldungen.append(f"{index}: nicht aktualisiert ({fehler}), alter Stand bleibt")
    teile.append(alt[~alt["index"].isin([q[0] for q in QUELLEN])])  # MDAX u. a. unverändert
    gesamt = pd.concat(teile, ignore_index=True)[SPALTEN]
    gesamt = gesamt[gesamt["ticker"].str.len() > 0].drop_duplicates("ticker", keep="first")
    pfad.parent.mkdir(parents=True, exist_ok=True)
    gesamt.to_csv(pfad, index=False)
    return meldungen


if __name__ == "__main__":
    print("\n".join(aktualisiere()))
