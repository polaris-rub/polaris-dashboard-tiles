# Minimales Dashboard mit echter Polaris-API: Anleitung

> [!CAUTION]
> **Prototyp, nicht produktiv.**  
> Forschungs- und Demonstrationscode. Nicht mit echten Studierendendaten einsetzen, ohne ihn selbst geprüft zu haben.

*English version: [`README.en.md`](README.en.md)*

Diese Anleitung bringt das Beispiel in etwa 20 Minuten zum Laufen.
Sie setzt keine Moodle-Installation voraus, nur eine erreichbare Polaris-Instanz.

## 1. Was dabei passiert

Ein Bild sagt hier mehr als viel Text.
Drei Beteiligte sind im Spiel: der **Browser** (die Seite), **dein Server** (`token.php`) und **Polaris**.

```
Browser (index.html)          Dein Server (token.php)             Polaris
        |                              |                             |
   1.   |--- "Token für Kurs 2?" ----->|                             |
        |                         2.   |--- POST visualization-tokens/create
        |                              |    (mit geheimem Provider-Token)
        |                              |<--- {"token": "..."} -------|
   3.   |<--- {"token": "..."} --------|                             |
        |                                                            |
   4.   |--- GET /api/v1/provider/result  (mit dem kurzlebigen Token) ->
   5.   |<--- Zahlen der Engine ---------------------------------------|
   6.   Die Kachel zeichnet das Diagramm.
```

Merke dir zwei Dinge:
- Der **Provider-Token** ist das Geheimnis. Er liegt nur auf deinem Server und kommt nie in den Browser.
- Der Browser bekommt nur ein **kurzlebiges Token** für genau einen Kurs. Damit holt er die Zahlen.

Darum gibt es zwei Adressen in `index.html`:

| Wert | Wohin zeigt er | Wer ruft ihn auf |
| --- | --- | --- |
| `POLARIS_URL` | die Polaris-API | der Browser (Schritt 4) |
| `TOKEN_URL` | `token.php` auf deinem Server | der Browser (Schritt 1) |

Die Kachel rechnet nichts. Die Zahlen berechnet eine **Engine** in Polaris (hier `moodle_demo_cohort_trend`).

## 2. Was du brauchst

1. **Die Adresse der Polaris-API**, zum Beispiel `https://polaris.example.de` (ohne `/` am Ende).
   Sie steht bei Moodle in den Einstellungen des Polaris-Plugins als `api_url`.
2. **Den Provider-Token** deiner Polaris-Instanz. Das ist das Geheimnis. Gib ihn nie weiter und schreibe ihn nie in eine Datei im Repository.
3. **Eine Engine mit Ergebnissen für deinen Kurs.** Hier `moodle_demo_cohort_trend`.
   Sie muss für den Kurs mindestens einmal gelaufen sein, sonst gibt es nichts zu zeichnen.
   Aufbau und Betrieb der Engines: [`engines/DEPLOYMENT.md`](../../../engines/DEPLOYMENT.md).
4. **Die Kurs-Nummer.** Bei Moodle steht sie in der Adresse: `…/course/view.php?id=2`.
   Polaris kennt sie als `course_2`.
5. **Einen Server, der PHP ausführt**, damit `token.php` laufen kann.
   Zum Ausprobieren reicht dein Rechner mit Docker (Schritt 3) oder mit PHP.

Aufrufe von anderen Adressen muss Polaris erlauben (CORS).
Bei der Demo-Instanz der RUB ist das der Fall. Bei einer eigenen Instanz prüfst du es mit Schritt 6.

## 3. Einrichten

### 3.1 Arbeitskopie anlegen

Arbeite nicht im Repository selbst, sonst landen deine Adressen aus Versehen im Git.
Kopiere den Ordner `tiles`:

```bash
cp -R tiles ~/polaris-tiles-test
```

### 3.2 `index.html` anpassen

Öffne `~/polaris-tiles-test/examples/minimal-dashboard-live/index.html`.
Oben im Script steht der Abschnitt "HIER ANPASSEN".
Trage deine Polaris-Adresse ein:

```js
var POLARIS_URL = 'https://polaris.example.de';   // deine Polaris-Adresse
var TOKEN_URL   = 'token.php';                    // so lassen
```

`TOKEN_URL` bleibt `token.php`, wenn `token.php` im selben Ordner liegt.

### 3.3 Zugangsdaten in eine Datei außerhalb des Repositorys

Lege eine Datei an, zum Beispiel `~/polaris-token.env`.
Zwei Zeilen, ohne Anführungszeichen:

```
POLARIS_URL=https://polaris.example.de
POLARIS_PROVIDER_TOKEN=hier-der-provider-token
```

Dann schütze sie:

```bash
chmod 600 ~/polaris-token.env
```

Der Provider-Token steht damit nicht in `index.html`, nicht in `token.php` und nicht im Terminalverlauf.
`token.php` liest beides aus den Umgebungsvariablen `POLARIS_URL` und `POLARIS_PROVIDER_TOKEN`.

### 3.4 Server starten

Mit Docker (kein PHP nötig):

```bash
cd ~/polaris-tiles-test
docker run --rm -p 8766:8766 -v "$PWD":/app:ro -w /app \
  --env-file ~/polaris-token.env \
  php:8-cli php -S 0.0.0.0:8766
```

Oder mit PHP auf deinem Rechner:

```bash
cd ~/polaris-tiles-test
set -a; . ~/polaris-token.env; set +a
php -S localhost:8766
```

Der Server muss **PHP ausführen**.
Der einfache Server `python3 -m http.server` aus dem anderen Beispiel zeigt `token.php` nur als Text an.
Dann kommt kein Token, und die Seite meldet einen Fehler.

### 3.5 Seite öffnen

Öffne diese Adresse im Browser, mit deiner Kurs-Nummer:

```
http://localhost:8766/examples/minimal-dashboard-live/index.html?courseid=2
```

Für Englisch hängst du `&lang=en` an.
Fehlt `courseid`, zeigt die Seite einen Hinweis.

## 4. Was du dann siehst

- **Es klappt:** Die Kachel "Teilnahme im Semesterverlauf" zeichnet eine Kurve pro Gruppe.
- **Roter Hinweis unter der Kachel:** Das Token konnte nicht geholt werden. Die Meldung nennt Status und Adresse. Siehe unten.
- **Kachel leer oder "keine Daten":** Das Token kam an, aber die Engine hat für diesen Kurs noch keine Ergebnisse.

## 5. Wenn es nicht klappt

| Was du siehst | Wahrscheinliche Ursache | Was tun |
| --- | --- | --- |
| "Kurs-Nummer fehlt" | `?courseid=…` fehlt in der Adresse | Adresse mit `?courseid=2` aufrufen |
| "Token-Endpunkt antwortet mit Status 404" | `token.php` liegt nicht dort, wo `TOKEN_URL` hinzeigt | Pfad prüfen, im selben Ordner wie `index.html` |
| Fehlermeldung zu "Unexpected token" oder `<?php` auf der Seite | Server führt kein PHP aus | PHP-Server starten (Schritt 3.4) |
| Status 500 | Umgebungsvariablen nicht gesetzt | `--env-file` bzw. `set -a; . …` prüfen |
| Status 502 | Polaris nicht erreichbar, oder Provider-Token falsch | Adresse und Token prüfen. Die genaue Meldung steht im Log des PHP-Servers |
| Kachel meldet einen Fehler (HTTP 401 oder 403) | Das Token schaltet die Engine nicht frei | Engine-Name in `token.php` (`$engines`) mit dem Engine-Namen in Polaris vergleichen |
| Im Browser-Log: CORS-Fehler | Polaris erlaubt die Adresse deiner Seite nicht | Polaris so einstellen, dass es die Adresse erlaubt (Schritt 6) |
| Kachel leer, keine Fehler | Engine hat für den Kurs keine Ergebnisse | Engine für den Kurs laufen lassen |

Den Browser-Log öffnest du mit `F12` (Reiter "Konsole" und "Netzwerk").
Im Reiter "Netzwerk" siehst du beide Aufrufe: `token.php` und `…/api/v1/provider/result`.

## 6. Prüfen, ob Polaris Aufrufe deiner Seite erlaubt (CORS)

```bash
curl -s -o /dev/null -D - -X OPTIONS "https://polaris.example.de/api/v1/provider/result" \
  -H "Origin: http://localhost:8766" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: authorization"
```

In der Antwort sollte stehen:
- `access-control-allow-origin:` mit `*` oder deiner Adresse
- `access-control-allow-headers:` mit `authorization`

Fehlt das, muss die Polaris-Betreuung deine Adresse freischalten.

## 7. Was `token.php` macht, und was nicht

`token.php` tut genau vier Dinge:
1. Es liest die Kurs-Nummer aus der Adresse und prüft, dass es eine Zahl ist.
2. Es schickt an `{POLARIS_URL}/api/v1/provider/visualization-tokens/create` diese Anfrage mit dem Provider-Token:
   `{"engines_with_context": ["moodle_demo_cohort_trend"], "engines": [], "context_id": "course_<Kurs-Nummer>"}`
3. Es nimmt aus der Antwort nur das Feld `token`.
4. Es gibt `{"token": "…"}` an den Browser zurück.

**Es prüft nicht, wer es aufruft.**
Wer es erreichen kann, bekommt ein Token für jeden Kurs.
Auf deinem eigenen Rechner ist das in Ordnung.
Stelle es so nicht öffentlich ins Netz.

Für einen echten Einsatz musst du an der markierten Stelle in `token.php` prüfen:
1. Ist die Person angemeldet?
2. Darf sie diesen Kurs sehen (zum Beispiel als Lehrende)?

Das Moodle-Plugin macht das mit `require_login` und einer Rechteprüfung.
Ein Beispiel dafür: [`../moodle-minimal/`](../moodle-minimal/).

## 8. Eine andere Kachel oder Engine benutzen

Jede Kachel nennt in ihrer `manifest.json` die Engine, die ihre Daten liefert.
Für eine andere Kachel brauchst du drei Änderungen:
1. In `index.html` das Script der Kachel laden und den Tag setzen (Vorbild: `../minimal-dashboard/index.html`).
2. In `token.php` den Engine-Namen in `$engines` ändern.
3. In Polaris einen Analytics-Token für diese Engine haben (Name des Tokens = Name der Engine).

## 9. Wo geht es weiter

- Überblick über Kacheln und Engines: [`../../README.md`](../../README.md)
- Einstieg: [`../../../docs/einstieg.md`](../../../docs/einstieg.md)
- Beispiel ohne Server, mit Demodaten: [`../minimal-dashboard/index.html`](../minimal-dashboard/index.html)
- Beispiel als Moodle-Plugin: [`../moodle-minimal/`](../moodle-minimal/)
