# Aktien-Screener

Sucht jeden Werktag automatisch nach Aktien im stabilen Aufwärtstrend und schreibt eine Rangliste.

**→ [Aktuelle Kandidaten ansehen](ERGEBNISSE.md)**

Der Screener liefert Kandidaten, die festen Regeln entsprechen. Er gibt keine Kauf-Empfehlung
und kann nicht vorhersagen, wie es weitergeht. Ob und wann du einsteigst, entscheidest du.

## Was passiert automatisch?

- **Montag bis Freitag um 22:30 UTC** (23:30 Uhr Winterzeit, 00:30 Uhr Sommerzeit) startet GitHub den Screener.
- Er lädt die Tageskurse von rund 600 Aktien (S&P 500, Nasdaq 100, DAX, MDAX) von Yahoo Finance.
- Er prüft jede Aktie gegen die Regeln unten und sortiert die Treffer.
- Er speichert das Ergebnis in [`ERGEBNISSE.md`](ERGEBNISSE.md) und fürs Dashboard in `docs/data/latest.json`.
- Er zeichnet für jeden Kandidaten ein Kursbild (6 Monate, mit 50- und 200-Tage-Linie und Stop).
- Montags aktualisiert er zusätzlich die Aktienlisten von S&P 500, Nasdaq 100 und DAX.

Schlägt ein Lauf fehl (zum Beispiel weil Yahoo gerade keine Daten liefert), bleibt die letzte
Liste unverändert und GitHub schickt dir in der Regel eine E-Mail.

## Die Regeln

Eine Aktie landet nur auf der Liste, wenn sie **alle** Regeln erfüllt:

| Regel | Standardwert |
|:--|:--|
| Kurs über der 50-Tage-Linie, diese über der 200-Tage-Linie, 200-Tage-Linie steigt | fest |
| Höchstens so weit unter dem 52-Wochen-Hoch | 15 % |
| Mindest-Anstieg in 3 Monaten | +15 % |
| Mindest-Anstieg im letzten Monat | 0 % |
| Gleichmäßigkeit des Anstiegs (0 bis 1) | mindestens 0,6 |
| Kein einzelner Tag mit mehr Kursgewinn als | +15 % |
| Durchschnittlicher Handelsumsatz pro Tag | USA 20 Mio. USD, Deutschland 2 Mio. EUR |
| Übliche Tagesschwankung mindestens | 0,8 % |

Die Reihenfolge ergibt sich aus **Trendstärke × Gleichmäßigkeit** der letzten 90 Handelstage.

Dazu kommt pro Markt eine **Marktampel**: Sie zeigt, ob der Index selbst im Aufwärtstrend ist.
Bei Gelb oder Rot haben Long-Trades tendenziell Gegenwind.

## Einstellungen ändern

Alle Werte stehen in [`config.yaml`](config.yaml). Auf GitHub: Datei öffnen, Stift-Symbol,
Zahl ändern, „Commit changes“. Beim nächsten Lauf gilt der neue Wert.

Eigene Aktien ergänzt du dort unter `eigene_ticker` mit dem Yahoo-Kürzel, zum Beispiel `"RHM.DE"`.

## Screener sofort starten

Auf GitHub: Reiter **Actions** → links **Aktien-Screener** → **Run workflow**.
Nach etwa drei Minuten ist die Liste aktualisiert.

## Dashboard einschalten (optional)

Das Dashboard zeigt die Liste als Karten mit Kursbild und rechnet die Positionsgröße aus.
Pro Aktie lässt sich der heutige Kursverlauf von TradingView einblenden. Aktienkurse sind dort
aus Lizenzgründen verzögert (meist 15 Minuten). Echtzeitkurse zeigt dir dein Broker.
Einmalig aktivieren: **Settings → Pages → Source: „Deploy from a branch“ → Branch `main`, Ordner `/docs` → Save**.
Danach ist es unter `https://samvisual.github.io/aktien-screener/` erreichbar.

Bei einem privaten Repo braucht GitHub Pages einen bezahlten GitHub-Tarif. Die Seite ist außerdem
öffentlich abrufbar, auch wenn das Repo privat ist. `ERGEBNISSE.md` funktioniert immer.

## Grenzen

- **Kursdaten:** Yahoo Finance ist kostenlos, aber inoffiziell. Einzelne Tage können fehlen oder falsch sein.
  Prüfe den Kurs vor einem Trade bei deinem Broker.
- **MDAX-Liste:** Sie wird von Hand gepflegt (Stand Dezember 2026) und aktualisiert sich nicht selbst.
- **Kein Backtest:** Die Regeln sind gängige Trendfolge-Kriterien. Ob sie dir Gewinn bringen, ist nicht belegt.
  `docs/data/verlauf.csv` speichert alle Kandidaten mit Datum und Kurs, damit sich das später auswerten lässt.
- **Stop-Vorschlag:** Er ergibt sich rein rechnerisch aus der Tagesschwankung. Kurslücken über Nacht
  können darunter liegen.

## Aufbau

| Datei | Zweck |
|:--|:--|
| `config.yaml` | Alle Einstellungen |
| `run.py` | Startet einen Lauf |
| `screener/` | Rechenlogik (Kurse laden, Kennzahlen, Filter, Bericht) |
| `data/universum.csv` | Liste der geprüften Aktien |
| `ERGEBNISSE.md` | Aktuelle Rangliste |
| `docs/` | Dashboard, Ergebnisdaten und Kursbilder (`docs/charts/`) |
| `tests/` | Automatische Prüfung der Rechenlogik |
| `.github/workflows/screener.yml` | Zeitplan für den automatischen Lauf |
