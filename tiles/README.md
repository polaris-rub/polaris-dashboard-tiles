# POLARIS-Kacheln

Jede Kachel ist ein eigenständiges **Custom Element** (reines JavaScript, kein
Build-Schritt) und gehört zu **einer Analyse-Engine**. Kachel und Engine
werden zusammen beschrieben (`manifest.json`), weil die Kachel das
Ergebnisformat der Engine voraussetzt.

```
tiles/
  shared/polaris-tiles.js      Basis: Host-Schnittstelle, Datenabruf, Zeitraum-Auswahl,
                               Semester-Logik, Texte DE/EN, Kachel-Rahmen
  <kachel>/polaris-<kachel>.js Kachel (Diagramm + Darstellung)
  <kachel>/manifest.json       Element, benötigte Engine, Ergebnisformat, Zeiträume, Attribute
```

Umgestellt sind alle Kacheln mit Daten oder Serverfunktion: `cohort-trend`, `activity-time-stats`,
`module-usage`, `verb-usage`, `live-demo`, `quiz-completion`, `cohort-compare` (Moodle + Dynexite, Engine `dynexite_moodle_cohorts`, mit Symbol zu einem PDF mit didaktischen Hinweisen
über `hints-url`), `activity-level-histogram` (5 oder 3 Kategorien
über `categories="5|3"`) sowie die Kachel ohne Engine `survey`. Dazu die Dashboard-Funktion `layout-config` ("Kacheln anpassen": Sichtbarkeit und Reihenfolge in **einer** flachen Liste, gespeichert über die
Host-Funktion `layoutPrefs`). Im Template bleiben nur die Textkacheln, die Ergebnistabelle (fertige Komponente des
Herstellers, als eigenes Paket beschrieben unter `result-table/`: README, Kachel-Snippet, Proxy-Referenz,
Beispiel mit statischen Daten), die RWTH-eigenen Lit-Komponenten und der Moodle-Adapter.

## Beispiel zum Ausprobieren

`examples/minimal-dashboard/index.html`: ein kleines Dashboard mit einer Kachel, läuft ohne Server (Demodaten)
und zeigt darunter seinen eigenen Quellcode. Der schnellste Einstieg für jemanden, der die Kacheln zum ersten Mal sieht.

`examples/minimal-dashboard-live/index.html`: dieselbe Seite, aber gegen eine **echte Polaris-Instanz**.
Drei Werte oben im Script anpassen (`POLARIS_URL`, `TOKEN_URL`, `LANGUAGE`). Das Token holt die Seite von einem Endpunkt auf Ihrem Server, der `{"token": "…"}` liefert.
Dieser Endpunkt ruft selbst `POST {POLARIS_URL}/api/v1/provider/visualization-tokens/create` auf, mit dem geheimen Provider-Token (`Authorization: Basic …`).
Der Provider-Token darf nie in den Browser, darum fragt die Seite nicht direkt bei Polaris nach dem Token.
Die Polaris-Instanz muss Aufrufe von Ihrer Seitenadresse erlauben (CORS).
Schritt-für-Schritt-Anleitung mit Beispielskript `token.php`: `examples/minimal-dashboard-live/README.md` (auch auf Englisch).

`examples/moodle-minimal/`: dasselbe als kleines **Moodle-Plugin** (Token-Austausch auf dem Server, Rechteprüfung,
Seite, Template). Zeigt die Moodle-Seite der Architektur.

## Einbinden in ein anderes System (Hochschule XY)

Die Kacheln kennen weder Moodle noch ILIAS. Das einbindende System liefert nur
zwei Dinge über die **Host-Schnittstelle**: die Adresse der Polaris-API und
eine Funktion, die ein Visualisierungs-Token liefert.

1. **Engine bereitstellen** (Ordner der Engine laut `manifest.json`, siehe deren
   README/`DEPLOYMENT.md`): Container bauen, im Scheduler eintragen, in Polaris
   einen Analytics-Token für die Engine anlegen.
2. **Skripte laden** (in dieser Reihenfolge):
   ```html
   <script src="…/tiles/shared/polaris-tiles.js"></script>
   <script src="…/tiles/cohort-trend/polaris-cohort-trend.js"></script>
   ```
3. **Host konfigurieren** (einmal pro Seite):
   ```js
   PolarisTiles.configureHost({
       apiUrl: 'https://polaris.hochschule-xy.de',
       getToken: () => fetch('/mein/token-endpunkt').then(r => r.json()).then(d => d.token),
       language: 'de'            // optional, sonst <html lang>
   });
   ```
   Der Token wird serverseitig von Ihrem System aus dem Provider-Token der
   Hochschule erzeugt (in Moodle: `local_polaris_rwth_fetch_visualisation_token`).
   Er gehört nie fest ins JavaScript.
4. **Kachel ins Markup**:
   ```html
   <polaris-cohort-trend title="Teilnahme im Semesterverlauf" data-basis="Pseudonym"></polaris-cohort-trend>
   ```

Das war's: mehrere Kacheln auf einer Seite teilen sich automatisch **einen**
API-Abruf.

## Zwei RWTH-Komponenten (nicht in diesem Repo)

Die Heatmap ("Zeitpunkte der Lernaktivität") und die "Kursaktivität-Übersicht" sind Lit-Komponenten der RWTH Aachen und
**nicht Teil dieses Repos**. In unserer Moodle-Demo werden sie als fertiges Bundle geladen; wer sie braucht, bezieht sie bei der RWTH Aachen.
Sie verwenden dieselben Token-Namen (`--polaris-…`) wie die Kacheln hier. Alle Kacheln in diesem Repo laufen auch ohne sie.

## Kachel ohne Engine: Host-Funktion

`survey` zeigt keine Engine-Ergebnisse, sondern ruft Funktionen des einbindenden Systems auf (`engine: null` im
Manifest). Ihre Serverlogik - Antworten speichern - gehört bewusst **nicht** in die Kachel, weil dort Zugangsdaten und
Benutzerbezug liegen. Das einbindende System übergibt sie in `configureHost`:

```js
PolarisTiles.configureHost({
    apiUrl: '…', getToken: …,
    survey:  { get: () => Promise<Zahl>, save: (antwort) => Promise },
    layoutPrefs: { load: () => Promise<JSON>, save: (json) => Promise }   // optional ("Kacheln anpassen")
});
```
Fehlt eine Funktion, zeigt die Kachel einen Hinweis "in diesem System nicht eingerichtet". Die Implementierung ist
Sache des einbindenden Systems (in Moodle zum Beispiel über Moodle-AJAX).

### Einwilligungsdialog (`consent-panel`)

`consent-panel` ist ebenfalls eine Kachel ohne Engine. Sie rahmt die Webkomponente `<polaris-consent-dialog>` der Rights Engine
ein (Shadow DOM) und lädt sie von `{apiUrl}/assets/scripts/informed-consent-dialog/polaris-consent-dialog.js` nach; den Inhalt des
Dialogs holt die Komponente selbst bei der Rights Engine. Das einbindende System übergibt im Block `consent`:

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

Der Ablauf ist zweistufig, weil der Provider-Token serverseitig bleiben muss: Das einbindende System tauscht ihn auf dem Server gegen
eine Session für genau diese Person (`getSession`); die Komponente meldet Zustimmen oder Ablehnen per Event zurück, und das Speichern
(`saveDecision`) macht wieder der Server. Die Kachel ruft Polaris nie mit dem Provider-Token auf.

- Fehlt `consent` oder `getSession`, zeigt die Kachel "in diesem System nicht eingerichtet".
- Endet `getSession` mit einem Fehler, der "Polaris-Nutzer" enthält (Konto ohne Polaris-Nutzer, zum Beispiel ein Administrator),
  zeigt die Kachel einen erklärenden Hinweis statt der Fehlermeldung.
- `reset` ist für Vorführungen gedacht; im Echtbetrieb weglassen, dann erscheint der Knopf nicht.

## Gestaltung (Tokens)

`polaris-tiles.js` legt beim Laden ein Stylesheet an (`<style data-polaris-theme>`): Farben, Schrift (Inter, selbst gehostet unter
`shared/fonts/`), Schatten und Radius der Karte als CSS-Tokens auf `:root`, Werte nach `gestaltung.md` der POLARIS-Leitfäden.
Jedes Token hat eine `-overwrite`-Variante, über die eine Hochschule es ändert, ohne Kachel-Code anzufassen:

```css
:root { --polaris-color-overwrite: #00549f; --polaris-font-family-overwrite: 'Source Sans 3', sans-serif; }
```

Kacheln benutzen nur `var(--polaris-…)`, keine festen Farben; die Karte ist die Klasse `.polaris-card` (Kopfzeile `.polaris-card-head`).
`PolarisTiles.token('--polaris-…')` liefert den aufgelösten Wert für Zeichenflächen und den Bild-Export (kennen kein `var()`).
Die RWTH-Komponenten (siehe oben) nutzen dieselben Token-Namen mit denselben `-overwrite`-Varianten.
Symbole sind Lucide (Konturen, `currentColor`).

## Was pro Hochschule angepasst werden kann

- **Texte/Sprache**: DE/EN sind eingebaut, einstellbar über `configureHost({language: 'de'|'en'})`
  (ohne Angabe: `<html lang>`). Im Moodle-Plugin ist das die Admin-Einstellung
  "Sprache der Kacheln" (Deutsch / English / Automatisch nach Moodle-Sprache des Nutzers).
  Weitere Sprachen über `PolarisTiles.registerStrings(scope, {…})`.
  Texte, die das einbindende System liefert, gibt es je Sprache: `title` / `title-en`,
  `badge` / `badge-en`, `data-basis` / `data-basis-en` sowie mehrere Info-Texte
  `<div data-info="de">…</div>` und `<div data-info="en">…</div>` als Kind-Elemente.
  Kohorten-Anzeigenamen: `cohorts='[{"key":"aktiv","color":"#a63391","label":{"de":"aktiv","en":"active"}}]'`.
- **Kohorten/Farben, Titel, Badges**: Attribute am Element (siehe `manifest.json`).
- **Demo-spezifisches** (z.B. die erfundenen Personas der Demo-Engine) steht bewusst
  *nicht* in der Kachel, sondern im einbindenden Template bzw. in der Engine.

## Gemeinsame Bausteine der Basis (`shared/polaris-tiles.js`)

- **Kachel-Rahmen**: Titel, Info-Icon (RWTH-Modal, sonst ⓘ mit Tooltip), Badge (`badge-type="release"` grün,
  sonst orange), Datengrundlage, Zeitraum-Auswahl, optional "zuletzt aktualisiert" (`showUpdated`).
- **Download-Icon** oben rechts: eine Kachel mit SVG-Diagramm ruft in `renderBody` einfach
  `this.setExport({svg, filename, rangeText, legend})` auf; das Bild enthält Titel, Datengrundlage,
  Zeitraum und Legende.
- **Balkenliste** `PolarisTiles.barList(entries)`, Zahlenformat `formatNumber`, Info-Icon `createInfoIcon`.
- **Beschriftungen** DE/EN für Aktivitätstypen (`activity-types`) und Verben (`verbs`).
- **Auto-Aktualisierung**: `tileConfig.refreshMs` (z.B. Live-Demo, 5 s) ruft die Ergebnisse neu ab (ohne neuen Token);
  `renderBody()` baut den Inhalt einmal, `updateBody()` aktualisiert ihn danach nur noch.
- **Optionaler Host-Aufruf** `getEnrolledCount()` für Kacheln, die die Zahl eingeschriebener Studierender zeigen.
- **Zeiträume**: `PolarisTiles.ENGINE_PERIODS` (Gesamt, Heute, Gestern, 7/30 Tage, Dieses/Letztes Semester).

## Neue Kachel bauen

1. `tiles/<name>/polaris-<name>.js`: Klasse von `PolarisTiles.Tile` ableiten,
   `static get tileConfig()` (Engine-Name, Zeiträume) und `renderBody(latest, period, body)`
   implementieren, mit `PolarisTiles.define('polaris-<name>', Klasse)` registrieren.
2. `manifest.json` mit Engine, Ergebnisformat und Attributen schreiben.
3. Zeiträume: Die Engine liefert je Fenster (`last_30_days`, `sose2026`, …) Daten;
   `PolarisTiles.periodKey(period)` übersetzt "Dieses/Letztes Semester" in den Schlüssel.
   Semester-Schlüssel müssen zu `semester_key()` der Engine passen.

## Offen / Nächste Schritte

- Übrige Kacheln aus `dashboards.mustache` überführen; die geteilten Helfer
  (`fetchToken`, `formatLastUpdated`, Dropdown) sind dort noch mehrfach kopiert.
- Engines physisch neben ihre Kachel ziehen (aktuell `analytic_engines_moodle/`).
- Bei Bedarf als eigenes Repository/Paket veröffentlichen (`tiles/` ist dafür bewusst autark).
