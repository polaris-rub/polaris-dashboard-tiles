<?php
// Minimalbeispiel: Moodle-Plugin, das eine POLARIS-Kachel einbindet.
defined('MOODLE_INTERNAL') || die();

$plugin->component = 'local_polaris_example';
$plugin->version   = 2026092200;
$plugin->requires  = 2023042400; // Moodle 4.2 (core_external\external_api).
$plugin->maturity  = MATURITY_ALPHA;
$plugin->release   = 'v0.1 (Beispiel)';
