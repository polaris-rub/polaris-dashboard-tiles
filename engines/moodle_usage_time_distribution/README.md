# Moodle Usage Time Distribution Engine

Diese Engine wertet xAPI-`accessed`-Events aus Moodle aus, **pro Plattform statt pro Kurs**, und
beantwortet zwei Fragen:

1. **An welchen Wochentagen wird am meisten zugegriffen?**
2. **Wie verteilt sich die Nutzung über den Tag (Uhrzeit), insbesondere Tag vs. Nacht?**

Sie ist bewusst analog zu `moodle_course_activity_overview` und `moodle_course_material_overview`
aufgebaut (gleiches `vendor/engine_utils`-Framework, gleiches Docker-/CI-Setup), da Zugriffszeiten
ein plattformweites Muster sind.

---

## Overview

Die Engine liest xAPI-Statements vom Typ `accessed` (Moodle) und aggregiert sie zu:

- Verteilung der Besuche über die Wochentage (Montag–Sonntag)
- Verteilung der Besuche über die Stunden des Tages (0–23 Uhr)
- Tag/Nacht-Aufteilung (Tag = 06:00–21:59 Uhr, Nacht = 22:00–05:59 Uhr, konfigurierbar über
  `DAY_START_HOUR` / `NIGHT_START_HOUR` in `main.py`)
- den bisher meistbesuchten Wochentag und die meistbesuchte Stunde

Ausgewertet wird die **im Statement enthaltene Ortszeit** (der Zeitzonen-Offset im `timestamp`-Feld),
nicht UTC — für die Frage "Tag oder Nacht" zählt die Uhrzeit der Nutzenden vor Ort, nicht die
Weltzeit.

---

## Example Output

Ergebnis für die Plattform "Moodle", gespeichert unter der Kontext-ID `platform_moodle_usage_time`:

```json
{
  "total_visits": 15234,
  "weekday_distribution": {
    "Montag": 2100, "Dienstag": 2400, "Mittwoch": 2600, "Donnerstag": 2300,
    "Freitag": 1900, "Samstag": 1800, "Sonntag": 2134
  },
  "hourly_distribution": [12, 5, 3, 2, 1, 4, 20, 145, 320, 410, 380, 290, 260,
                           510, 620, 340, 210, 180, 150, 120, 90, 60, 30, 18],
  "day_night": { "day": 12980, "night": 2254, "day_share": 0.852 },
  "busiest_weekday": "Mittwoch",
  "busiest_hour": 14,
  "last_updated": "2026-07-17T10:25:49.599926+02:00"
}
```

`hourly_distribution` hat 24 Einträge, Index = Stunde (0 = 00:00–00:59 Uhr, ..., 23 = 23:00–23:59 Uhr).

---

## Welche Dashboard-Kachel das nutzt

**Aktuell keine.** Keine Kachel in `moodle_tools/polaris_rwth/templates/dashboards.mustache`
liest `result.moodle_usage_time_distribution` oder die Kontext-ID
`platform_<plattform>_usage_time`. Die Engine läuft und produziert Ergebnisse
(falls im `engine_scheduler` aktiv), aber ohne Dashboard-Anbindung sind sie aktuell nirgends
sichtbar. Falls das gewollt ist (z. B. nur für spätere Nutzung vorbereitet), wäre ein
kurzer Hinweis hier sinnvoll; falls nicht, fehlt noch eine Kachel dafür.

## Input Data (xAPI Statements)

Erwartet werden Statements wie in `data/example_statements.json`, z. B.:

```json
{
  "verb": { "id": "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/accessed" },
  "timestamp": "2025-10-29T14:30:00+01:00",
  "context": {
    "platform": "Moodle",
    "extensions": {
      "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles": "student"
    }
  }
}
```

Standardmäßig werden nur Statements berücksichtigt mit:

- `verb.id` = `.../verbs/accessed`
- `context.platform` = `Moodle`
- Rolle `student` (mit `--include-non-students` werden auch andere Rollen gezählt)

---

## Output Structure

Ein Ergebnis-Dokument pro Plattform, unter der Kontext-ID:

```
platform_<plattform>_usage_time
```

z. B. `platform_moodle_usage_time`. Der zentrale Checkpoint (`central_checkpoint`) merkt sich den
zuletzt verarbeiteten Statement-Cursor sowie die Liste bekannter Plattform-Keys, damit ein
Neustart nicht bei Null beginnt (siehe `vendor/engine_utils/checkpoint_service.py`).

---

## Ausführen / Testen / Deployment

Basis-Kommandos, gemeinsame Argumente und Deployment-Schritte: siehe
[`../DEPLOYMENT.md`](../DEPLOYMENT.md) (gilt für alle Engines hier) — inklusive `--local-file`
für lokales Testen ohne echte API, genau wie bei den anderen Engines.

Zusätzlich zu den in `DEPLOYMENT.md` beschriebenen Basis-Argumenten hat diese Engine:
`--include-non-students` (zählt auch Nicht-Studierenden-Rollen mit). Kein `--loop-seconds`
(kein Dauerbetriebsmodus).

## Tests

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

---

## Folder Structure

```
moodle_usage_time_distribution/
├── main.py                     # Engine-Logik (Filter, Aggregation, CLI)
├── Dockerfile                  # python:3.12-alpine, gleich wie bestehende Engines
├── requirements.txt
├── data/
│   └── example_statements.json # synthetische Testdaten (107 Statements)
├── tests/
│   └── test_main.py            # 16 Unit-Tests für Filter-/Zeit-/Aggregationslogik
├── vendor/
│   └── engine_utils/           # vendortes Utility-Paket (Pagination, Checkpointing, API-Client)
└── results/                    # lokale Testergebnisse (nicht für Produktivbetrieb relevant)
```


---

## Troubleshooting

| Fehler | Ursache | Lösung |
| --- | --- | --- |
| `403 Client Error: Forbidden` | Token ungültig oder nicht autorisiert | API-Credentials prüfen |
| Leeres Ergebnis trotz erfolgreichem Lauf | Filter zu eng (falsches `context.platform` oder Rolle) oder keine `accessed`-Statements im Zeitraum | Filter mit dem Debugger im visuellen Editor testen, Statement-Verlauf im Dashboard prüfen |
| `busiest_weekday` / `busiest_hour` sind `null` | Noch keine Statements verarbeitet | Erwartungsgemäß bei leerem Ergebnis |

---

## Extending

Mögliche Erweiterungen:

- Zusätzliche Granularität pro Kurs statt nur pro Plattform (analog `moodle_course_activity_overview`)
- Konfigurierbare Tag-/Nachtgrenzen per CLI-Argument statt fester Konstanten
- Eigene Wochen-/Semestersicht wie in `moodle_course_activity_overview`
