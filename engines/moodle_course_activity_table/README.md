# Moodle Course Activity Table – Analytic Engine

Liefert pro Kurs eine **Ergebnistabelle** "Zugriffe je Aktivitätstyp" und ist damit das Gegenstück
zur Dashboard-Kachel `<polaris-result-table>` (Paket `tiles/result-table` im Moodle-Plugin
`local_polaris_rwth`). Die anderen Engines hier speichern Zähler und Zeitfenster, diese speichert
ihr Ergebnis direkt im Tabellenformat des Herstellers (`headers` + `content`).

Gebaut als Beispiel dafür, wie eine Engine eine Tabelle erzeugt, damit andere Hochschulen den Weg
"Analyse → Tabelle in der Kachel" nachbauen können.

## Ergebnis je Kurs (`course_<id>`)

Eine Tabelle (Datenvertrag: Herstellerdoku `result_table.md`) mit vier Spalten, sortiert nach Zugriffen
absteigend, eine Zeile je Aktivitätstyp:

| Spalte | Typ | Inhalt |
| --- | --- | --- |
| Aktivitätstyp | text (de/en) | z. B. Datei, Test, Aufgabe, Forum (Anzeigenamen in `ACTIVITY_LABELS`) |
| Zugriffe | number | Anzahl Zugriffe von Studierenden |
| Anteil (%) | number | Anteil an allen Zugriffen des Kurses, eine Nachkommastelle |
| Letzter Zugriff | date | letzter Tag mit einem Zugriff (UTC) |

Zusätzlich liegt unter `_state` der Rohzustand (`counts`, `last_seen`). Das ist **nicht** Teil des
Tabellenvertrags, die Komponente ignoriert es (geprüft). Die Engine rechnet damit beim nächsten Lauf
inkrementell weiter, statt Zähler aus Tabellenzellen zurückzulesen. Im Ergebnis stehen nur
aggregierte Zahlen, keine Personendaten.

## Welche Statements zählen

- Verb `accessed`,
- Aktivitätstypen aus `ACTIVITY_LABELS` (Lernmaterialien: Buch, Datei, Link, Textseite, Verzeichnis;
  Aktivitäten: Test, Aufgabe, Forum, Lektion, H5P, SCORM, Workshop, Glossar, Wiki),
- nur Studierende (`--include-non-students` zählt alle Rollen),
- Statement muss einem Kurs zugeordnet sein (`contextActivities.grouping`) und einen Zeitstempel haben.

## Ausführen / Testen

```bash
pip install -r requirements.txt
python -m unittest discover tests          # 18 Tests
python main.py <dummy-token> <dummy-url> --local-file <statements.json>   # ohne API
```

Der lokale Lauf schreibt `result_course_<id>.json` neben die Eingabedatei. Argumente und weiteres
Vorgehen wie in [`../DEPLOYMENT.md`](../DEPLOYMENT.md). `--fresh-start` verwirft nur den Checkpoint,
nicht die gespeicherten Ergebnisse, und zählt dadurch doppelt (wie bei den anderen Engines).
Sauberer Neustart: `--reset-server`, danach ein normaler Lauf.

## Deployment (zusätzlich zu `DEPLOYMENT.md`)

1. In Polaris einen Analytics-Token mit dem Namen **`moodle_course_activity_table`** anlegen
   (= `ENGINE_NAME` in `main.py`) und das Verb `accessed` für den Provider freischalten.
2. In `engine_scheduler/docker-compose.yml` den Service `moodle_course_activity_table_engine` nach
   dem Muster der anderen eintragen (Token aus `.env`: `MOODLE_COURSE_ACTIVITY_TABLE_TOKEN`).
3. Im Moodle-Plugin die Engine in der Einstellung `teachers_analytics_engines` ergänzen, damit das
   Visualisierungs-Token sie einschließt. Die Kachel (`tiles/result-table`) findet die Tabelle dann
   im Ergebnis von selbst.

## Getestet / nicht getestet

- Getestet: 18 Unit-Tests (Zählen, Filter, Sortierung, letzter Zugriff, Tabellenvertrag,
  inkrementelles Weiterrechnen). Lokaler Lauf mit den 58.252 Beispiel-Statements aus
  `moodle_course_engagement_overview/data`: die Zählung für Kurs 2 ist **identisch** zu
  `activity_type_counts` der bestehenden Engine. Das Ergebnis wurde in der echten Kachel angezeigt
  (Zahlen-/Datumsformat, Paginierung, Export-Buttons).
- Getestet (live, 07.10.2026): Lauf gegen eine Rights Engine (Token in Polaris, Verb `accessed`
  freigeschaltet): 54.873 Statements verarbeitet, Ergebnisse für zwei Kurse per `store-result` gespeichert
  und über Visualisierungs-Token und Proxy in der Kachel angezeigt. Ohne Freischaltung des Verbs läuft die Engine ohne Fehler durch, aber mit
  `Loaded 0 statements`.
- Nicht getestet: Docker-Build, Betrieb im `engine_scheduler`.
