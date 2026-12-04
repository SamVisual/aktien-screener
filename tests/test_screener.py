"""Prüft die Rechenlogik mit künstlichen Kursverläufen. Start: python -m pytest"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from screener import bericht, chart, indikatoren  # noqa: E402
from screener.filter import pruefe, rangliste  # noqa: E402

FILTER = {"min_anstieg_3_monate": 15, "min_anstieg_1_monat": 0, "max_abstand_52w_hoch": 15,
          "min_gleichmaessigkeit": 0.6, "max_tagessprung": 15, "min_tagesschwankung": 0.8,
          "trend_tage": 90}


def kurse(close, volumen=2_000_000, spanne=0.01):
    close = np.asarray(close, dtype=float)
    tage = pd.bdate_range(end="2026-12-03", periods=len(close))
    return pd.DataFrame({"Open": close, "High": close * (1 + spanne), "Low": close * (1 - spanne),
                         "Close": close, "Volume": volumen}, index=tage)


def trend(tagesrendite, n=400, start=50.0, rauschen=0.004, seed=1):
    zufall = np.random.default_rng(seed).normal(0, rauschen, n)
    return start * np.exp(np.cumsum(tagesrendite + zufall))


def ergebnis(df, umsatz=2):
    k = indikatoren.berechne(df)
    return k, pruefe(k, FILTER, umsatz)


def test_stetiger_aufwaertstrend_ist_kandidat():
    k, check = ergebnis(kurse(trend(0.003)))
    assert all(check.values()), check
    assert k["r3m"] > 15 and k["r2"] > 0.9 and k["abstand_hoch"] < 5


def test_abwaertstrend_faellt_raus():
    _, check = ergebnis(kurse(trend(-0.002)))
    assert not check["trend"] and not check["anstieg_3m"] and not check["hoch"]


def test_einzelner_kurssprung_faellt_raus():
    close = np.full(400, 50.0) * np.exp(np.cumsum(np.full(400, 0.0003)))
    close[-30:] *= 1.30  # +30 % an einem einzigen Tag
    k, check = ergebnis(kurse(close))
    assert k["max_tagessprung"] > 25
    assert not check["kein_sprung"]


def test_zu_wenig_umsatz_faellt_raus():
    _, check = ergebnis(kurse(trend(0.003), volumen=1_000), umsatz=2)
    assert not check["umsatz"]


def test_eingefrorener_kurs_faellt_raus():
    close = trend(0.003, rauschen=0.0)
    close[-40:] = close[-40]  # steht still, wie nach einem Übernahmeangebot
    _, check = ergebnis(kurse(close, spanne=0.001))
    assert not check["bewegung"]


def test_kennzahlen_stimmen_rechnerisch():
    close = 100 * np.exp(0.002 * np.arange(300))  # exakt +0,2 % pro Tag
    k = indikatoren.berechne(kurse(close, spanne=0.01), atr_faktor=2.0)
    assert k["r1m"] == pytest.approx((math.exp(0.002 * 21) - 1) * 100, rel=1e-9)
    assert k["r3m"] == pytest.approx((math.exp(0.002 * 63) - 1) * 100, rel=1e-9)
    assert k["r2"] == pytest.approx(1.0, abs=1e-9)
    assert k["steigung_jahr"] == pytest.approx((math.exp(0.002 * 252) - 1) * 100, rel=1e-6)
    assert k["sma50"] == pytest.approx(close[-50:].mean())
    assert k["abstand_hoch"] == pytest.approx((1 - 1 / 1.01) * 100, rel=1e-9)
    # Tagesspanne = 2 % vom Kurs, Stop = Kurs − 2 × ATR
    assert k["atr_pct"] == pytest.approx(2.0, rel=0.02)
    assert k["stop"] == pytest.approx(k["kurs"] * (1 - 2 * k["atr_pct"] / 100))
    assert k["umsatz_mio"] == pytest.approx((close[-20:] * 2_000_000).mean() / 1e6)


def test_zu_kurze_historie_wird_uebersprungen():
    assert indikatoren.berechne(kurse(trend(0.003, n=120))) is None


def test_rangliste_sortiert_und_kuerzt():
    liste = rangliste([{"ticker": t, "score": s} for t, s in [("A", 10), ("B", 90), ("C", 50)]], 2)
    assert [(k["ticker"], k["rang"]) for k in liste] == [("B", 1), ("C", 2)]


def test_marktampel():
    assert indikatoren.marktampel(kurse(trend(0.001)))["farbe"] == "gruen"
    assert indikatoren.marktampel(kurse(trend(-0.001)))["farbe"] == "rot"


def test_verlauf_ersetzt_gleichen_tag(tmp_path):
    def lauf(ticker):
        return {"maerkte": [{"schluessel": "usa", "datum": "2026-12-03", "kandidaten": [
            {"ticker": ticker, "rang": 1, "score": 5.0, "kurs": 10.0, "stop": 9.0}]}]}
    pfad = tmp_path / "verlauf.csv"
    bericht.schreibe_verlauf(lauf("AAA"), pfad)
    bericht.schreibe_verlauf(lauf("BBB"), pfad)
    zeilen = pfad.read_text().strip().splitlines()
    assert len(zeilen) == 2 and "BBB" in zeilen[1]


def test_chart_ist_gueltiges_svg(tmp_path):
    import xml.etree.ElementTree as ET
    df = kurse(trend(0.003))
    k = indikatoren.berechne(df)
    wurzel = ET.fromstring(chart.zeichne(df, k["stop"]))
    linien = [e for e in wurzel.iter() if e.tag.endswith("polyline")]
    assert len(linien) == 3  # Kurs, 50-Tage-Linie, 200-Tage-Linie
    assert all(len(l.get("points").split()) == 126 for l in linien)

    chart.schreibe_alle([{"ticker": "AAA", "stop": k["stop"]}], {"AAA": df}, tmp_path)
    (tmp_path / "ALT.svg").write_text("<svg/>")
    chart.schreibe_alle([{"ticker": "BBB", "stop": k["stop"]}], {"BBB": df}, tmp_path)
    assert [d.name for d in tmp_path.glob("*.svg")] == ["BBB.svg"]
