# Deployment-Anleitung: eine Engine in Polaris integrieren

Gilt für alle Engines in diesem Ordner (aktuell `moodle_course_engagement_overview`,
`moodle_demo_cohort_trend`, `moodle_student_engagement_risk`, `moodle_usage_time_distribution`,
`moodle_course_activity_table`, `dynexite_moodle_cohorts`)
und für neue, die nach demselben Muster gebaut werden (gleiches `vendor/engine_utils`-Framework,
gleiche Docker-/CI-Konvention). `<engine>` steht unten für den jeweiligen Ordnernamen, z. B.
`moodle_student_engagement_risk`.

## Voraussetzungen

- Mindestens Python 3.12
- Zugriff auf die Provider-API der Polaris-Instanz (Analytics-Token, wird pro Engine in Polaris angelegt)

## Lokal ausführen / testen (ohne echte API)

```bash
pip install -r requirements.txt
python main.py --local-file <pfad_zu_statements.json> <dummy-token> <dummy-url>
```

Ergebnisse landen als `result_<context_id>.json` neben der Eingabedatei – keine
Server-Interaktion nötig. (Ausnahme: `moodle_usage_time_distribution` nutzt statt `--local-file`
noch das ältere `load_local_data`-Schlüsselwort, siehe deren README.)

## Gegen die echte API laufen lassen

```bash
python main.py <analytics_token> <api_url>
```

Beispiel (fiktiver Token):

```bash
python main.py <ANALYTICS_TOKEN> https://<POLARIS_HOST>
```

Alle Engines akzeptieren mindestens:

| Argument | Beschreibung |
| --- | --- |
| `analytics_token` | Analytics-Token, in Polaris für diese Engine angelegt |
| `api_url` | Basis-URL der Polaris-Provider-API |
| `--fresh-start` | verwirft den bestehenden Checkpoint und rechnet neu |
| `--reset-server` | löscht alle serverseitigen Ergebnisse dieser Engine (mit Rückfrage) |

Zusätzliche Argumente (`--include-non-students`, `--loop-seconds`, ...) hat nicht jede Engine –
siehe die jeweilige Engine-README für den genauen Stand.

## Tests

```bash
python -m unittest discover tests
```

## 1. Eigenes Git-Repo anlegen

```bash
cd <engine>
git init
git add .
git commit -m "Initial commit: <engine> engine"
bash scripts/setup_dev.sh   # aktiviert den pre-push-Hook (führt Tests vor jedem Push aus)
```

## 2. Checkout auf dem Server, der `engine_scheduler` betreibt

Der `docker-compose.yml` des Schedulers baut Images aktuell **lokal aus einem Pfad auf dem
Host** (`context: /opt/datadisc/engine/<name>`), nicht aus dem CI-Registry-Image. Du brauchst
also einen Checkout dieses Repos unter:

```
/opt/datadisc/engine/<engine>
```

auf der Maschine, auf der `engine_scheduler` läuft (⚠️ Pfad-Konvention aus den bestehenden
Services übernommen — bei dir ggf. anders benannt).

## 3. Service in `engine_scheduler/docker-compose.yml` ergänzen

Nach dem Muster der bestehenden Services (`<ENGINE_UPPER>` = Engine-Name in Großbuchstaben,
z. B. `MOODLE_STUDENT_ENGAGEMENT_RISK`):

```yaml
  <engine>_engine:
    <<: *service-defaults
    build:
      context: /opt/datadisc/engine/<engine>
      dockerfile: Dockerfile
      args:
        <<: *build-args
    image: <engine-mit-bindestrichen>/engine:local
    environment:
      API_URL: ${API_URL}
      ANALYTICS_TOKEN: ${<ENGINE_UPPER>_TOKEN}
```

## 4. Token in Polaris anlegen

In Polaris unter „Analytics-Engines" (bzw. der Admin-Verwaltung dafür) einen neuen
Analytics-Token für den Engine-Namen erzeugen — der Name muss exakt zu `ENGINE_NAME` in
`main.py` passen. Dabei die benötigten Verben/Provider freischalten: mindestens `accessed` für
den Provider `Moodle`, sonst bleibt die Analyse laut `analyst.md` im Reiter „Inaktive Analysen",
weil die Einwilligung fehlt.

## 5. Token in `.env` eintragen

In der `.env`-Datei neben `docker-compose.yml` (nicht einchecken!):

```
<ENGINE_UPPER>_TOKEN=<der-in-Polaris-erzeugte-token>
```

## 6. Starten

```bash
docker compose up -d --build <engine>_engine
docker compose logs -f <engine>_engine
```

Die Engine läuft dann in der bekannten Schleife: einmal durchlaufen → Garbage Collection
(`results-retention`) → 10s warten → erneut.

## 7. Verifizieren

- In den Logs sollte eine Erfolgsmeldung mit Zähler erscheinen (nicht "no engagement events
  found" o. ä. — sonst greift der Filter nicht oder es gibt noch keine passenden Statements).
- In Polaris auf der Detailseite der Analyse: Status-Badge sollte auf „Healthy" wechseln,
  sobald ein Lauf erfolgreich war.
- Über **Tools → Ergebnis-Filter** (bzw. das API-Äquivalent) die Kontext-IDs `course_<id>`
  abrufen und die Felder prüfen, die in der README **dieser** Engine unter "Ergebnis je Kurs"
  dokumentiert sind — die unterscheiden sich je Engine.

## Bekannte offene Frage

Für neue Engines könnte zusätzlich zum Token ein Freigabe-/Whitelisting-Schritt nötig sein
(siehe Fehlermeldung „Access denied to one or more requested engines" in den
Referenz-READMEs) — sollte im Zweifel vorab geprüft werden.
