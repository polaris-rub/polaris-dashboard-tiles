<?php
// Die Seite: /local/polaris_example/index.php?id=<Kurs-ID>
require_once(__DIR__ . '/../../config.php');

$courseid = required_param('id', PARAM_INT);
$course = get_course($courseid);
require_login($course);                                   // angemeldet und im Kurs?
$context = context_course::instance($courseid);
require_capability('local/polaris_example:view', $context);

$PAGE->set_url('/local/polaris_example/index.php', ['id' => $courseid]);
$PAGE->set_context($context);
$PAGE->set_pagelayout('report');
$PAGE->set_title($course->shortname . ': ' . get_string('pluginname', 'local_polaris_example'));
$PAGE->set_heading($course->fullname);

// Was das Template braucht: Kurs, Adresse der Kachel-Dateien, POLARIS-Adresse, Sprache.
$data = [
    'courseid'     => $courseid,
    'tilesbaseurl' => (new moodle_url('/local/polaris_example/tiles'))->out(false),
    'apiurl'       => get_config('local_polaris_example', 'api_url'),
    'language'     => strpos(current_language(), 'en') === 0 ? 'en' : 'de',
];

echo $OUTPUT->header();
echo $OUTPUT->render_from_template('local_polaris_example/dashboard', $data);
echo $OUTPUT->footer();
