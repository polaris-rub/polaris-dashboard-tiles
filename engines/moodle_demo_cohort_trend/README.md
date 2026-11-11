# Moodle Demo Cohort Trend – Analytic Engine

Zählt täglich die Aktivität der Demo-Accounts, gruppiert nach
Persona (aktiv/abfallend/inaktiv), und ersetzt damit eine vorher komplett statische,
mit erfundenen Zahlen gebaute Kohorten-Vergleichs-Kachel durch einen echten, täglich
wachsenden Verlauf.

## Warum diese Engine

Nur Demo-Accounts werden gezählt (erkannt an der E-Mail `demoNNNs@<domain>`) – keine
echten Studierenden. Die Kachel bleibt also weiterhin klar als Demo-Auswertung
gekennzeichnet, nur eben mit echten statt erfundenen Werten. Die Persona-Zuordnung
(aktiv/abfallend/inaktiv) ist dieselbe wie in
`demo_account_provisioning/generate_daily_activity.py`, das die zugrunde liegenden
Klicks täglich erzeugt – bei Änderung an der Zuordnung dort auch hier (`persona_for()`
in `main.py`) nachziehen.

**Persona-Zuordnung** (Account-Nummer minus 500):
- `0–59`: aktiv
- `60–84`: abfallend
- `85+`: inaktiv

## Ergebnis je Kurs (`course_<id>`)

```json
{
  "daily": {
    "2026-08-01": {"aktiv": 190, "abfallend": 42, "inaktiv": 8},
    "2026-08-02": {"aktiv": 184, "abfallend": 39, "inaktiv": 6}
  },
  "last_updated": "2026-08-02T21:03:11+00:00"
}
```

`daily` wächst um einen neuen Tageseintrag pro Kampagnentag – kein Rolling Window,
alle bisherigen Tage bleiben erhalten.

## Welche Dashboard-Kachel das nutzt

Genau eine: „Teilnahme im Semesterverlauf“ (`moodle_tools/polaris_rwth/templates/dashboards.mustache`,
`data-widget-key="cohort_trend"`, `#polaris-cohort-trend`). Zeichnet aus `daily` ein
Liniendiagramm (eine Linie je Persona), erwartet mindestens 2 Tage Daten, sonst
Platzhaltertext.

## Gezählte Aktivitätstypen

Verb `accessed` auf: Book, Resource, URL, Page, Folder, Quiz, Assign, Forum, Lesson, H5P,
SCORM, Workshop, Glossary, Wiki (siehe `ENGAGEMENT_TYPES` in `main.py`) – identisch zu
den anderen Engagement-Engines. Keine Rollenfilterung nötig, da ohnehin nur
Demo-Accounts gezählt werden (`extract_demo_account_number()`).

## Ausführen / Testen / Deployment

Basis-Kommandos, gemeinsame Argumente und Deployment-Schritte: siehe
[`../DEPLOYMENT.md`](../DEPLOYMENT.md) (gilt für alle Engines hier).

Zusätzlich zu den dort beschriebenen Basis-Argumenten hat diese Engine: `--loop-seconds N`
(Dauerbetrieb statt Einzellauf, für Live-Demos).

## Tests

```bash
python -m unittest discover tests
```
