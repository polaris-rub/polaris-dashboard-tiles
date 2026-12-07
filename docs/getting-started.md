# Polaris dashboard tiles for universities: getting started

*[Deutsche Fassung: einstieg.md](einstieg.md)*

> [!CAUTION]
> **Prototype, not production software.** Research and demonstration code, **as is, without warranty and without support**.
> Do not run it with real student data unless you have reviewed it yourself.

## What this is

A dashboard for teachers that shows learning analytics from **Polaris**: activity in a course, times of use, learning activities, participation over the semester and more.
The display is made of individual **tiles**.
Each tile is a self-contained element in plain JavaScript (no build step) and knows neither Moodle nor ILIAS.

The system that embeds the tiles provides just two things: the address of the Polaris API and a function that fetches a visualisation token **on the server**.

It was developed in the [KI:edu.nrw](https://ki-edu-nrw.ruhr-uni-bochum.de/ueber-das-projekt/phase-2/learning-analytics/) project at Ruhr-Universität Bochum and runs there in a Moodle demo installation.
Links to the demos: <https://polaris-rub.github.io/demo-links/>.
Screenshots of all tiles: [`bildstrecke.pdf`](bildstrecke.pdf) (German and English).

## What you get

In the folder `tiles/`:

| Tile | Shows | Engine |
|---|---|---|
| `cohort-trend` | Participation over the semester | `moodle_demo_cohort_trend` |
| `activity-level-histogram` | Distribution of activity levels | `moodle_student_engagement_risk` |
| `activity-time-stats` | Weekend share, evening/day ratio | `moodle_course_activity_over_time` |
| `module-usage` | Module usage | `moodle_course_activity_over_time` |
| `verb-usage` | Learning activities by verb | `moodle_course_activity_over_time` |
| `quiz-completion` | Quiz completion rate | `moodle_course_activity_over_time` |
| `live-demo` | Live demo clicks | `moodle_course_activity_over_time` |
| `cohort-compare` | Moodle activity and exam results (three activity groups, scatter plot), **prototype** | `dynexite_moodle_cohorts` (Moodle **and** Dynexite) |
| `result-table` | Result table (sortable, filterable, export) | any engine that delivers `headers` and `content`; example `moodle_course_activity_table` |
| `survey`, `consent-panel`, `layout-config` | Survey, consent dialog, "customise tiles" | no engine, they call functions of the embedding system |

Each tile comes with a `manifest.json` that names its element, the engine it needs and the result format.
Texts are available in German and English.

The six engines are in `engines/` (each with README, tests and Dockerfile; common guide: [`engines/DEPLOYMENT.md`](../engines/DEPLOYMENT.md)).
Run an engine's tests with `python -m unittest discover -s tests -p "test_*.py"` inside its folder.

## What you have to get elsewhere

- The **Rights Engine** (the Polaris backend) and the **result table component** come from the Polaris vendor.
  The result table needs Rights Engine 1.2.0-preview-13 or later.
  - GitLab group: <https://git.rwth-aachen.de/groups/polaris>
  - Rights Engine: <https://git.rwth-aachen.de/polaris/rights-engine>
  - Documentation: <https://polaris.pages.rwth-aachen.de/rights-engine/>
- The **heatmap** ("times of learning activity") and the **course activity overview** are RWTH components and not part of this repository.
  All other tiles also run without them.
- **`engine_utils`** (RWTH Aachen University) is included unchanged in every engine (`vendor/engine_utils`, origin in `VENDORED_INFO.txt`).
  The rights to it remain with RWTH Aachen University and its authors.

### Special case: the `cohort-compare` tile (Moodle and Dynexite)

The tile compares how active students were in Moodle with how they did in the exam.
For this, the engine `dynexite_moodle_cohorts` combines **two source systems**: Moodle activity and Dynexite exam results, linked through the Polaris pseudonym.
The result per course has no personal reference (three equally sized groups and anonymous points).
The tile comes with a PDF of didactic notes (German and English).

Please note before using it:

- **Prototype, checked with synthetic test data only.** How a Dynexite course maps to a Moodle course with real data is **not settled** (see the README of the engine).
- The engine expects the Dynexite profile of RWTH Aachen University (verbs `started` and `graded` on `blueprint-attempt`).
- Polaris has no consent dialog for the Dynexite verbs yet. Clarify the data protection questions before any use.
- The result shows an association, not an effect.

### Special case: the `consent-panel` tile (consent dialog)

The tile shows students the Polaris **consent dialog** (agree or decline per verb group).
It is only a frame around the web component `<polaris-consent-dialog>` of the Rights Engine.
The tile loads the component from `{apiUrl}/assets/scripts/informed-consent-dialog/`; the content of the dialog also comes from the Rights Engine.

The embedding system provides three functions in the `consent` block of `configureHost`:

```js
PolarisTiles.configureHost({
    apiUrl: '…', getToken: …,
    consent: {
        getSession:   () => Promise<{token, expires}|null>,   // short-lived, user-bound session; null = show nothing
        saveDecision: ({action, groups}) => Promise,          // store the decision on the server; reject on error
        reset:        () => Promise                           // optional: button "reset consent (demo)"
    }
});
```

Why two steps: the provider token stays on your server.
Your server exchanges it for a session for exactly this person (`getSession`), and storing the decision (`saveDecision`) also goes through your server.
The tile itself never calls Polaris with the provider token.

- If `consent` or `getSession` is missing, the tile shows "not set up in this system".
- `reset` is meant for **demonstrations**. Leave it out in real operation and the button does not appear.
- The Moodle implementation of these functions belongs to the plugin of the demo installation and is **not** part of this repository. Your university has to write it for its own system.

## How it fits together

```mermaid
flowchart LR
    A["Learning system<br/>(Moodle, ILIAS, ...)"] -->|xAPI statements| B["Rights Engine<br/>(consent, access)"]
    B -->|"statements per verb"| C["Analytic engine<br/>computes and stores a result"]
    C -->|"result (store-result)"| B
    B -->|"result (with visualisation token)"| D["Tile in the dashboard"]
    A -.->|"the server fetches the token,<br/>never the browser"| D
```

Important: the visualisation token is **always fetched on the server** and must never appear in the JavaScript of the browser.

## Try it in 15 minutes (no server)

A small dashboard with one tile that generates demo data in the browser and shows its own source code below.
You only need **git**, **Python 3** and a browser. No server, no token, no Rights Engine.

**1. Clone the repository:**

```bash
git clone https://github.com/polaris-rub/polaris-dashboard-tiles.git
cd polaris-dashboard-tiles
```

**2. Change into the folder `tiles` and start a local web server:**

```bash
cd tiles
python3 -m http.server 8765
```

On Windows the command is usually `py -m http.server 8765`.
Keep the window with the server open.

**3. Open in the browser:**

- German: <http://localhost:8765/examples/minimal-dashboard/index.html>
- English: <http://localhost:8765/examples/minimal-dashboard/index.html?lang=en>

You will see the tile "Participation over the semester" with demo data and the source code of the page below it.
Press Ctrl+C in the terminal to stop.

The folder `tiles` must be the root of the web server because the page loads its scripts with relative paths (`../../shared/...`).

### The same as a Moodle plugin

The example `tiles/examples/moodle-minimal/` is a complete small Moodle plugin: token exchange on the server, permission check, page and template.
It needs a running Rights Engine and a provider token.

```bash
cd tiles/examples/moodle-minimal                  # from the root folder of the repository
./build.sh                                        # creates build/polaris_example
cp -R build/polaris_example <moodle>/local/polaris_example
php <moodle>/admin/cli/upgrade.php                # or: Site administration > Notifications
```

Then enter the POLARIS address, the provider token and the engines under *Site administration > Plugins > Local plugins > POLARIS example*.
Open the page at `https://<moodle>/local/polaris_example/index.php?id=<course id>`.

The plugin was checked on Moodle 4.5.
The finished page was not verified in a logged-in browser session.

## Build it into a real system

The steps are described in detail in the [README of the tiles](../tiles/README.md) (in German), section "Einbinden in ein anderes System (Hochschule XY)".
In short:

1. **Provide the engine:** build the container, register it in the scheduler and create an analytics token in Polaris whose name equals the engine name.
   The verb (for example `accessed`) must be enabled for the token, otherwise the engine runs without error and only reports `Loaded 0 statements`.
2. **Load the scripts:** `tiles/shared/polaris-tiles.js` and the tile you want.
3. **Configure the host:** `PolarisTiles.configureHost({ apiUrl, getToken, language })`, where `getToken` points to an endpoint on **your server**.
4. **Put the tile into the markup:** for example `<polaris-cohort-trend title="..."></polaris-cohort-trend>`.

The **result table** has its own package: [`tiles/result-table/`](../tiles/result-table/) with instructions, a tile snippet, a proxy template and an example with static data.

Build and run the **engines** as described in [`engines/DEPLOYMENT.md`](../engines/DEPLOYMENT.md).
Locally without the API you can use `python main.py --local-file <statements.json> <dummy-token> <dummy-url>`.

## Requirements

- An **LRS** with xAPI statements and a **Rights Engine** with providers and verb groups set up.
- The engines only count statements in the **xAPI profile of RWTH Aachen University** (verbs, activity types, roles).
  With other identifiers, adjust the constants at the top of each `main.py`, otherwise nothing is counted.
- For `consent-panel`: a Rights Engine that delivers the consent dialog, and the three host functions (see above).
- For `cohort-compare`: additionally **Dynexite statements in the same LRS** (RWTH profile).
- Python 3.12 or later for the engines (according to `engines/DEPLOYMENT.md`), Docker optional.

## Status and what was tested

- **Prototype, without warranty.** Not hardened, not load-tested, not security-reviewed.
  Do not use it with real student data without reviewing the code yourself.
- **Further development welcome.** You may fork the repository and continue on your own (GPL v3 or later).
- **Tested:**
  - The tiles in **Moodle**, in a demo installation at Ruhr-Universität Bochum.
  - The examples (HTML page and Moodle plugin) and the unit tests of the engines.
  - The engine `dynexite_moodle_cohorts` with the tile `cohort-compare`, **with synthetic Dynexite data only**.
- **Not tested:**
  - Use in ILIAS or any other system than Moodle.
  - Long-term operation of the engines.
  - The export buttons of the result table, by clicking.
  - Running the engine `dynexite_moodle_cohorts` in Docker under the scheduler.

## Questions and contact

Christian Metzger, Ruhr-Universität Bochum, <christian.metzger@ruhr-uni-bochum.de>

The contact for the content of this repository is Christian Metzger, that is, for the part of the project contributed by Ruhr-Universität Bochum.
For the POLARIS platform itself and the other parts of KI:edu.nrw, other people are in charge.
Their contacts are listed on the [project page](https://ki-edu-nrw.ruhr-uni-bochum.de/ueber-das-projekt/phase-2/learning-analytics/).

## Licence

GNU General Public License v3.0 or later, see [`LICENSE`](../LICENSE).
`vendor/engine_utils` (RWTH Aachen University) is included unchanged; the rights to it remain with RWTH Aachen University and its authors.
If you reuse it, check its licence in the original repository.
