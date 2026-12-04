"""Filterregeln und Rangfolge."""
from __future__ import annotations

REGELN = [
    ("trend", "Kurs über 50-Tage-Linie, diese über 200-Tage-Linie, 200-Tage-Linie steigt"),
    ("hoch", "Nah am 52-Wochen-Hoch"),
    ("anstieg_3m", "Genug Anstieg in 3 Monaten"),
    ("anstieg_1m", "Letzter Monat nicht negativ"),
    ("gleichmaessig", "Gleichmäßiger Anstieg"),
    ("kein_sprung", "Kein einzelner Kurssprung"),
    ("umsatz", "Genug Handelsumsatz"),
    ("bewegung", "Kurs bewegt sich noch (kein Stillstand, z. B. nach Übernahmeangebot)"),
]


def pruefe(k: dict, f: dict, min_umsatz_mio: float) -> dict[str, bool]:
    """Gibt je Regel True/False zurück. Eine Aktie ist Kandidat, wenn alles True ist."""
    return {
        "trend": k["kurs"] > k["sma50"] > k["sma200"] and k["sma200_steigt"],
        "hoch": k["abstand_hoch"] <= f["max_abstand_52w_hoch"],
        "anstieg_3m": k["r3m"] >= f["min_anstieg_3_monate"],
        "anstieg_1m": k["r1m"] >= f["min_anstieg_1_monat"],
        "gleichmaessig": k["r2"] >= f["min_gleichmaessigkeit"],
        "kein_sprung": k["max_tagessprung"] <= f["max_tagessprung"],
        "umsatz": k["umsatz_mio"] >= min_umsatz_mio,
        "bewegung": k["atr_pct"] >= f["min_tagesschwankung"],
    }


def rangliste(kandidaten: list[dict], top_n: int) -> list[dict]:
    """Sortiert nach Score (Trendstärke × Gleichmäßigkeit), bester zuerst."""
    sortiert = sorted(kandidaten, key=lambda k: k["score"], reverse=True)[:top_n]
    for i, k in enumerate(sortiert, 1):
        k["rang"] = i
    return sortiert
