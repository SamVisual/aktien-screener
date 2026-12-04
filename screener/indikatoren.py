"""Kennzahlen für eine einzelne Aktie, berechnet aus Tageskursen."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

MIN_TAGE = 260  # gut ein Börsenjahr, nötig für 200-Tage-Linie und 52-Wochen-Hoch


def _rendite(close: np.ndarray, tage: int) -> float:
    return float(close[-1] / close[-1 - tage] - 1) * 100


def berechne(df: pd.DataFrame, trend_tage: int = 90, atr_faktor: float = 2.5) -> dict | None:
    """Erwartet Spalten Open/High/Low/Close/Volume, älteste Zeile zuerst.

    Gibt None zurück, wenn zu wenig oder unbrauchbare Daten vorliegen.
    """
    df = df.dropna(subset=["Close", "High", "Low"])
    if len(df) < MIN_TAGE:
        return None
    close = df["Close"].to_numpy(dtype=float)
    high = df["High"].to_numpy(dtype=float)
    low = df["Low"].to_numpy(dtype=float)
    vol = df["Volume"].fillna(0).to_numpy(dtype=float)
    if not np.all(np.isfinite(close)) or close.min() <= 0:
        return None

    kurs = float(close[-1])
    sma50 = float(close[-50:].mean())
    sma200 = float(close[-200:].mean())
    sma200_alt = float(close[-220:-20].mean())  # 200-Tage-Linie vor 20 Tagen
    hoch_52w = float(high[-252:].max())

    # Trend: Gerade durch die logarithmierten Kurse der letzten trend_tage
    y = np.log(close[-trend_tage:])
    x = np.arange(len(y))
    steigung, achse = np.polyfit(x, y, 1)
    rest = y - (steigung * x + achse)
    streuung = float(((y - y.mean()) ** 2).sum())
    r2 = 0.0 if streuung == 0 else 1 - float((rest**2).sum()) / streuung
    steigung_jahr = (math.exp(steigung * 252) - 1) * 100

    # Übliche Tagesschwankung (ATR über 14 Tage)
    vortag = close[-15:-1]
    spanne = np.maximum(high[-14:] - low[-14:],
                        np.maximum(abs(high[-14:] - vortag), abs(low[-14:] - vortag)))
    atr = float(spanne.mean())

    tagesrenditen = close[-63:] / close[-64:-1] - 1
    stop = kurs - atr_faktor * atr

    return {
        "kurs": kurs,
        "sma50": sma50,
        "sma200": sma200,
        "sma200_steigt": sma200 > sma200_alt,
        "r1m": _rendite(close, 21),
        "r3m": _rendite(close, 63),
        "r6m": _rendite(close, 126),
        "abstand_hoch": (1 - kurs / hoch_52w) * 100,
        "ueber_sma50": (kurs / sma50 - 1) * 100,
        "r2": r2,
        "steigung_jahr": steigung_jahr,
        "score": steigung_jahr * r2,
        "max_tagessprung": float(tagesrenditen.max()) * 100,
        "atr_pct": atr / kurs * 100,
        "stop": stop,
        "stop_abstand": (kurs - stop) / kurs * 100,
        "umsatz_mio": float((close[-20:] * vol[-20:]).mean()) / 1e6,
        "datum": pd.Timestamp(df.index[-1]).strftime("%Y-%m-%d"),
    }


def marktampel(df: pd.DataFrame) -> dict | None:
    """Grün: Index im Aufwärtstrend. Gelb: angeschlagen. Rot: Abwärtstrend."""
    df = df.dropna(subset=["Close"])
    if len(df) < 200:
        return None
    close = df["Close"].to_numpy(dtype=float)
    kurs, sma50, sma200 = float(close[-1]), float(close[-50:].mean()), float(close[-200:].mean())
    if kurs > sma200 and sma50 > sma200:
        farbe, text = "gruen", "Aufwärtstrend – Rückenwind für Long-Trades"
    elif kurs > sma200:
        farbe, text = "gelb", "Über der 200-Tage-Linie, aber angeschlagen – vorsichtiger sein"
    else:
        farbe, text = "rot", "Unter der 200-Tage-Linie – Long-Trades haben Gegenwind"
    return {"farbe": farbe, "text": text, "stand": kurs,
            "ueber_sma200": (kurs / sma200 - 1) * 100, "r1m": _rendite(close, 21)}
