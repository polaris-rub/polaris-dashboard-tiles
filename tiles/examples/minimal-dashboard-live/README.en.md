# Minimal dashboard with a real Polaris API

> [!CAUTION]
> **Prototype, not production software.**  
> Research and demonstration code. Do not run it with real student data unless you have reviewed it yourself.

*Deutsche Fassung: [`README.md`](README.md)*

The same page as [`../minimal-dashboard/`](../minimal-dashboard/index.html), but with **real data** from a Polaris instance instead of demo data.
If you only want to show the tiles, use the example without a server. It needs neither a token nor PHP.

## How it works

```
Browser (index.html) ──1. "token for course 3?"──► token.php (your server)
                                                      │ 2. asks Polaris with the secret provider token
Browser ◄──3. {"token": "…"} (short-lived, one course)
Browser ──4. fetches the numbers from Polaris with that token──► Polaris
```

The **provider token** is the secret. It lives only on the server and never reaches the browser.
That is why the page does not ask Polaris for the token itself, but asks `token.php`.

## What you need

1. The **address of the Polaris API** (no trailing `/`). In Moodle it is the plugin setting `api_url`.
2. The **provider token** (in Moodle: `auth_provider_token`). Never put it in a file in the repository.
3. A **course number** for which the engine `moodle_demo_cohort_trend` has results. In Moodle it is in the address: `…/course/view.php?id=3`.
4. **PHP** for `token.php`. With Docker you do not need to install it.

## Set up

**1. Make a working copy** (do not work inside the repository, or your addresses may end up in Git):

```bash
cp -R tiles ~/polaris-tiles-test
```

**2. Enter the Polaris address** in `~/polaris-tiles-test/examples/minimal-dashboard-live/index.html`, section "HIER ANPASSEN" (adjust here):

```js
var POLARIS_URL = 'https://polaris.example.org';   // your address
var TOKEN_URL   = 'token.php';                     // leave as is
```

**3. Credentials in a file outside the repository**, `~/polaris-token.env`, two lines, no quotes:

```
POLARIS_URL=https://polaris.example.org
POLARIS_PROVIDER_TOKEN=your-provider-token-here
```

```bash
chmod 600 ~/polaris-token.env
```

**4. Start a server** (it must run PHP; `python3 -m http.server` only shows `token.php` as text):

```bash
cd ~/polaris-tiles-test
docker run --rm -p 8766:8766 -v "$PWD":/app:ro -w /app \
  --env-file ~/polaris-token.env php:8-cli php -S 0.0.0.0:8766
```

**5. Open the page** with your course number (add `&lang=en` for English):

```
http://localhost:8766/examples/minimal-dashboard-live/index.html?courseid=3
```

You see the tile "Participation over the semester" with one line per group.

## If it does not work

Open the browser console with `F12`. The red message under the tile names status and address.

| What you see | Cause | What to do |
| --- | --- | --- |
| "Kurs-Nummer fehlt" (course number missing) | `?courseid=…` missing | Open the address with `?courseid=3` |
| Status 404, or `<?php` shown on the page | Server does not run PHP, or wrong path | Step 4 with Docker or `php -S` |
| Status 500 | Environment variables not set | Check `--env-file` |
| Status 502 | Polaris not reachable or wrong provider token | Check address and token; the message is in the server log |
| Tile empty, no error | The engine has no results for this course | Try another course |
| CORS error in the console | Polaris does not allow your page's address | Ask whoever runs Polaris to allow it |

## Security

**`token.php` does not check who calls it.** Anyone who can reach it gets a token for any course.
On your own computer that is fine. Do not put it on the internet like this.
For real use, add a check at the marked place in `token.php`: is the person logged in, and may they see the course?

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
