# Minimalbeispiel: Moodle-Plugin mit einer POLARIS-Kachel

Ein kleines, vollständiges Moodle-Plugin (`local_polaris_example`), das ein Dashboard mit **einer** POLARIS-Kachel
(Kohorten-Trend) auf eine Kursseite bringt. Es zeigt die Moodle-Seite der Architektur: Wie kommt die Kachel an ihren
Token, und wer darf sie sehen?

Das Gegenstück ohne Moodle ist [`../minimal-dashboard/`](../minimal-dashboard/) (läuft ohne Server im Browser).

## Ablauf

```
Browser (Kursseite)                Moodle-Server                          POLARIS
 <polaris-cohort-trend>
   │ 1. "gib mir einen Token"  ──►  get_token::execute()
   │    (Moodle-AJAX, Sitzung)       - Nutzer im Kurs angemeldet?
   │                                 - Recht local/polaris_example:view?
   │                                 - Provider-Token (nur hier bekannt) ──►  Visualisierungs-Token
   │ ◄── kurzlebiger Token, nur für diesen Kurs und die konfigurierten Engines
   │ 2. "gib mir die Ergebnisse" (mit diesem Token) ─────────────────────────►  /api/v1/provider/result
   │ ◄── Ergebnisse der Engine ──────────────────────────────────────────────
   └► zeichnet das Diagramm
```

Der **Provider-Token** deiner Hochschule bleibt immer auf dem Server. In den Browser gelangt nur der kurzlebige
Visualisierungs-Token, begrenzt auf einen Kurs und die freigegebenen Engines.

## Dateien

| Datei | Aufgabe |
|---|---|
| `plugin/version.php` | Plugin-Kennung und Version (Moodle 4.2+) |
| `plugin/settings.php` | Admin-Einstellungen: POLARIS-Adresse, Provider-Token, Engines |
| `plugin/db/access.php` | Recht `local/polaris_example:view` (Standard: Lehrende, Manager) |
| `plugin/db/services.php` | meldet die Server-Funktion für den AJAX-Aufruf an |
| `plugin/classes/external/get_token.php` | **Herzstück**: prüft Rechte und tauscht den Provider-Token gegen den Visualisierungs-Token |
| `plugin/index.php` | die Seite `/local/polaris_example/index.php?id=<Kurs-ID>` |
| `plugin/templates/dashboard.mustache` | das Tag der Kachel, die zwei Skripte und die Anbindung (`configureHost`) |
| `plugin/classes/privacy/provider.php`, `plugin/lang/en/…` | Pflichtangaben von Moodle (Datenschutz, Texte) |
| `build.sh` | fügt Plugin und die zwei benötigten Kachel-Ordner (`tiles/shared`, `tiles/cohort-trend`) zusammen |

## Installieren

```bash
./build.sh                                   # erzeugt build/polaris_example
cp -R build/polaris_example <moodle>/local/polaris_example
php <moodle>/admin/cli/upgrade.php           # oder: Website-Administration > Benachrichtigungen
```

Dann unter *Website-Administration > Plugins > Lokale Plugins > POLARIS example* eintragen:
POLARIS-Adresse, Provider-Token, Engines (Standard `moodle_demo_cohort_trend`). Aufruf im Browser:
`https://<moodle>/local/polaris_example/index.php?id=<Kurs-ID>` als Lehrende/r oder Manager.

Voraussetzung ist, dass die Engine für den Kurs Ergebnisse liefert (siehe `../../cohort-trend/manifest.json`).

## Anpassen

- **Andere Kachel**: Tag und Skript in `dashboard.mustache` tauschen, Engine unter *Engines* eintragen
  (Kacheln und ihre Engines: siehe `manifest.json` der jeweiligen Kachel).
- **Mehrere Kacheln**: weitere Tags und Skripte ergänzen; alle Kacheln einer Seite teilen sich **einen** Abruf.
- **Andere Rechte**: in `get_token.php` die Zeile `require_capability(…)` durch die Regel deines Systems ersetzen.
  Diese Stelle entscheidet, wer Zugriff auf die Auswertung bekommt.
- **Anderes System als Moodle**: nur `get_token.php` und die `getToken`-Funktion im Template sind Moodle-spezifisch.

## Geprüft (auf Moodle 4.5)

Installation, Provider-Token → Visualisierungs-Token gegen die echte POLARIS-API, Abruf der Ergebnisse
(Kohorten-Trend-Daten kamen an), Ablehnung von Studierenden ohne Recht, Rendern des Templates. Anschließend wurde das
Testplugin wieder entfernt. **Nicht geprüft:** die fertige Seite im Browser mit angemeldeter Sitzung.
