<?php
// Registriert die Server-Funktion, die die Kachel per AJAX aufruft, um an ihren Token zu kommen.
defined('MOODLE_INTERNAL') || die();

$functions = [
    'local_polaris_example_get_token' => [
        'classname'   => 'local_polaris_example\external\get_token',
        'methodname'  => 'execute',
        'description' => 'Liefert einen kurzlebigen POLARIS-Visualisierungs-Token fuer diesen Kurs.',
        'type'        => 'read',
        'ajax'        => true,
        'services'    => [],
    ],
];
