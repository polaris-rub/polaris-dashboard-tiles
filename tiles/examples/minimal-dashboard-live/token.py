#!/usr/bin/env python3
"""Token-Endpunkt und Webserver für index.html (Beispiel, nicht produktiv). Nur Standardbibliothek, kein PHP nötig.

Dasselbe wie token.php, aber in Python, und der Server liefert die Seiten gleich mit aus.

Die Seite fragt DIESES Skript nach einem Visualisierungs-Token.
Das Skript fragt POLARIS mit dem geheimen Provider-Token und gibt nur das Token zurück.
Der Provider-Token steht nie in der Seite und nie im Browser.

Start (aus beliebigem Ordner):
    python3 token.py ~/polaris-token.env

Die Datei enthält zwei Zeilen, ohne Anführungszeichen:
    POLARIS_URL=https://polaris.example.de          (ohne / am Ende)
    POLARIS_PROVIDER_TOKEN=<Provider-Token>          (ohne "Basic ")
Statt der Datei gehen auch gesetzte Umgebungsvariablen mit diesen Namen.

Danach die Seite öffnen:
    http://localhost:8766/examples/minimal-dashboard-live/index.html?courseid=3
In index.html muss dafür TOKEN_URL = 'token' stehen (nicht 'token.php').

Optional: HOST (Standard 127.0.0.1, nur dieser Rechner) und PORT (Standard 8766).

ACHTUNG: Dieses Skript prüft NICHT, wer es aufruft. Wer es erreicht, bekommt ein Token für jeden Kurs.
Darum hört es nur auf 127.0.0.1. Nicht auf 0.0.0.0 stellen und nicht ins Netz hängen, ohne unten
in check_access() die Prüfung einzubauen (Anmeldung und Kursberechtigung).
"""
import json
import os
import sys
import urllib.error
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Welche Engine(s) das Token freischaltet. Die Kachel cohort-trend braucht diese eine.
ENGINES = ['moodle_demo_cohort_trend']

# Der Ordner "tiles" (zwei Ebenen über diesem Skript), damit auch Seite und Kachel-Scripte ausgeliefert werden.
TILES_DIR = Path(__file__).resolve().parent.parent.parent


def load_env_file(path):
    """Liest Zeilen KEY=VALUE aus einer Datei. Bereits gesetzte Umgebungsvariablen bleiben unverändert."""
    for line in Path(path).expanduser().read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.partition('=')
        os.environ.setdefault(key.strip(), value.strip())


def check_access(handler, course_id):
    """HIER Prüfung einbauen: ist die Person angemeldet und darf sie diesen Kurs sehen?
    True = erlaubt, False = abgelehnt. Im Beispiel wird alles erlaubt."""
    return True


def request_token(polaris_url, provider_token, course_id):
    """Fragt Polaris nach einem kurzlebigen Token für genau diesen Kurs. Gibt (status, daten) zurück."""
    body = json.dumps({
        'engines_with_context': ENGINES,
        'engines': [],
        'context_id': 'course_%d' % course_id,
    }).encode('utf-8')
    req = urllib.request.Request(
        polaris_url + '/api/v1/provider/visualization-tokens/create',
        data=body,
        method='POST',
        headers={'Authorization': 'Basic ' + provider_token, 'Content-Type': 'application/json'},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, b''


class Handler(SimpleHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.rstrip('/').endswith('/token'):
            return self.handle_token(parse_qs(url.query))
        return super().do_GET()

    def handle_token(self, query):
        polaris_url = os.environ.get('POLARIS_URL', '').rstrip('/')
        provider_token = os.environ.get('POLARIS_PROVIDER_TOKEN', '')
        if not polaris_url or not provider_token:
            return self.send_json(500, {'error': 'POLARIS_URL oder POLARIS_PROVIDER_TOKEN ist nicht gesetzt.'})

        raw = (query.get('courseid') or [''])[0]
        if not raw.isdigit() or int(raw) < 1:
            return self.send_json(400, {'error': 'Parameter courseid fehlt oder ist keine Zahl.'})
        course_id = int(raw)

        if not check_access(self, course_id):
            return self.send_json(403, {'error': 'Kein Zugriff.'})

        try:
            status, body = request_token(polaris_url, provider_token, course_id)
        except (urllib.error.URLError, OSError) as e:
            sys.stderr.write('token.py: Verbindung zu POLARIS fehlgeschlagen: %s\n' % e)
            return self.send_json(502, {'error': 'POLARIS nicht erreichbar.'})
        if status != 200:
            sys.stderr.write('token.py: POLARIS antwortet mit Status %d\n' % status)
            return self.send_json(502, {'error': 'POLARIS lehnt die Anfrage ab (Status %d).' % status})

        try:
            token = json.loads(body).get('token')
        except (ValueError, AttributeError):
            token = None
        if not token:
            sys.stderr.write('token.py: Antwort ohne "token".\n')
            return self.send_json(502, {'error': 'Unerwartete Antwort von POLARIS.'})

        # Nur das Token weitergeben, nichts anderes aus der Antwort.
        return self.send_json(200, {'token': token})


def main():
    if len(sys.argv) > 1:
        load_env_file(sys.argv[1])
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', '8766'))
    server = ThreadingHTTPServer((host, port), partial(Handler, directory=str(TILES_DIR)))
    print('Läuft auf http://%s:%d/  (Beenden mit Strg+C)' % (host, port))
    print('Seite: http://localhost:%d/examples/minimal-dashboard-live/index.html?courseid=3' % port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
