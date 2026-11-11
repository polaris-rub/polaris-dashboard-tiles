# Dynexite + Moodle Kohortenvergleich – Analytic Engine

Verknüpft pro Studierendem die Moodle-Aktivität mit den Prüfungsergebnissen aus Dynexite und teilt die
Studierenden eines Kurses nach ihrer Moodle-Aktivität in drei gleich große Gruppen (niedrig / mittel / hoch).
Je Gruppe: durchschnittliches Klausurergebnis, Anteil bestanden, Anteil nicht angetreten, Zwischentest-Durchschnitt.
Dazu je Person ein anonymer Punkt (Moodle-Aktivität, Klausur, Zwischentest) für das Streudiagramm.

Erste Engine, die **zwei Quellsysteme** zusammenführt. Verbindung ist das Polaris-Pseudonym des Actors.

## Eingaben

| Quelle | Statements | Verwendet |
| --- | --- | --- |
| Moodle | `accessed` auf Engagement-Typen (Liste wie in den anderen Engines), Rolle `student` | Zähler je Tag und Person |
| Dynexite | `started` und `graded` auf `blueprint-attempt` | Antritt und Punkte (`score-raw-closed`); Name, Typ, Start und Maximalpunkte der Prüfung aus dem `blueprint` im `grouping` |

Die Zuordnung Dynexite-Kurs → Moodle-Kurs kommt aus der Extension `https://polaris.invalid/definitions/moodle-course`
am Dynexite-Kurs (URL mit `?id=<Moodle-Kurs-ID>`). **ANNAHME:** Das ist ein Mittel der synthetischen Testdaten.
Echte Dynexite-Daten der RWTH haben diese Extension nicht; wie der Bezug dort entsteht, ist eine offene RWTH-Frage.
Ohne Zuordnung werden Dynexite-Statements ignoriert.

Der Student-Key ist die `mbox` ohne `mailto:` (Polaris-Pseudonym `<id>-polaris-id@polaris.com`), sonst `account.name`.
Im LRS tragen Moodle-Statements beides, Dynexite-Statements nur die `mbox`; die Verknüpfung klappt deshalb nur über die
`mbox`.

## Ergebnis-Kontexte je Kurs

- `state_<moodle-kurs-id>`: interner Zustand je Studierendem (Moodle-Tage, Prüfungsergebnisse). Personenbezogen
  (pseudonym), nicht für die Anzeige gedacht.
- `course_<moodle-kurs-id>`: fertige Auswertung **ohne Personenbezug**, das liest die Kachel.

```json
{
  "status": "ok",
  "n_students": 108,
  "final_exam":   {"id": "bp-3-2", "name": "Klausur …", "start": "2026-07-30T09:00:00+02:00", "max": 50},
  "midterm_exam": {"id": "bp-3-1", "name": "Zwischentest …", "start": "…", "max": 28},
  "activity_basis": "before_exam",
  "activity_cutoff": "2026-07-30",
  "thresholds": {"t1": 42, "t2": 231},
  "pass_ratio": 0.5,
  "cohorts": [
    {"key": "niedrig", "n": 36, "activity_min": 0, "activity_max": 42, "attended": 24,
     "final_mean_pct": 59, "passed_pct": 67, "no_show_pct": 33, "midterm_mean_pct": 59}
  ],
  "points": [{"m": 211, "k": 44.0, "z": 57.1, "c": 1}],
  "midterm_final_r": 0.33,
  "n_both": 77,
  "last_updated": "2026-10-28T09:50:37+00:00"
}
```

`status` ist `ok`, `no_exam_data` (keine Prüfung mit Start und Maximalpunkten), `too_few_students` (weniger als 15)
oder `cohorts_too_small` (die Aktivität trennt nicht in drei Gruppen mit je mindestens 5 Personen). Dann fehlen
`cohorts` und `points`.

## Wie gerechnet wird

- **Klausur** = späteste beaufsichtigte Prüfung (`supervised exam`), sonst die späteste. **Zwischentest** = späteste
  andere Prüfung vor der Klausur.
- **Aktivität** = Moodle-Ereignisse vor dem Klausurtag (`activity_basis: "before_exam"`). Reichen sie nicht für drei
  Gruppen, wird die gesamte Aktivität gezählt (`"total"`) und das im Ergebnis vermerkt. In den Demodaten greift der
  Rückfall: Die Moodle-Aktivität stammt aus August bis Oktober, die synthetische Klausur liegt am 30.07.
- **Gruppen** = Terzile der Aktivität; Gruppengrenzen in `thresholds`.
- **Bestanden** = mindestens `pass_ratio` (50 %) der Punkte, bezogen auf die Angetretenen mit Ergebnis.
  **Nicht angetreten** = kein `started` und kein Ergebnis zur Klausur, bezogen auf die ganze Gruppe.
- Aufgenommen wird jede Person, die in Moodle **oder** Dynexite im Kurs vorkommt.
- **Datenschutz:** `points` enthält keine Kennung und ist nach Aktivität sortiert; Gruppen unter 5 Personen werden
  nicht ausgewiesen. Dieselbe Pseudonymisierung wie bei `moodle_student_engagement_risk`.
- Die Auswertung wird einmal je Lauf berechnet (`finalize`), nicht je Statement.

## Kachel

`moodle_tools/polaris_rwth/tiles/cohort-compare/` (`<polaris-cohort-compare>`), mit PDF „Didaktische Hinweise“.
Im Dashboard-Template (`dashboards.mustache`, Schlüssel `cohort_compare`).

## Ausführen / Testen

Basis-Kommandos und Deployment: siehe [`../DEPLOYMENT.md`](../DEPLOYMENT.md).

```bash
python main.py dummy dummy --local-file moodle.json,dynexite.json
python -m unittest discover tests
```

`--local-file` nimmt eine oder mehrere (durch Komma getrennte) JSON-Dateien; Ergebnisse landen als
`result_<kontext>.json` neben der ersten Datei. Die Statements werden nach Zeit sortiert, wie bei der API.

## Einrichtung auf dem Server (Stand der Prüfung 28.10.2026, noch nichts umgesetzt)

Pro Polaris-Instanz (jede Instanz hat eine eigene Rights-Engine-Datenbank und einen eigenen Scheduler; Tokens
werden nicht zwischen Instanzen kopiert):

1. **Analytics-Token anlegen** (Polaris-Admin, Reiter für Engines), Name `dynexite_moodle_cohorts` – der Name muss
   `ENGINE_NAME` entsprechen. Art wie `moodle_student_engagement_risk` (`custom`) oder wie die Skript-Engines.
2. **Verben freischalten** (Tabelle `AnalyticsTokenVerb`, je Provider): `lms/verbs/accessed` von den Moodle-Providern
   (ids 1 und 2, wie bei `moodle_course_activity_table`) und `assessment/verbs/started` und `assessment/verbs/graded`
   vom Dynexite-Provider (id 5). Der Verb-Filter gilt global (`SCOPE_PROVIDER_DATA_BY_SOURCE_SYSTEM` nicht gesetzt).
3. **Engine-Checkout** in das Verzeichnis, aus dem der Scheduler die Engine-Images baut (`<engine-verzeichnis>/dynexite_moodle_cohorts`).
4. **Service im `docker-compose.yml`** des `engine_scheduler` ergänzen (Muster der vier vorhandenen Engines) und den
   Analytics-Token in dessen `.env` eintragen. Token nie in Notizen oder Git.
5. **Plugin-Einstellung** `teachers_analytics_engines` in Moodle um `dynexite_moodle_cohorts` ergänzen
   (kommaseparierte Liste, je Moodle-Instanz). Danach holt das Plugin den Visualisierungs-Token mit dieser Engine.
6. Ersten Lauf beobachten: Ergebnis `course_3` muss entstehen, Kachel muss Daten zeigen.

Randbedingungen:
- Die Dynexite-Verbgruppe 10 ist nicht einwilligungspflichtig, die Moodle-Gruppen teils schon: Die Engine sieht nur,
  was ihr Token liefern darf (wie die anderen Engines).
- Der Visualisierungs-Token ist auf `course_<id>` begrenzt (`context_id` im Plugin, `polaris_api.php`); `state_<id>`
  liegt in einem anderen Kontext. Beim ersten Lauf prüfen, dass die Kachel nur `course_<id>` erhält.
- Ein Ergebnis-Body darf höchstens 14 MB groß sein (`MAX_BODY_SIZE`). `state_<id>` braucht etwa 1,1 KB je
  Studierendem, das reicht für rund 12.000 Studierende je Kurs. Für größere Kurse müsste der Zustand verdichtet
  werden (Wochen statt Tage).

## Offen

- Zuordnung Dynexite-Kurs → Moodle-Kurs bei echten Daten (siehe oben).
- Bei mehreren Polaris-Instanzen prüfen, dass die Verb-IDs der Provider übereinstimmen (die Rights-Engine-Datenbanken
  sind getrennt).
