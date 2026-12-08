# Minimal dashboard with a real Polaris API

> [!CAUTION]
> **Prototype, not production software.**  
> Research and demonstration code. Do not run it with real student data unless you have reviewed it yourself.

*Deutsche Fassung: [`README.md`](README.md)*

The same page as [`../minimal-dashboard/`](../minimal-dashboard/index.html), but with **real data** from a Polaris instance instead of demo data.
If you only want to show the tiles, use the example without a server. It needs neither a token nor PHP.

## How it works

![Flow: the browser asks your own server for a token, the server asks Polaris with the secret provider token, the browser fetches the numbers with the short-lived token](token-flow.en.svg)

The **provider token** is the secret. It lives only on the server and never reaches the browser.
That is why the page does not ask Polaris for the token itself, but asks `token.py` (or `token.php`, same job).

## What you need

1. The **address of the Polaris API** (no trailing `/`). In Moodle it is the plugin setting `api_url`.
2. The **provider token**. It is the same token that is stored in the Moodle xAPI plugin (plugin setting `auth_provider_token`). Never put it in a file in the repository.
3. A **course number** for which the engine `moodle_demo_cohort_trend` has results. In Moodle it is in the address: `…/course/view.php?id=3`.
4. **Python 3** for `token.py` (standard library only) or **PHP** for `token.php`. You need one of the two.

## Set up

**1. Make a working copy** (do not work inside the repository, or your addresses may end up in Git):

```bash
cp -R tiles ~/polaris-tiles-test
```

**2. Enter the Polaris address** in `~/polaris-tiles-test/examples/minimal-dashboard-live/index.html`, section "HIER ANPASSEN" (adjust here):

```js
var POLARIS_URL = 'https://polaris.example.org';   // your address
var TOKEN_URL   = 'token';                         // with token.py. With token.php: 'token.php'
```

**3. Credentials in a file outside the repository**, `~/polaris-token.env`, two lines, no quotes:

```
POLARIS_URL=https://polaris.example.org
POLARIS_PROVIDER_TOKEN=your-provider-token-here
```

```bash
chmod 600 ~/polaris-token.env
```

**4. Start the server.** With Python (recommended; `token.py` also serves the page and reads the file from step 3):

```bash
python3 ~/polaris-tiles-test/examples/minimal-dashboard-live/token.py ~/polaris-token.env
```

Or with PHP (then `TOKEN_URL = 'token.php'` in step 2):

```bash
cd ~/polaris-tiles-test
docker run --rm -p 8766:8766 -v "$PWD":/app:ro -w /app \
  --env-file ~/polaris-token.env php:8-cli php -S 0.0.0.0:8766
```

A plain server such as `python3 -m http.server` is **not** enough, it runs neither `token.php` nor `token.py`.

**5. Open the page** with your course number (add `&lang=en` for English):

```
http://localhost:8766/examples/minimal-dashboard-live/index.html?courseid=3
```

You see the tile "Participation over the semester" with one line per group.

## Using your own engine

The example uses the demo engine `moodle_demo_cohort_trend`.
If your Polaris instance delivers the cohort trend under a different engine name, change the name in **two places** (both must be the same name):

1. **`token.py`**, at the top: `ENGINES = ['your_engine_name']` (in `token.php` the line `$engines = [...]`). This makes Polaris issue the token for that engine.
2. **`index.html`**, on the `<polaris-cohort-trend>` tag: add the attribute `engine="your_engine_name"`. This makes the tile look for the result under that name. Without the attribute the tile stays empty ("No data for this course yet").

The engine must deliver its result in this format, with at least two days:

```json
{"latest_result": {"daily": {"2026-11-02": {"aktiv": 63, "abfallend": 12, "inaktiv": 6}}}}
```

If your groups are not called `aktiv`, `abfallend` and `inaktiv`, tell the tile with the attribute `cohorts`:

```html
<polaris-cohort-trend engine="your_engine_name"
    cohorts='[{"key":"groupA","color":"#a63391"},{"key":"groupB","color":"#ff793f"}]'>
</polaris-cohort-trend>
```

You find your engine name in Moodle in the plugin settings (`teachers_analytics_engines` or `students_analytics_engines`).

## If it does not work

Open the browser console with `F12`. The red message under the tile names status and address.

| What you see | Cause | What to do |
| --- | --- | --- |
| "Kurs-Nummer fehlt" (course number missing) | `?courseid=…` missing | Open the address with `?courseid=3` |
| Status 404, or `<?php` shown on the page | `TOKEN_URL` does not match the server, or the server does not run the script | `token` with `token.py`, `token.php` with PHP (steps 2 and 4) |
| Status 500 | Credentials not set | Check the file from step 3 and pass it at start |
| Status 502 | Polaris not reachable or wrong provider token | Check address and token; the message is in the server log |
| Tile empty, no error | The engine has no results for this course, or the engine name does not match | Try another course, check the engine name (section "Using your own engine") |
| CORS error in the console | Polaris does not allow your page's address | Ask whoever runs Polaris to allow it |

## Security

**`token.py` and `token.php` do not check who calls them.** Anyone who can reach it gets a token for any course.
On your own computer that is fine (`token.py` therefore listens only on `127.0.0.1`). Do not put it on the internet like this.
For real use, add a check at the marked place (`check_access` in `token.py`, comment in `token.php`): is the person logged in, and may they see the course?

## Inside Moodle instead of `token.php`

If the page runs **inside Moodle** with the Polaris plugin, you do not need `token.php`.
The plugin has a Moodle function that uses the provider token on the server: `local_polaris_rwth_fetch_visualisation_token`.
The tile then only needs this `getToken`:

```js
PolarisTiles.configureHost({
  apiUrl: 'https://polaris.example.org',
  language: 'en',
  getToken: function () {
    var method = 'local_polaris_rwth_fetch_visualisation_token';
    var url = M.cfg.wwwroot + '/lib/ajax/service.php?sesskey=' + encodeURIComponent(M.cfg.sesskey) + '&info=' + method;
    return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify([{index: 0, methodname: method, args: {lmsid: 'LMS-ID', courseid: 'COURSE-NUMBER'}}])
    }).then(function (r) { return r.json(); }).then(function (res) {
      if (res[0].error) { throw new Error((res[0].exception && res[0].exception.message) || 'AJAX error'); }
      return res[0].data && res[0].data.token;
    });
  }
});
```

- The code belongs in a Moodle template, because `M.cfg` exists only there.
- Take `LMS-ID` and `COURSE-NUMBER` from the plugin (element `#polaris-dashboards-wrapper`, `data-lmsid` and `data-courseid`).
- Whether your plugin knows the function is in `amd/src/polaris_connector.js` and `db/services.php`.
- If a tile stays empty without an error, this `configureHost` call is often missing from the page.

A complete Moodle example is [`../moodle-minimal/`](../moodle-minimal/).
Overview of tiles and engines: [`../../README.md`](../../README.md) (German), getting started: [`../../../docs/getting-started.md`](../../../docs/getting-started.md).
