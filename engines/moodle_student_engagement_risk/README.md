# Moodle Student Engagement Risk – Analytic Engine

Verarbeitet xAPI-`accessed`-Statements aus Moodle und markiert je Kurs Studierende, deren
Aktivität in den letzten 7 Tagen deutlich unter ihrem eigenen historischen Schnitt liegt.

## Warum diese Engine

Die Datenquelle ist dieselbe wie überall (`accessed`-Statements) – der Unterschied liegt in der
Auswertung. Ein nackter Zähler (heute/letzte 7 Tage/gesamt) liefert nur eine Zahl ohne
Vergleichswert – ob "12 Zugriffe diese Woche" viel oder wenig ist, weiß man ohne Referenz nicht.
Diese Engine führt dafür pro pseudonymisiertem Studierendem eine laufende Historie und vergleicht die letzte Woche
mit dem eigenen bisherigen Durchschnitt – nicht mit anderen Studierenden.

## Wie „auffällig“ bestimmt wird (Heuristik, illustrativ – nicht empirisch validiert)

Pro Studierendem: `baseline_per_week` = Aktivität vor den letzten 7 Tagen, geteilt durch die
Anzahl beobachteter Wochen davor. `ratio` = `recent_7_days_count / baseline_per_week`.
`flagged = True`, wenn `ratio < RISK_RATIO_THRESHOLD` (0.3).

Zwei Sicherheitsschranken, damit das nicht falsch anschlägt:
- `MIN_OBSERVATION_WEEKS` (2.0): brandneue Studierende ohne genug Historie werden nicht bewertet.
- `MIN_BASELINE_PER_WEEK` (0.5): wer ohnehin kaum aktiv war, kann nicht „einbrechen“.

Ohne diese Schranken wäre `baseline_per_week` bei kurzer Beobachtungszeit oder ohnehin
niedriger Grundaktivität statistisch instabil und würde ständig falsch-positive Treffer
erzeugen.

## Ergebnis je Kurs (`course_<id>`)

```json
{
  "students": {
    "184-polaris-id@polaris.com": {
      "first_seen": "2026-07-10T08:12:03+00:00",
      "last_seen": "2026-08-14T19:44:21+00:00",
      "total_count": 47,
      "recent_7_days_count": 2,
      "baseline_per_week": 6.4,
      "recent_per_week": 2,
      "ratio": 0.31,
      "flagged": false
    }
  },
  "flagged_count": 3,
  "total_students": 42,
  "flagged_pct": 7.1,
  "last_updated": "2026-08-14T19:44:21+00:00"
}
```

Student-Keys sind der von Polaris pseudonymisierte Actor (`mailto:` entfernt) – bei
eingewilligten Nutzern `<polaris-id>-polaris-id@polaris.com`, bei älteren Test-Accounts der
rohe `actor.account.name`.

## Welche Dashboard-Kachel das nutzt

Genau eine: „Aktivitätsrückgang-Erkennung“ (`moodle_tools/polaris_rwth/templates/dashboards.mustache`,
`data-widget-key="risk_text"`, `#polaris-risk-widget`). Sie ist die einzige Kachel, die
`result.moodle_student_engagement_risk` ausliest.

## Wichtig: Was die Dashboard-Kachel tatsächlich zeigt

Die Kachel **nutzt das `flagged`-Feld oben nicht**. Sie berechnet stattdessen im Browser einen
Peer-Vergleich neu: Kursdurchschnitt von `recent_7_days_count` über alle Studierende dieser
Woche, `peerFlagged = recent_7_days_count < avg * 0.3`. Grund: Balkenhöhe
(eigene Aktivität) und Balkenfarbe (auffällig ja/nein) sollen denselben Maßstab nutzen, sonst
gäbe es gleich niedrige Balken in unterschiedlichen Farben.

`flagged`/`baseline_per_week` bleiben trotzdem im Ergebnis gespeichert – für eine mögliche
andere Darstellung (z. B. „seit wann“ statt „im Vergleich zum Kurs“), aktuell aber ungenutzt.

## Gezählte Aktivitätstypen

Verb `accessed` auf: Book, Resource, URL, Page, Folder, Quiz, Assign, Forum, Lesson, H5P,
SCORM, Workshop, Glossary, Wiki (siehe `ENGAGEMENT_TYPES` in `main.py`).

Gefiltert auf Rolle `student` (per `--include-non-students` abschaltbar).

## Ausführen / Testen / Deployment

Basis-Kommandos, gemeinsame Argumente und Deployment-Schritte: siehe
[`../DEPLOYMENT.md`](../DEPLOYMENT.md) (gilt für alle Engines hier).

Zusätzlich zu den dort beschriebenen Basis-Argumenten hat diese Engine: `--include-non-students`
(zählt auch Nicht-Studierenden-Rollen mit), `--loop-seconds N` (Dauerbetrieb statt Einzellauf,
für Live-Demos).

### Demo-Daten seeden (`scripts/generate_semester_demo_data.py`)

Einmaliges Skript, das synthetische Statements direkt in die LRS pusht (nicht Teil des normalen
Engine-Laufs). Braucht das LRS-Auth-Credential als Umgebungsvariable, nie im Code:

```bash
LRS_AUTH_TOKEN=<token> python scripts/generate_semester_demo_data.py
```

## Tests

```bash
python -m unittest discover tests
```
