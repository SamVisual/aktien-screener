"""Zeichnet pro Kandidat ein kleines Kursbild als SVG-Datei (6 Monate, Tageskurse).

Die Farben sind so gewählt, dass sie auf hellem und dunklem Hintergrund lesbar sind.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

B, H = 640, 280                      # Bildgröße
L, R, O, U = 12, 78, 16, 34          # Ränder links, rechts, oben, unten
KURS, SMA50, SMA200, STOP, GRAU = "#1f9d68", "#d9912b", "#8b93a1", "#d1583f", "#8b93a1"
MONATE = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]


def _zahl(w: float) -> str:
    stellen = 2 if w < 100 else (1 if w < 1000 else 0)
    return f"{w:,.{stellen}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def zeichne(df: pd.DataFrame, stop: float, tage: int = 126) -> str:
    """Gibt das SVG als Text zurück. df braucht die Spalte Close, älteste Zeile zuerst."""
    close = df["Close"].dropna()
    kurs = close.iloc[-tage:]
    sma50 = close.rolling(50).mean().iloc[-tage:]
    sma200 = close.rolling(200).mean().iloc[-tage:]
    n = len(kurs)

    # Skala richtet sich nach Kurs, 50-Tage-Linie und Stop; die 200-Tage-Linie darf unten rausfallen
    unten = min(kurs.min(), sma50.min(), stop)
    oben = max(kurs.max(), sma50.max())
    puffer = (oben - unten) * 0.06 or 1
    unten, oben = unten - puffer, oben + puffer

    def x(i: int) -> float:
        return L + i * (B - L - R) / max(n - 1, 1)

    def y(w: float) -> float:
        return O + (oben - w) * (H - O - U) / (oben - unten)

    def linie(reihe: pd.Series, farbe: str, breite: float, extra: str = "") -> str:
        punkte = " ".join(f"{x(i):.1f},{y(w):.1f}" for i, w in enumerate(reihe) if pd.notna(w))
        return (f'<polyline points="{punkte}" fill="none" stroke="{farbe}" stroke-width="{breite}" '
                f'stroke-linejoin="round" stroke-linecap="round" {extra}/>')

    teile = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {B} {H}" width="{B}" height="{H}" '
             f'font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif" font-size="15">',
             f'<clipPath id="c"><rect x="{L}" y="{O}" width="{B - L - R}" height="{H - O - U}"/></clipPath>']

    for anteil in (0, 0.5, 1):  # drei waagerechte Hilfslinien mit Preis
        w = unten + puffer + (oben - unten - 2 * puffer) * anteil
        teile.append(f'<line x1="{L}" x2="{B - R}" y1="{y(w):.1f}" y2="{y(w):.1f}" stroke="{GRAU}" '
                     f'stroke-opacity="0.25"/>')
        teile.append(f'<text x="{B - R + 6}" y="{y(w) + 4:.1f}" fill="{GRAU}">{_zahl(w)}</text>')

    letzter_monat = None
    for i, tag in enumerate(kurs.index):  # Monatsanfänge auf der Zeitachse
        if tag.month != letzter_monat:
            if letzter_monat is not None and x(i) < B - R - 24:
                teile.append(f'<text x="{x(i):.1f}" y="{H - 10}" fill="{GRAU}">{MONATE[tag.month - 1]}</text>')
            letzter_monat = tag.month

    teile.append(f'<g clip-path="url(#c)">{linie(sma200, SMA200, 1.5, "stroke-dasharray=\'2 4\'")}'
                 f'{linie(sma50, SMA50, 1.5)}{linie(kurs, KURS, 2.2)}</g>')
    teile.append(f'<line x1="{L}" x2="{B - R}" y1="{y(stop):.1f}" y2="{y(stop):.1f}" stroke="{STOP}" '
                 f'stroke-width="1.2" stroke-dasharray="6 4"/>')
    teile.append(f'<text x="{L + 4}" y="{y(stop) - 5:.1f}" fill="{STOP}">Stop {_zahl(stop)}</text>')
    teile.append(f'<circle cx="{x(n - 1):.1f}" cy="{y(kurs.iloc[-1]):.1f}" r="3.5" fill="{KURS}"/>')

    legende = [("Kurs", KURS), ("50-Tage-Linie", SMA50), ("200-Tage-Linie", SMA200)]
    lx = L + 4
    for text, farbe in legende:
        teile.append(f'<rect x="{lx}" y="{O + 2}" width="12" height="3" rx="1.5" fill="{farbe}"/>'
                     f'<text x="{lx + 18}" y="{O + 9}" fill="{GRAU}">{text}</text>')
        lx += 36 + len(text) * 8.5
    teile.append("</svg>")
    return "".join(teile)


def schreibe_alle(kandidaten: list[dict], kurse: dict, ordner: Path) -> None:
    """Schreibt für jeden Kandidaten ein Bild und löscht Bilder von Aktien, die nicht mehr dabei sind."""
    ordner.mkdir(parents=True, exist_ok=True)
    aktuell = set()
    for k in kandidaten:
        datei = ordner / f"{k['ticker'].replace('^', '')}.svg"
        datei.write_text(zeichne(kurse[k["ticker"]], k["stop"]), encoding="utf-8")
        aktuell.add(datei.name)
    for alt in ordner.glob("*.svg"):
        if alt.name not in aktuell:
            alt.unlink()
