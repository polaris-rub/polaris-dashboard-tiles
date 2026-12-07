# Minimal dashboard with a real Polaris API: guide

> [!CAUTION]
> **Prototype, not production software.**  
> Research and demonstration code. Do not run it with real student data unless you have reviewed it yourself.

*Deutsche Fassung: [`README.md`](README.md)*

This guide gets the example running in about 20 minutes.
It does not need a Moodle installation, only a reachable Polaris instance.

## 1. What happens

Three parties are involved: the **browser** (the page), **your server** (`token.php`) and **Polaris**.

```
Browser (index.html)          Your server (token.php)             Polaris
        |                              |                             |
   1.   |--- "token for course 2?" --->|                             |
        |                         2.   |--- POST visualization-tokens/create
        |                              |    (with the secret provider token)
        |                              |<--- {"token": "..."} -------|
   3.   |<--- {"token": "..."} --------|                             |
        |                                                            |
   4.   |--- GET /api/v1/provider/result  (with the short-lived token) ->
   5.   |<--- numbers from the engine --------------------------------|
   6.   The tile draws the chart.
```

Two things to remember:
- The **provider token** is the secret. It lives only on your server and never reaches the browser.
- The browser only gets a **short-lived token** for exactly one course. It uses that to fetch the numbers.

That is why `index.html` has two addresses:

| Value | Points to | Called by |
| --- | --- | --- |
| `POLARIS_URL` | the Polaris API | the browser (step 4) |
| `TOKEN_URL` | `token.php` on your server | the browser (step 1) |

The tile does not calculate anything. An **engine** in Polaris calculates the numbers (here `moodle_demo_cohort_trend`).

## 2. What you need

1. **The address of the Polaris API**, for example `https://polaris.example.org` (no trailing `/`).
   In Moodle it is the plugin setting `api_url`.
2. **The provider token** of your Polaris instance. It is the secret. Never share it and never put it in a file in the repository.
3. **An engine with results for your course.** Here `moodle_demo_cohort_trend`.
   It must have run at least once for the course, otherwise there is nothing to draw.
   Building and running engines: [`engines/DEPLOYMENT.md`](../../../engines/DEPLOYMENT.md).
4. **The course number.** In Moodle it is in the address: `…/course/view.php?id=2`. Polaris calls it `course_2`.
5. **A server that runs PHP**, so that `token.php` can run.
   To try it, your own computer with Docker (step 3) or with PHP is enough.

Polaris must allow requests from your page's address (CORS).
The RUB demo instance does. For your own instance, check with step 6.

## 3. Set up

### 3.1 Make a working copy

Do not work inside the repository itself, or your addresses may end up in Git.
Copy the `tiles` folder:

```bash
cp -R tiles ~/polaris-tiles-test
```

### 3.2 Edit `index.html`

Open `~/polaris-tiles-test/examples/minimal-dashboard-live/index.html`.
At the top of the script there is a section "HIER ANPASSEN" (adjust here).
Enter your Polaris address:

```js
var POLARIS_URL = 'https://polaris.example.org';   // your Polaris address
var TOKEN_URL   = 'token.php';                     // leave as is
```

### 3.3 Credentials in a file outside the repository

Create a file, for example `~/polaris-token.env`, with two lines and no quotes:

```
POLARIS_URL=https://polaris.example.org
POLARIS_PROVIDER_TOKEN=your-provider-token-here
```

Then protect it:

```bash
chmod 600 ~/polaris-token.env
```

The provider token is then not in `index.html`, not in `token.php` and not in your shell history.
`token.php` reads both from the environment variables `POLARIS_URL` and `POLARIS_PROVIDER_TOKEN`.

### 3.4 Start a server

With Docker (no PHP needed):

```bash
cd ~/polaris-tiles-test
docker run --rm -p 8766:8766 -v "$PWD":/app:ro -w /app \
  --env-file ~/polaris-token.env \
  php:8-cli php -S 0.0.0.0:8766
```

Or with PHP on your computer:

```bash
cd ~/polaris-tiles-test
set -a; . ~/polaris-token.env; set +a
php -S localhost:8766
```

The server must **run PHP**.
The plain `python3 -m http.server` from the other example only shows `token.php` as text.
Then no token arrives and the page reports an error.

### 3.5 Open the page

Open this address in the browser, with your course number:

```
http://localhost:8766/examples/minimal-dashboard-live/index.html?courseid=2
```

Add `&lang=en` for English.
Without `courseid` the page shows a hint.

## 4. What you should see

- **It works:** the tile "Participation over the semester" draws one line per group.
- **Red message under the tile:** the token could not be fetched. The message names status and address. See below.
- **Tile empty or "no data":** the token arrived, but the engine has no results for this course yet.

## 5. If it does not work

| What you see | Likely cause | What to do |
| --- | --- | --- |
| "Kurs-Nummer fehlt" (course number missing) | `?courseid=…` missing in the address | Open the address with `?courseid=2` |
| "Token-Endpunkt antwortet mit Status 404" | `token.php` is not where `TOKEN_URL` points | Check the path; same folder as `index.html` |
| An "Unexpected token" error or `<?php` shown on the page | The server does not run PHP | Start a PHP server (step 3.4) |
| Status 500 | Environment variables not set | Check `--env-file` or `set -a; . …` |
| Status 502 | Polaris not reachable, or wrong provider token | Check address and token. The exact message is in the PHP server log |
| Tile reports an error (HTTP 401 or 403) | The token does not unlock the engine | Compare the engine name in `token.php` (`$engines`) with the engine name in Polaris |
| CORS error in the browser log | Polaris does not allow your page's address | Have Polaris allow it (step 6) |
| Tile empty, no errors | The engine has no results for the course | Run the engine for the course |

Open the browser log with `F12` (tabs "Console" and "Network").
In "Network" you see both requests: `token.php` and `…/api/v1/provider/result`.

## 6. Check that Polaris allows requests from your page (CORS)

```bash
curl -s -o /dev/null -D - -X OPTIONS "https://polaris.example.org/api/v1/provider/result" \
  -H "Origin: http://localhost:8766" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: authorization"
```

The answer should contain:
- `access-control-allow-origin:` with `*` or your address
- `access-control-allow-headers:` including `authorization`

If not, whoever runs Polaris has to allow your address.

## 7. What `token.php` does, and what it does not

`token.php` does exactly four things:
1. It reads the course number from the address and checks that it is a number.
2. It sends this request with the provider token to `{POLARIS_URL}/api/v1/provider/visualization-tokens/create`:
   `{"engines_with_context": ["moodle_demo_cohort_trend"], "engines": [], "context_id": "course_<course number>"}`
3. From the answer it takes only the field `token`.
4. It returns `{"token": "…"}` to the browser.

**It does not check who is calling it.**
Anyone who can reach it gets a token for any course.
On your own computer that is fine.
Do not put it on the open internet like this.

For real use, add a check at the marked place in `token.php`:
1. Is the person logged in?
2. May they see this course (for example as a teacher)?

The Moodle plugin does this with `require_login` and a capability check.
An example: [`../moodle-minimal/`](../moodle-minimal/).

## 8. Use another tile or engine

Every tile names the engine that delivers its data in its `manifest.json`.
For another tile you need three changes:
1. In `index.html`, load the tile's script and set its tag (see `../minimal-dashboard/index.html`).
2. In `token.php`, change the engine name in `$engines`.
3. Have an analytics token for that engine in Polaris (token name = engine name).

## 9. Where next

- Overview of tiles and engines: [`../../README.md`](../../README.md) (German)
- Getting started: [`../../../docs/getting-started.md`](../../../docs/getting-started.md)
- Example without a server, with demo data: [`../minimal-dashboard/index.html`](../minimal-dashboard/index.html)
- Example as a Moodle plugin: [`../moodle-minimal/`](../moodle-minimal/)
