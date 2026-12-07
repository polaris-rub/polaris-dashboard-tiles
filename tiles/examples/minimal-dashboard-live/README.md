# Minimales Dashboard mit echter Polaris-API

> [!CAUTION]
> **Prototyp, nicht produktiv.**  
> Forschungs- und Demonstrationscode. Nicht mit echten Studierendendaten einsetzen, ohne ihn selbst geprüft zu haben.

*English version: [`README.en.md`](README.en.md)*

Dieselbe Seite wie [`../minimal-dashboard/`](../minimal-dashboard/index.html), aber mit **echten Daten** von einer Polaris-Instanz statt Demodaten.
Wenn du die Kacheln nur zeigen willst, nimm das Beispiel ohne Server. Es braucht weder Token noch PHP.

## So funktioniert es

```
Browser (index.html) ──1. "Token für Kurs 3?"──► token.php (dein Server)
                                                    │ 2. fragt Polaris mit dem geheimen Provider-Token
Browser ◄──3. {"token": "…"} (kurzlebig, nur ein Kurs)
Browser ──4. holt die Zahlen von Polaris mit diesem Token──► Polaris
```

Der **Provider-Token** ist das Geheimnis. Er liegt nur auf dem Server und kommt nie in den Browser.
Darum fragt die Seite nicht selbst bei Polaris nach dem Token, sondern bei `token.php`.

## Was du brauchst

1. Die **Adresse der Polaris-API** (ohne `/` am Ende). In Moodle steht sie in den Plugin-Einstellungen als `api_url`.
2. Den **Provider-Token** (in Moodle: `auth_provider_token`). Nie in eine Datei im Repository schreiben.
3. Eine **Kurs-Nummer**, für die die Engine `moodle_demo_cohort_trend` Ergebnisse hat. Bei Moodle steht sie in der Adresse: `…/course/view.php?id=3`.
4. **PHP** für `token.php`. Mit Docker brauchst du es nicht zu installieren.

## Einrichten

**1. Arbeitskopie anlegen** (nicht im Repository arbeiten, sonst landen deine Adressen im Git):

```bash
cp -R tiles ~/polaris-tiles-test
```

**2. Polaris-Adresse eintragen** in `~/polaris-tiles-test/examples/minimal-dashboard-live/index.html`, Abschnitt "HIER ANPASSEN":

```js
var POLARIS_URL = 'https://polaris.example.de';   // deine Adresse
var TOKEN_URL   = 'token.php';                    // so lassen
```

**3. Zugangsdaten in eine Datei außerhalb des Repositorys**, `~/polaris-token.env`, zwei Zeilen, ohne Anführungszeichen:

```
POLARIS_URL=https://polaris.example.de
POLARIS_PROVIDER_TOKEN=hier-der-provider-token
```

```bash
chmod 600 ~/polaris-token.env
```

**4. Server starten** (er muss PHP ausführen; `python3 -m http.server` zeigt `token.php` nur als Text):

```bash
cd ~/polaris-tiles-test
docker run --rm -p 8766:8766 -v "$PWD":/app:ro -w /app \
  --env-file ~/polaris-token.env php:8-cli php -S 0.0.0.0:8766
```

**5. Seite öffnen**, mit deiner Kurs-Nummer (für Englisch `&lang=en` anhängen):

```
http://localhost:8766/examples/minimal-dashboard-live/index.html?courseid=3
```

Du siehst die Kachel "Teilnahme im Semesterverlauf" mit einer Linie je Gruppe.

## Wenn es nicht klappt

Öffne die Browser-Konsole mit `F12`. Der rote Hinweis unter der Kachel nennt Status und Adresse.

| Was du siehst | Ursache | Was tun |
| --- | --- | --- |
| "Kurs-Nummer fehlt" | `?courseid=…` fehlt | Adresse mit `?courseid=3` aufrufen |
| Status 404, oder `<?php` auf der Seite | Server führt kein PHP aus, oder falscher Pfad | Schritt 4 mit Docker oder `php -S` |
| Status 500 | Umgebungsvariablen nicht gesetzt | `--env-file` prüfen |
| Status 502 | Polaris nicht erreichbar oder Provider-Token falsch | Adresse und Token prüfen, Meldung im Server-Log |
| Kachel leer, kein Fehler | Die Engine hat für diesen Kurs keine Ergebnisse | anderen Kurs probieren |
| CORS-Fehler in der Konsole | Polaris erlaubt die Adresse deiner Seite nicht | Polaris-Betreuung bitten, sie freizuschalten |

## Sicherheit

**`token.php` prüft nicht, wer es aufruft.** Wer es erreicht, bekommt ein Token für jeden Kurs.
Auf deinem eigenen Rechner ist das in Ordnung. Stelle es so nicht ins Netz.
Für einen echten Einsatz an der markierten Stelle in `token.php` prüfen, ob die Person angemeldet ist und den Kurs sehen darf.

## In Moodle statt `token.php`

Läuft die Seite **in Moodle** mit dem Polaris-Plugin, brauchst du `token.php` nicht.
Das Plugin hat eine Moodle-Funktion, die auf dem Server den Provider-Token benutzt: `local_polaris_rwth_fetch_visualisation_token`.
Die Kachel braucht dann nur dieses `getToken`:

```js
PolarisTiles.configureHost({
  apiUrl: 'https://polaris.example.de',
  language: 'de',
  getToken: function () {
    var method = 'local_polaris_rwth_fetch_visualisation_token';
    var url = M.cfg.wwwroot + '/lib/ajax/service.php?sesskey=' + encodeURIComponent(M.cfg.sesskey) + '&info=' + method;
    return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify([{index: 0, methodname: method, args: {lmsid: 'LMS-ID', courseid: 'KURS-NUMMER'}}])
    }).then(function (r) { return r.json(); }).then(function (res) {
      if (res[0].error) { throw new Error((res[0].exception && res[0].exception.message) || 'AJAX-Fehler'); }
      return res[0].data && res[0].data.token;
    });
  }
});
```

- Der Code gehört in ein Moodle-Template, denn `M.cfg` gibt es nur dort.
- `LMS-ID` und `KURS-NUMMER` nimmst du aus dem Plugin (Element `#polaris-dashboards-wrapper`, `data-lmsid` und `data-courseid`).
- Ob dein Plugin die Funktion kennt, steht in `amd/src/polaris_connector.js` und `db/services.php`.
- Bleibt eine Kachel leer und ohne Fehler, fehlt auf der Seite oft dieser `configureHost`-Aufruf.

Ein vollständiges Moodle-Beispiel ist [`../moodle-minimal/`](../moodle-minimal/).
Überblick über Kacheln und Engines: [`../../README.md`](../../README.md), Einstieg: [`../../../docs/einstieg.md`](../../../docs/einstieg.md).
