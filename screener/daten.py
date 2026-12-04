"""Lädt Tageskurse von Yahoo Finance (über die Bibliothek yfinance)."""
from __future__ import annotations

import tempfile
import time

import pandas as pd
import yfinance as yf

BLOCK = 100  # Aktien pro Abruf


def _zerlege(roh: pd.DataFrame, ticker: list[str]) -> dict[str, pd.DataFrame]:
    ergebnis = {}
    if roh is None or roh.empty or not isinstance(roh.columns, pd.MultiIndex):
        return ergebnis
    vorhanden = set(roh.columns.get_level_values(0))
    for t in ticker:
        if t not in vorhanden:
            continue
        df = roh[t].dropna(subset=["Close"])
        if not df.empty:
            ergebnis[t] = df
    return ergebnis


def _abruf(ticker: list[str], threads: bool) -> dict[str, pd.DataFrame]:
    try:
        roh = yf.download(ticker, period="2y", interval="1d", auto_adjust=True,
                          group_by="ticker", threads=threads, progress=False)
    except Exception as fehler:
        print(f"  Abruf fehlgeschlagen: {fehler}")
        return {}
    return _zerlege(roh, ticker)


def lade_kurse(ticker: list[str]) -> dict[str, pd.DataFrame]:
    """Gibt je Ticker eine Tabelle mit Open/High/Low/Close/Volume zurück.

    Fehlende Ticker werden zweimal nachgeladen, erst im Block, dann einzeln.
    """
    try:
        yf.set_tz_cache_location(tempfile.mkdtemp(prefix="yf-"))
    except Exception:
        pass
    ticker = list(dict.fromkeys(ticker))
    kurse: dict[str, pd.DataFrame] = {}
    for start in range(0, len(ticker), BLOCK):
        kurse.update(_abruf(ticker[start:start + BLOCK], threads=True))
        time.sleep(1)

    for pause in (5, 20):
        fehlend = [t for t in ticker if t not in kurse]
        if not fehlend:
            break
        print(f"  {len(fehlend)} Ticker fehlen, lade nach …")
        time.sleep(pause)
        for start in range(0, len(fehlend), 25):
            kurse.update(_abruf(fehlend[start:start + 25], threads=False))
            time.sleep(1)
    return kurse
