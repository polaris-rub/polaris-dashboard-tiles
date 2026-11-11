# Minimalbeispiel: ein Dashboard mit einer POLARIS-Kachel

`index.html` ist ein komplettes, kleines "Dashboard" mit genau einer Kachel (Kohorten-Trend). Die Seite
läuft ohne Server, weil sie Demodaten im Browser erzeugt, und zeigt darunter ihren eigenen Quellcode.

## Ausprobieren

Die Skripte werden relativ geladen (`../../shared/…`), deshalb den Ordner `tiles/` als Wurzel bereitstellen:

```bash
cd tiles && python3 -m http.server 8765
# dann im Browser: http://localhost:8765/examples/minimal-dashboard/index.html
# Englisch:        http://localhost:8765/examples/minimal-dashboard/index.html?lang=en
```

(Direktes Öffnen der Datei per Doppelklick funktioniert in den meisten Browsern ebenfalls.)

## Was auf der Seite passiert

1. **Kachel ins Markup**: ein Tag `<polaris-cohort-trend …>`, Titel/Badge/Datengrundlage als Attribute.
2. **Zwei Skripte laden**: `shared/polaris-tiles.js` (Basis) und `cohort-trend/polaris-cohort-trend.js` (Kachel).
3. **System anbinden**: `PolarisTiles.configureHost({apiUrl, getToken, language})`. Mehr weiß die Kachel nicht
   über das einbindende System.
4. **Nur im Beispiel**: `#demo-data` ersetzt den Abruf bei der POLARIS-API durch erzeugte Daten.

## Auf ein echtes System umstellen

- Den Block `#demo-data` löschen.
- `apiUrl` auf die POLARIS-Provider-API setzen und `getToken` so schreiben, dass dein **Server** einen
  Visualisierungs-Token liefert (der Token gehört nie fest ins JavaScript, siehe `../../README.md`).
- Die Engine `moodle_demo_cohort_trend` (oder eine eigene mit demselben Ergebnisformat) muss für den Kontext laufen,
  siehe `../../cohort-trend/manifest.json`.

Andere Kacheln funktionieren nach demselben Muster: zusätzliches Skript laden, Tag ins Markup setzen.
