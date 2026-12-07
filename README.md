# Polaris dashboard tiles and analytic engines

> [!CAUTION]
> **Prototype, not production software.**  
> This is research and demonstration code.
> Do not run it with real student data unless you have reviewed it yourself.
> *Prototyp, nicht produktiv.*  
> *Forschungs- und Demonstrationscode. Nicht mit echten Studierendendaten einsetzen, ohne ihn selbst geprüft zu haben.*

Dashboard tiles (JavaScript) and analytic engines (Python) for learning analytics with Moodle and
Polaris (Rights Engine), developed in the [KI:edu.nrw](https://ki-edu-nrw.ruhr-uni-bochum.de/ueber-das-projekt/phase-2/learning-analytics/) project at Ruhr-Universität Bochum as a prototype that other universities can look at, reuse and adapt.

**Getting started:** what the tiles and engines are, what you need and how to try them in 15 minutes: [`docs/getting-started.md`](docs/getting-started.md).
*Einstieg auf Deutsch: [`docs/einstieg.md`](docs/einstieg.md).*

**Picture tour:** screenshots of all tiles with short explanations, in German and English, as a PDF: [`docs/bildstrecke.pdf`](docs/bildstrecke.pdf).
*Bildstrecke mit Screenshots aller Kacheln und kurzen Erklärungen, deutsch und englisch (PDF).*

## Status

- **Prototype.** The code was built to show what is possible with Polaris, not to run a service. It has not been hardened, load-tested or security-reviewed.
- **Further development welcome.** You are welcome to fork the repository and continue on your own (GPL v3 or later).
  *Forken und Weiterentwickeln ist ausdrücklich erlaubt.*
- **What was tried:** The tiles ran in a Moodle demo installation at Ruhr-Universität Bochum, and the engines' unit tests pass. The plain HTML example was run from a fresh clone.
  The small Moodle plugin example was checked on Moodle 4.5; its finished page was not verified in a logged-in browser session.
- **What was not tried:** Use in ILIAS or any other system than Moodle, and long-term operation of the engines.
- **Test data:** The demo environments run on generated data. The Dynexite comparison (`dynexite_moodle_cohorts`) was developed and checked with **synthetic Dynexite data only**;
  how a Dynexite course maps to a Moodle course with real data is **not settled**. The result is meant to illustrate what Polaris can show, not to prove an effect.
- **xAPI profile:** The engines only count statements in the xAPI profile of RWTH Aachen University (verbs, activity types, roles). With other identifiers, adjust the constants at the top of each `main.py`,
  otherwise nothing is counted.

## Contents

| Folder | What it is |
| --- | --- |
| [`tiles/`](tiles/) | Dashboard tiles for Moodle and other hosts. Each tile has a `manifest.json` that names the engine that delivers its data. See [`tiles/README.md`](tiles/README.md) (German). |
| [`engines/`](engines/) | Analytic engines that read xAPI statements through the Polaris provider API and write results per course. Each engine has its own `README.md`, tests and `Dockerfile`. See [`engines/DEPLOYMENT.md`](engines/DEPLOYMENT.md). |

## Try it (no server, no token)

A tile with generated demo data that shows its own source code:

```bash
cd tiles
python3 -m http.server 8765
```

Then open <http://localhost:8765/examples/minimal-dashboard/index.html> (add `?lang=en` for English). A small Moodle plugin with the same tile is in
[`tiles/examples/moodle-minimal/`](tiles/examples/moodle-minimal/).

The same page wired to a real Polaris instance is in
[`tiles/examples/minimal-dashboard-live/`](tiles/examples/minimal-dashboard-live/index.html): set `POLARIS_URL`, `TOKEN_URL` and `LANGUAGE` at the top of the script.
It needs a token endpoint on your server and an engine that has produced results.
That endpoint calls `POST {POLARIS_URL}/api/v1/provider/visualization-tokens/create` with your secret provider token (`Authorization: Basic …`) and passes only the returned token on to the browser.
The page does not ask Polaris for the token directly, because the provider token must never reach the browser.
Step-by-step guide with an example `token.php`: [`tiles/examples/minimal-dashboard-live/README.en.md`](tiles/examples/minimal-dashboard-live/README.en.md) (German: `README.md` in the same folder).

## Engines

| Folder | Engine name in Polaris | Purpose |
| --- | --- | --- |
| `moodle_course_activity_table` | `moodle_course_activity_table` | Activity table per course |
| `moodle_course_engagement_overview` | `moodle_course_activity_over_time` | Activity by hour and weekday, heatmap |
| `moodle_demo_cohort_trend` | `moodle_demo_cohort_trend` | Trend per persona; for demo environments only |
| `moodle_student_engagement_risk` | `moodle_student_engagement_risk` | Activity level histogram |
| `moodle_usage_time_distribution` | `moodle_usage_time_distribution` | Usage time distribution |
| `dynexite_moodle_cohorts` | `dynexite_moodle_cohorts` | Moodle activity groups compared with Dynexite exam results (see Status) |

The name of the analytics token in Polaris must equal the engine name. Run an engine's tests with `python -m unittest discover -s tests -p "test_*.py"` inside its folder.
Token and URL are given as arguments (`python main.py <analytics_token> <api_url>`) or through the environment variables `ANALYTICS_TOKEN` and `POLARIS_URL`.

## Not included

- The **Rights Engine** and the **result table bundle** come from the Polaris vendor and are obtained from the vendor's own repository.
- The Moodle plugin of the demo installation, the **heatmap** and **course activity overview** components, and any chatbot or experimental tile are not part of this repository.
- No data, no credentials and no installation-specific configuration.

## Contact

Christian Metzger, Ruhr-Universität Bochum, <christian.metzger@ruhr-uni-bochum.de>

The contact for the content of this repository is Christian Metzger, that is, for the part of the project contributed by Ruhr-Universität Bochum. For the POLARIS platform itself and the other parts of KI:edu.nrw, other people are in charge; their contacts are listed on the [project page](https://ki-edu-nrw.ruhr-uni-bochum.de/ueber-das-projekt/phase-2/learning-analytics/).
*Ansprechperson für den Inhalt dieses Repositories ist Christian Metzger, also für den Teil des Projekts, den die Ruhr-Universität Bochum beisteuert. Für die Plattform POLARIS selbst und die übrigen Teile von KI:edu.nrw sind andere zuständig, die Ansprechpersonen stehen auf der Projektseite.*

## Licence

GNU General Public License v3.0 or later, see [`LICENSE`](LICENSE).
Each engine contains `vendor/engine_utils`, a library from RWTH Aachen University, included unchanged. The rights to it remain with RWTH Aachen University and its authors;
source and commit are in its `VENDORED_INFO.txt`. If you reuse it, check its licence in the original repository.
