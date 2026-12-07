<?php
// Token-Endpunkt für index.html (Beispiel, nicht produktiv).
//
// Die Seite fragt DIESES Skript nach einem Visualisierungs-Token.
// Das Skript fragt POLARIS mit dem geheimen Provider-Token und gibt nur das Token zurück.
// Der Provider-Token steht nie in der Seite und nie im Browser.
//
// Aufruf:  token.php?courseid=2   Antwort: {"token": "..."}
//
// Einrichten (zwei Umgebungsvariablen auf dem Server, nicht in dieser Datei):
//   POLARIS_URL             z. B. https://polaris.example.de   (ohne / am Ende)
//   POLARIS_PROVIDER_TOKEN  der Provider-Token (so wie er in Polaris angelegt ist, ohne "Basic ")
//
// ACHTUNG: Dieses Skript prüft NICHT, wer es aufruft. Wer es erreicht, bekommt ein Token für jeden Kurs.
// Vor jedem Einsatz außerhalb Ihres eigenen Rechners die Prüfung unten einbauen (Anmeldung und Kursberechtigung).

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

function fail($status, $message) {
    http_response_code($status);
    echo json_encode(['error' => $message]);
    exit;
}

// ---- HIER Prüfung einbauen: ist die Person angemeldet und darf sie diesen Kurs sehen? ----
// if (!meine_pruefung()) { fail(403, 'Kein Zugriff'); }
// ------------------------------------------------------------------------------------------

$polarisUrl    = rtrim((string) getenv('POLARIS_URL'), '/');
$providerToken = (string) getenv('POLARIS_PROVIDER_TOKEN');
if ($polarisUrl === '' || $providerToken === '') {
    fail(500, 'POLARIS_URL oder POLARIS_PROVIDER_TOKEN ist auf dem Server nicht gesetzt.');
}

$courseId = filter_var($_GET['courseid'] ?? null, FILTER_VALIDATE_INT);
if (!$courseId || $courseId < 1) {
    fail(400, 'Parameter courseid fehlt oder ist keine Zahl.');
}

// Welche Engine(s) das Token freischaltet. Diese Kachel (cohort-trend) braucht diese eine.
$engines = ['moodle_demo_cohort_trend'];

$body = json_encode([
    'engines_with_context' => $engines,
    'engines'              => [],
    'context_id'           => 'course_' . $courseId,
]);

$ch = curl_init($polarisUrl . '/api/v1/provider/visualization-tokens/create');
curl_setopt_array($ch, [
    CURLOPT_POST           => true,
    CURLOPT_POSTFIELDS     => $body,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_TIMEOUT        => 10,
    CURLOPT_HTTPHEADER     => [
        'Authorization: Basic ' . $providerToken,
        'Content-Type: application/json',
    ],
]);
$response = curl_exec($ch);
$status   = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
$curlErr  = curl_error($ch);

if ($response === false) {
    error_log('token.php: Verbindung zu POLARIS fehlgeschlagen: ' . $curlErr);
    fail(502, 'POLARIS nicht erreichbar.');
}
if ($status !== 200) {
    error_log('token.php: POLARIS antwortet mit Status ' . $status);
    fail(502, 'POLARIS lehnt die Anfrage ab (Status ' . $status . ').');
}

$data = json_decode($response, true);
if (!is_array($data) || empty($data['token'])) {
    error_log('token.php: Antwort ohne "token".');
    fail(502, 'Unerwartete Antwort von POLARIS.');
}

// Nur das Token weitergeben, nichts anderes aus der Antwort.
echo json_encode(['token' => $data['token']]);
