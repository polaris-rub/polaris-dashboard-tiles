<?php
// Wer darf das Beispiel-Dashboard sehen? Hier: Lehrende und Manager im jeweiligen Kurs.
defined('MOODLE_INTERNAL') || die();

$capabilities = [
    'local/polaris_example:view' => [
        'captype' => 'read',
        'contextlevel' => CONTEXT_COURSE,
        'archetypes' => ['editingteacher' => CAP_ALLOW, 'manager' => CAP_ALLOW],
    ],
];
