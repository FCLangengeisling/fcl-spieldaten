# FCL Spieldaten

Öffentliche Spieldaten der Erwachsenen-Teams des FC Langengeisling 1920 e.V.
(Herren I bis III, Damen I und II): Spielplan, Ergebnisse, Tabellen und Kader.

- **Quelle:** [FuPa](https://www.fupa.net), öffentlich einsehbare Seiten.
- **Aktualisierung:** automatisch über GitHub Actions (täglich, am Wochenende alle zwei Stunden).
  Sofort: Reiter „Actions“ → „Spieldaten abgleichen“ → „Run workflow“.
- **Nutzung:** Die Website lädt `daten.json` direkt
  (`https://raw.githubusercontent.com/FCLangengeisling/fcl-spieldaten/main/daten.json`).
  Fällt der Abgleich aus, zeigt die Website den zuletzt gespeicherten Stand.

## Dateien

| Datei | Inhalt |
|---|---|
| `daten.json` | Kompakt für die Website: `teams` (nach Slug, mit Tabelle und Kader) und `spiele` (alle Spiele mit Team-Slug) |
| `roh.json` | Vollständige Rohdaten, Eingabe für den Abgleich mit dem Framer-CMS |
| `scripts/fupa_fetch.py` | Abrufskript (nur Python-Standardbibliothek und `curl`) |

Tabellenzonen (`zone`): `up1` Aufstieg, `up2` Relegation Aufstieg, `down1` Relegation Abstieg, `down2` Abstieg.
