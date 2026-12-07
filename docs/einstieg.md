# Polaris-Kacheln für Hochschulen: Einstieg

*[English version: getting-started.md](getting-started.md)*

> [!CAUTION]
> **Prototyp, nicht produktiv.** Forschungs- und Demonstrationscode, ohne Gewährleistung und ohne Support.
> Nicht mit echten Studierendendaten einsetzen, ohne ihn selbst geprüft zu haben.

## Worum geht es

Ein Dashboard für Lehrende, das Learning Analytics aus **Polaris** anzeigt: Aktivität im Kurs, Zeitpunkte der Nutzung, Lernaktivitäten, Teilnahme im Semesterverlauf und mehr.
Die Darstellung besteht aus einzelnen **Kacheln**.
Jede Kachel ist ein eigenständiges Element in reinem JavaScript (ohne Build-Schritt) und kennt weder Moodle noch ILIAS.

Das einbindende System liefert nur zwei Dinge: die Adresse der Polaris-API und eine Funktion, die **serverseitig** ein Visualisierungs-Token holt.

Entstanden ist das Ganze im Projekt [KI:edu.nrw](https://ki-edu-nrw.ruhr-uni-bochum.de/ueber-das-projekt/phase-2/learning-analytics/) an der Ruhr-Universität Bochum und läuft dort in einer Moodle-Demoversion.
Links zu den Demos: <https://polaris-rub.github.io/demo-links/>.
Screenshots aller Kacheln: [`bildstrecke.pdf`](bildstrecke.pdf).

## Was ihr bekommt

Im Ordner `tiles/`:

| Kachel | Zeigt | Engine |
|---|---|---|
| `cohort-trend` | Teilnahme im Semesterverlauf | `moodle_demo_cohort_trend` |
| `activity-level-histogram` | Verteilung der Aktivitätslevel | `moodle_student_engagement_risk` |
| `activity-time-stats` | Wochenend-Anteil, Abend/Tag-Verhältnis | `moodle_course_activity_over_time` |
| `module-usage` | Modulnutzung | `moodle_course_activity_over_time` |
| `verb-usage` | Lernaktivitäten nach Verb | `moodle_course_activity_over_time` |
| `quiz-completion` | Quiz-Abschlussquote | `moodle_course_activity_over_time` |
| `live-demo` | Live-Demo-Klicks | `moodle_course_activity_over_time` |
| `cohort-compare` | Moodle-Aktivität und Klausurerfolg (drei Aktivitäts-Gruppen, Streudiagramm), **Prototyp** | `dynexite_moodle_cohorts` (Moodle **und** Dynexite) |
| `result-table` | Ergebnistabelle (sortier- und filterbar, Export) | beliebige Engine, die `headers` und `content` liefert; Beispiel `moodle_course_activity_table` |
| `survey`, `consent-panel`, `layout-config` | Umfrage, Einwilligungsdialog, "Kacheln anpassen" | keine Engine, rufen Funktionen des einbindenden Systems auf |

Zu jeder Kachel gehört eine `manifest.json` mit Element, benötigter Engine und Ergebnisformat.
Texte gibt es auf Deutsch und Englisch.

Die sechs Engines liegen unter `engines/` (je Engine README, Tests und Dockerfile, gemeinsame Anleitung: [`engines/DEPLOYMENT.md`](../engines/DEPLOYMENT.md)).
Ihre Tests laufen mit `python -m unittest discover -s tests -p "test_*.py"` im Ordner der Engine.

## Was ihr woanders herholen müsst

- **Rights Engine** (das Polaris-Backend) und die **Komponente der Ergebnistabelle** stammen vom Polaris-Hersteller.
  Die Ergebnistabelle braucht Rights Engine ab Version 1.2.0-preview-13.
  - GitLab-Gruppe: <https://git.rwth-aachen.de/groups/polaris>
  - Rights Engine: <https://git.rwth-aachen.de/polaris/rights-engine>
  - Dokumentation: <https://polaris.pages.rwth-aachen.de/rights-engine/>
- **Heatmap** ("Zeitpunkte der Lernaktivität") und **Kursaktivität-Übersicht** sind RWTH-Komponenten und nicht Teil dieses Repos.
  Alle anderen Kacheln laufen auch ohne sie.
- **`engine_utils`** (RWTH Aachen) liegt unverändert in jeder Engine (`vendor/engine_utils`, Herkunft in `VENDORED_INFO.txt`).
  Die Rechte daran bleiben bei der RWTH Aachen und ihren Autorinnen und Autoren.

### Sonderfall: Kachel `cohort-compare` (Moodle und Dynexite)

Die Kachel vergleicht, wie aktiv Studierende in Moodle waren und wie sie in der Klausur abgeschnitten haben.
Die Engine `dynexite_moodle_cohorts` führt dafür **zwei Quellsysteme** zusammen: Moodle-Aktivität und Dynexite-Prüfungsergebnisse, verbunden über das Polaris-Pseudonym.
Das Ergebnis je Kurs hat keinen Personenbezug (drei gleich große Gruppen und anonyme Punkte).
Zur Kachel gehört ein PDF mit didaktischen Hinweisen (Deutsch und Englisch).

Bitte vorher beachten:

- **Prototyp, nur mit synthetischen Testdaten geprüft.** Wie ein Dynexite-Kurs einem Moodle-Kurs zugeordnet wird, ist mit echten Daten **nicht geklärt** (siehe README der Engine).
- Die Engine erwartet das Dynexite-Profil der RWTH (Verben `started` und `graded` auf `blueprint-attempt`).
- Für die Dynexite-Verben gibt es in Polaris noch keinen Einwilligungsdialog. Klärt die Datenschutzfragen vor einem Einsatz.
- Das Ergebnis zeigt einen Zusammenhang und keine Wirkung.

### Sonderfall: Kachel `consent-panel` (Einwilligungsdialog)

Die Kachel zeigt Studierenden den **Einwilligungsdialog** von Polaris (Zustimmen oder Ablehnen je Verbgruppe).
Sie ist nur ein Rahmen um die Webkomponente `<polaris-consent-dialog>` der Rights Engine.
Die Kachel lädt die Komponente von `{apiUrl}/assets/scripts/informed-consent-dialog/` nach, der Inhalt des Dialogs kommt ebenfalls von der Rights Engine.

Das einbindende System liefert drei Funktionen im Block `consent` von `configureHost`:

```js
PolarisTiles.configureHost({
    apiUrl: '…', getToken: …,
    consent: {
        getSession:   () => Promise<{token, expires}|null>,   // kurzlebige, nutzergebundene Session; null = nichts anzeigen
        saveDecision: ({action, groups}) => Promise,          // Entscheidung serverseitig speichern; reject bei Fehler
        reset:        () => Promise                           // optional: Knopf "Zustimmung zurücksetzen (Demo)"
    }
});
```

Warum zweistufig: Der Provider-Token bleibt auf eurem Server.
Euer Server tauscht ihn gegen eine Session für genau diese Person (`getSession`), und auch das Speichern der Entscheidung (`saveDecision`) läuft über euren Server.
Die Kachel selbst ruft Polaris nie mit dem Provider-Token auf.

- Fehlt `consent` oder `getSession`, zeigt die Kachel "in diesem System nicht eingerichtet".
- `reset` ist für **Vorführungen** gedacht. Im Echtbetrieb weglassen, dann erscheint der Knopf nicht.
- Die Moodle-Umsetzung dieser Funktionen gehört zum Plugin der Demoinstallation und ist **nicht** Teil dieses Repos. Eure Hochschule muss sie für das eigene System schreiben.

## Wie alles zusammenhängt

```mermaid
flowchart LR
    A["Lernsystem<br/>(Moodle, ILIAS, ...)"] -->|xAPI-Statements| B["Rights Engine<br/>(Einwilligungen, Zugriff)"]
    B -->|"Statements je Verb"| C["Analytic Engine<br/>rechnet und speichert Ergebnis"]
    C -->|"Ergebnis (store-result)"| B
    B -->|"Ergebnis (mit Visualisierungs-Token)"| D["Kachel im Dashboard"]
    A -.->|"Server holt das Token,<br/>nie der Browser"| D
```

Wichtig: Das Visualisierungs-Token wird **immer serverseitig** geholt und gehört nie ins JavaScript des Browsers.

## In 15 Minuten ausprobieren (ohne Server)

Ein kleines Dashboard mit einer Kachel, das Demodaten im Browser erzeugt und darunter seinen eigenen Quellcode zeigt.
Ihr braucht nur **git**, **Python 3** und einen Browser. Kein Server, kein Token, keine Rights Engine.

**1. Das Repo klonen:**

```bash
git clone https://github.com/polaris-rub/polaris-dashboard-tiles.git
cd polaris-dashboard-tiles
```

**2. In den Ordner `tiles` wechseln und einen lokalen Webserver starten:**

```bash
cd tiles
python3 -m http.server 8765
```

Unter Windows heißt der Befehl meist `py -m http.server 8765`.
Das Fenster mit dem Server offen lassen.

**3. Im Browser öffnen:**

- Deutsch: <http://localhost:8765/examples/minimal-dashboard/index.html>
- Englisch: <http://localhost:8765/examples/minimal-dashboard/index.html?lang=en>

Zu sehen ist die Kachel "Teilnahme im Semesterverlauf" mit Demodaten und darunter der Quellcode der Seite.
Zum Beenden im Terminal Strg+C drücken.

Der Ordner `tiles` muss als Wurzel des Webservers dienen, weil die Seite ihre Skripte relativ lädt (`../../shared/...`).

### Dasselbe als Moodle-Plugin

Das Beispiel `tiles/examples/moodle-minimal/` ist ein vollständiges kleines Moodle-Plugin: Token-Austausch auf dem Server, Rechteprüfung, Seite und Template.
Voraussetzung sind eine laufende Rights Engine und ein Provider-Token.

```bash
cd tiles/examples/moodle-minimal                  # vom Wurzelordner des Repos aus
./build.sh                                        # erzeugt build/polaris_example
cp -R build/polaris_example <moodle>/local/polaris_example
php <moodle>/admin/cli/upgrade.php                # oder: Website-Administration > Benachrichtigungen
```

Danach unter *Website-Administration > Plugins > Lokale Plugins > POLARIS example* die POLARIS-Adresse, den Provider-Token und die Engines eintragen.
Die Seite ruft ihr auf unter `https://<moodle>/local/polaris_example/index.php?id=<Kurs-ID>`.

Das Plugin wurde unter Moodle 4.5 geprüft.
Die fertige Seite wurde nicht mit angemeldeter Sitzung im Browser geprüft.

## In ein echtes System einbauen

Die Schritte stehen ausführlich in der [README der Kacheln](../tiles/README.md), Abschnitt "Einbinden in ein anderes System (Hochschule XY)".
Kurzfassung:

1. **Engine bereitstellen:** Container bauen, im Scheduler eintragen und in Polaris einen Analytics-Token anlegen, dessen Name dem Engine-Namen entspricht.
   Das Verb (zum Beispiel `accessed`) muss für den Token freigeschaltet sein, sonst läuft die Engine ohne Fehler durch und meldet nur `Loaded 0 statements`.
2. **Skripte laden:** `tiles/shared/polaris-tiles.js` und die gewünschte Kachel.
3. **Host konfigurieren:** `PolarisTiles.configureHost({ apiUrl, getToken, language })`, wobei `getToken` auf einen Endpunkt **eures Servers** zeigt.
4. **Kachel ins Markup:** zum Beispiel `<polaris-cohort-trend title="..."></polaris-cohort-trend>`.

Für die **Ergebnistabelle** gibt es ein eigenes Paket: [`tiles/result-table/`](../tiles/result-table/) mit Anleitung, Kachel-Snippet, Proxy-Vorlage und einem Beispiel mit festen Daten.

Die **Engines** baut und betreibt man nach [`engines/DEPLOYMENT.md`](../engines/DEPLOYMENT.md).
Lokal ohne API geht es mit `python main.py --local-file <statements.json> <dummy-token> <dummy-url>`.

## Voraussetzungen

- Ein **LRS** mit xAPI-Statements und eine **Rights Engine** mit eingerichteten Providern und Verbgruppen.
- Die Engines zählen nur Statements im **xAPI-Profil der RWTH Aachen** (Verben, Aktivitätstypen, Rollen).
  Mit anderen Bezeichnern müssen die Konstanten am Anfang der jeweiligen `main.py` angepasst werden, sonst wird nichts gezählt.
- Für `consent-panel`: eine Rights Engine, die den Einwilligungsdialog ausliefert, und die drei Host-Funktionen (siehe oben).
- Für `cohort-compare`: zusätzlich **Dynexite-Statements im selben LRS** (Profil der RWTH).
- Python 3.12 oder neuer für die Engines (laut `engines/DEPLOYMENT.md`), Docker optional.

## Stand und was getestet ist

- **Prototyp, ohne Gewährleistung.** Nicht gehärtet, nicht unter Last getestet, nicht sicherheitsgeprüft.
  Nicht mit echten Studierendendaten einsetzen, ohne den Code selbst zu prüfen.
- **Weiterentwicklung erwünscht.** Ihr dürft das Repo forken und selbst weiterentwickeln (GPL v3 oder später).
- **Getestet:**
  - Betrieb der Kacheln in **Moodle** in einer Demoinstallation an der Ruhr-Universität Bochum.
  - Die Beispiele (HTML-Seite und Moodle-Plugin) und die Unit-Tests der Engines.
  - Die Engine `dynexite_moodle_cohorts` mit der Kachel `cohort-compare`, **nur mit synthetischen Dynexite-Daten**.
- **Nicht getestet:**
  - Einbau in ILIAS oder ein anderes System als Moodle.
  - Dauerbetrieb der Engines.
  - Die Export-Knöpfe der Ergebnistabelle per Klick.
  - Docker-Betrieb der Engine `dynexite_moodle_cohorts` im Scheduler.

## Fragen und Kontakt

Christian Metzger, Ruhr-Universität Bochum, <christian.metzger@ruhr-uni-bochum.de>

Ansprechperson für den Inhalt dieses Repositories ist Christian Metzger, also für den Teil des Projekts, den die Ruhr-Universität Bochum beisteuert.
Für die Plattform POLARIS selbst und die übrigen Teile von KI:edu.nrw sind andere zuständig.
Die Ansprechpersonen stehen auf der [Projektseite](https://ki-edu-nrw.ruhr-uni-bochum.de/ueber-das-projekt/phase-2/learning-analytics/).

## Lizenz

Es gilt die **GNU General Public License Version 3 oder später**, siehe [`LICENSE`](../LICENSE).
`vendor/engine_utils` (RWTH Aachen) liegt unverändert bei; die Rechte daran bleiben bei der RWTH Aachen und ihren Autorinnen und Autoren.
Wer die Bibliothek weiterverwendet, prüft ihre Lizenz im Originalrepository.
