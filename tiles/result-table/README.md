# Ergebnistabelle (`<polaris-result-table>`)

Interaktive Tabelle für Analyseergebnisse im Tabellenformat: Sortieren, Filtern, deutsche
Zahlen-/Datumsformate, Export (CSV, Excel, OpenDocument). Die Komponente stammt vom
Polaris-Hersteller (ab preview-13), wir haben sie als Fork gebaut (Schrift und Layout angepasst).
Anders als die übrigen Kacheln unter `tiles/` nutzt sie **nicht** `shared/polaris-tiles.js`.

## So läuft es in Moodle (Standardweg)

```mermaid
flowchart LR
    A["Analyse / Engine<br/>erzeugt Ergebnis<br/>mit headers + content"] -->|"POST /provider/store-result<br/>(Analytics-Token)"| B["Rights Engine<br/>speichert unter<br/>context_id course_ID"]
    B -->|"GET /provider/result<br/>(Visualisierungs-Token)"| C["Proxy-Endpunkt<br/>im Moodle-Plugin<br/>result.php"]
    C -->|JSON| D["Kachel im Browser<br/>polaris-result-table"]
```

Der Browser spricht nie direkt mit Polaris: der Proxy im Quellsystem holt das
Visualisierungs-Token und reicht das Ergebnis durch (Vorgabe des Herstellers). Die Kachel findet
jede Tabelle im Ergebnis selbst, egal welche Analyse sie geliefert hat.

## Bausteine

| Baustein | Wo | Hinweis |
|---|---|---|
| Bundle | `shared/dist/result-table/` (Einstieg `polaris-result-table.js`, als `type="module"` laden) | Neu bauen: `rebuild-result-table-embed.sh` im Repo `austausch` |
| Übersetzungen | `de.json`, `en.json` unter `<Origin des Bundles>/app/assets/i18n/` | **Web-Root, nicht Plugin-Ordner.** Sonst zeigt die Tabelle rohe Schlüssel wie `result_table.export.csv` |
| Proxy | `snippets/result-proxy-moodle.php.example` | Referenzkopie des produktiven `result.php` |
| Kachel-Markup | `snippets/kachel.html` | mit Statuszeile und Event-Handlern |
| Ergebnis | in der Rights Engine, siehe unten | Format: `headers` + `content` |

## Einbauen

1. **Bundle** auf den eigenen Webserver legen, **Übersetzungsdateien** an den Web-Root.
2. **Proxy-Endpunkt** im eigenen System: Visualisierungs-Token serverseitig holen und
   `GET /api/v1/provider/result` unverändert als JSON durchreichen. Das Token darf nie in den
   Browser. Moodle-Referenz: `snippets/result-proxy-moodle.php.example`; ohne unser Plugin geht
   der Token-Austausch wie in `tiles/examples/moodle-minimal/plugin/classes/external/get_token.php`.
3. **Kachel** einbauen: `snippets/kachel.html`, `RESULT_PROXY_URL` und `BUNDLE_URL` ersetzen.
4. **Ergebnis bereitstellen** (nächster Abschnitt). Die Engine, die es speichert, muss für das
   Visualisierungs-Token freigeschaltet sein. Bei uns steht sie in der Plugin-Einstellung
   `teachers_analytics_engines`.
5. Content-Security-Policy (falls aktiv): `script-src`, `style-src` und `font-src` brauchen die
   Origin des Bundles, `connect-src` nur die eigene.

Voraussetzung: Rights Engine ab preview-13.

## Woher kommt die Tabelle? Ergebnis im Tabellenformat speichern

Eine Analyse speichert ihr Ergebnis wie jedes andere über `store-result`, nur eben als Objekt mit
`headers` und `content`. So macht es auch der Hersteller-Seed-Command
(`seed_moodle_dashboard_results`):

```
POST {rights-engine}/api/v1/provider/store-result
Authorization: Basic <Analytics-Token der Engine>
{
  "context_id": "course_<id>",
  "description": "optional",
  "result": {
    "created_at": "2026-10-07T10:00:00",
    "title": {"de": "Zugriffe je Aktivität", "en": "Accesses per activity"},
    "export": "true", "sort_filter": "true",
    "headers": [
      {"de": "Aktivität", "en": "Activity", "content_type": "text"},
      {"de": "Zugriffe",  "en": "Accesses", "content_type": "number"}
    ],
    "content": [
      [{"de": "Übungsblatt 1", "en": "Exercise sheet 1"}, {"number": "1247"}]
    ]
  }
}
```

Antwort bei Erfolg: `201`. Der Endpunkt legt nur neue Ergebnisse an und überschreibt nichts, der
Seed-Command löscht deshalb vorher die alten Einträge derselben Engine und desselben Kontexts.
Der Kontext (`course_<id>`) muss genau zu dem passen, für den das Visualisierungs-Token ausgestellt
wird. Den vollständigen Datenvertrag (Spaltentypen `text`/`number`/`date`, Breiten,
Beschreibung) beschreibt die Herstellerdoku `result_table.md`; ein komplettes Beispiel steht in
`examples/static-table.html`.

**Referenz-Engine:** `moodle_course_activity_table` (Ordner der Engines im Repo)
erzeugt genau so ein Ergebnis: pro Kurs die Tabelle "Zugriffe je Aktivitätstyp", berechnet aus den
xAPI-Statements, nach dem Muster der übrigen Engines gebaut (Tests, README, Deployment-Hinweise).
Sie speichert statt Zählern direkt das Tabellenobjekt. In der Entwicklungsumgebung der Ruhr-Universität Bochum läuft sie
seit 07.10.2026 (manuell gestartet, Token in Polaris, Eintrag in `teachers_analytics_engines`) und die Kachel zeigt ihre
Tabelle für einen Kurs. Wo die Engine nicht eingerichtet ist, zeigt die Kachel die Demotabelle des Seed-Commands.

## Schnelltest ohne Server

`examples/static-table.html` zeigt dieselbe Tabelle mit festen Daten, direkt als JavaScript-Objekt
zugewiesen (`element.result = {...}`). Dafür brauchen Bundle und Übersetzungen nur den Webserver,
kein Token, keine Rights Engine. Gut zum Ausprobieren des Aussehens oder wenn eine Tabelle nur
feste Werte zeigen soll. Zuweisen erst nach `customElements.whenDefined('polaris-result-table')`,
sonst bleibt die Tabelle leer.

## Stolperfallen aus unserer Erfahrung

- **Übersetzungen am Web-Root:** fehlten in einer unserer Testumgebungen, die Tabelle zeigte rohe
  Schlüssel. Die Komponente lädt sie relativ zur Origin ihres eigenen Skripts.
- **Titel der Tabelle nicht stylbar:** er steht im Shadow DOM. Deshalb sitzt über der Tabelle
  eine eigene Kachel-Überschrift.
- **Unser Bundle ist ein Fork:** nach einem Hersteller-Update neu bauen und die Anpassungen
  (Schrift, Export-Buttons unter der Tabelle) erneut einspielen.
- **`moodleid` ist im Plugin-`result.php` fest auf 2 verdrahtet** (Stub-Macke im Plugin). In
  eigenem Code durch die echte Nutzer-ID ersetzen.
- **Leeres Ergebnis ohne Fehlermeldung:** Ist das Verb für den Analytics-Token nicht freigeschaltet,
  läuft die Engine sauber durch und meldet nur `Loaded 0 statements`. Dann zuerst die Freischaltung
  des Verbs und die Provider-Zuordnung des Tokens prüfen.
- **Engine-Liste ohne Leerzeichen:** Das Plugin teilt `teachers_analytics_engines` nur an Kommas
  (`explode(',')`), ohne Leerzeichen zu entfernen. `a, b` ergibt den Namen `" b"`.
- **`context_id` ist pro Rights Engine global:** zwei Moodle-Instanzen an derselben Rights
  Engine sehen unter `course_2` dieselbe Tabelle, auch wenn der Kurs inhaltlich nicht passt.

## Getestet / nicht getestet

- Getestet: `examples/static-table.html` im Browser (Deutsch und Englisch: Kopfzeilen,
  Zahlenformat `6,75`, Datum `28.09.2026`, Sortier-/Filtersymbole und Export-Buttons sichtbar,
  keine rohen Schlüssel). Der Standardweg läuft in den Demo-Umgebungen der Ruhr-Universität Bochum mit
  den Seed-Daten.
- Getestet (Engine, lokal): `moodle_course_activity_table` rechnet auf den 58.252 Beispiel-Statements
  für Kurs 2 dieselben Zahlen wie die bestehende Engine, und ihr Ergebnis (inkl. Zusatzfeld
  `_state`) wird in der echten Kachel korrekt angezeigt (Zahlen-/Datumsformat, Paginierung, Export-Buttons).
- Getestet (Engine, live, 07.10.2026): `moodle_course_activity_table` hat gegen eine Rights Engine
  54.873 Statements verarbeitet und per `store-result` Ergebnisse für zwei Kurse gespeichert. Das Ergebnis kam über
  Visualisierungs-Token und Proxy in die Kachel: Titel, vier Spalten, fünf Zeilen, Zahlen- und Datumsformat stimmten.
  Das erste Lauf-Ergebnis war leer (0 Statements), weil das Verb `accessed` beim Token noch nicht
  freigeschaltet war.
- Nicht getestet: Einbau in ein anderes System als Moodle, ein Klick auf die Export-Buttons und der
  Betrieb der Engine im Scheduler (Token in `.env`, Docker).
