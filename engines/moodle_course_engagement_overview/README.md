# Moodle Course Engagement Overview – Analytic Engine

Verarbeitet xAPI-`accessed`-Statements aus Moodle und berechnet je Kurs, **wann** Studierende
tatsächlich lernen bzw. mit dem Kurs interagieren – nicht nur *wie oft*.

## Warum diese Engine

Die meisten bestehenden Moodle-Engines im Projekt (z. B. `moodle_course_material_overview`)
zählen Zugriffe (heute/letzte 7 Tage/gesamt). Diese Engine ergänzt das um die zeitliche
Verteilung: zu welcher Tagesstunde und an welchem Wochentag Studierende aktiv sind, ob
Wochenend- oder Abendarbeit überwiegt. Das ist z. B. relevant für die Frage, ob Lehrende
Sprechstunden/Foren-Reaktionszeiten an die tatsächlichen Lernzeiten anpassen sollten.

## Ergebnis je Kurs (`course_<id>`)

```json
{
  "activity_by_hour": [0, 0, 1, 3, "...23 Werte..."],
  "activity_by_weekday": [12, 8, 15, 20, 18, 4, 2],
  "activity_heatmap": [["...24 Werte..."], "...7 Zeilen (0=Mo … 6=So)..."],
  "views": {"today": 3, "yesterday": 12, "last_7_days": 88, "since_course_begin": 1204},
  "peak_hour": 14,
  "peak_weekday": "Wed",
  "weekend_activity_pct": 8.5,
  "evening_vs_daytime_ratio": 0.42,
  "last_seen": "2026-07-15T21:40:12+00:00"
}
```

`activity_heatmap` ist die Kreuztabelle aus `activity_by_weekday` (Zeilen) × `activity_by_hour`
(Spalten) – `activity_heatmap[weekday][hour]`, 7×24 Zähler. `activity_by_hour`/`activity_by_weekday`
bleiben als Randverteilungen erhalten (werden intern für `peak_hour`/`peak_weekday`/
`weekend_activity_pct`/`evening_vs_daytime_ratio` genutzt). Kein Dashboard-Widget liest diese
beiden Felder direkt.

**Wichtig:** Der Context-ID `course_<id>` muss exakt zu dem `context_id` passen, den der
Moodle-Plugin-Client beim Erzeugen des Visualisierungs-Tokens sendet (`'course_' . $courseid` in
`polaris_api.php`, ohne Suffix). Der `/api/v1/provider/result`-Endpoint (den das Moodle-Dashboard
nutzt) filtert Ergebnisse exakt nach diesem `context_id` – ein abweichendes Suffix (z. B. früher
`course_<id>_raw_results`) führt dazu, dass das Ergebnis dort nie gefunden wird, obwohl es korrekt
gespeichert ist und über `/api/v1/provider/results` (Plural) weiterhin abrufbar bleibt.

## Welche Dashboard-Kacheln das nutzen

Sechs Kacheln lesen `result.moodle_course_activity_over_time` aus
(`moodle_tools/polaris_rwth/templates/dashboards.mustache`):

**Wichtig zum Lesen der Tabelle:** `data-widget-key` ist **kein Feld aus den Ergebnisdaten** und
taucht in der obigen JSON nirgends auf. Es ist nur eine HTML-Kennzeichnung der jeweiligen Kachel
im Dashboard-Template selbst (`<div data-widget-key="live_demo" ...>`), damit das Dashboard
Kacheln ein-/ausblenden und umsortieren kann — unabhängig von den Daten. Jede Kachel holt sich das
komplette JSON-Ergebnis und pickt sich daraus im JavaScript das in der letzten Spalte genannte
Feld heraus; es gibt keine Verbindung zwischen `data-widget-key` und einem gleichnamigen
JSON-Schlüssel.

| Kachel | `data-widget-key` | Genutztes Feld |
|---|---|---|
| Live-Demo | `live_demo` | `today` (Zugriffe je Wochentag/Stunde heute) |
| Zeitpunkte der Lernaktivität (Heatmap) | `heatmap` | `activity_heatmap`/`activity_by_hour`/`activity_by_weekday` (Lit-Component `ActivityTimeOverviewComponent.js`, Teil von `shared/dist/polaris.js`) |
| Zeitpunkte der Lernaktivität (Kennzahlen) | `activity_time_stats` | `weekend_activity_pct`, `evening_vs_daytime_ratio` |
| Modulnutzung | `module_usage` | `activity_type_counts` (je Zeitfenster, per Dropdown wählbar) |
| Lernaktivitäten | `verb_usage` | `verb_counts` + `activity_type_counts` (je Zeitfenster) |
| Quiz-Abschlussquote | `quiz_completion` | `verb_counts.total.started` / `.submitted` |

`weekend_activity_pct`/`evening_vs_daytime_ratio` existieren im Engine-Ergebnis selbst nur als
EIN globaler Wert (unabhängig vom Zeitfenster). Die Kennzahlen-Kachel hat aber ein eigenes
Zeitfenster-Dropdown (Heute/Gestern/Letzte 7/30 Tage/12 Monate/Gesamt) und berechnet beide Werte
clientseitig neu aus den `total`/`today`/`yesterday`/...-Rohdaten, die die Engine für die
Heatmap-Kachel ohnehin schon mitliefert (siehe `dashboards.mustache`, `computeStats()`) —
kein neuer Engine-Code nötig.

## Gezählte Aktivitätstypen

Verb `accessed` auf: Book, Resource, URL, Page, Folder, Quiz, Assign, Forum, Lesson, H5P,
SCORM, Workshop, Glossary, Wiki (siehe `ENGAGEMENT_TYPES` in `main.py`).

Gefiltert auf `context.platform == "Moodle"` und Rolle `student` (per `--include-non-students`
abschaltbar).

## Ausführen / Testen / Deployment

Basis-Kommandos, gemeinsame Argumente und Deployment-Schritte: siehe
[`../DEPLOYMENT.md`](../DEPLOYMENT.md) (gilt für alle Engines hier).

Zusätzlich zu den dort beschriebenen Basis-Argumenten hat diese Engine: `--include-non-students`
(zählt auch Nicht-Studierenden-Rollen mit).

## Tests

```bash
python -m unittest discover tests
```

`scripts/setup_dev.sh` richtet einen Git-Pre-Push-Hook ein, der die Tests vor jedem Push
automatisch ausführt.
