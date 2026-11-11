<?php
// Admin-Einstellungen: Website-Administration > Plugins > Lokale Plugins > POLARIS-Beispiel.
defined('MOODLE_INTERNAL') || die();

if ($hassiteconfig) {
    $settings = new admin_settingpage('local_polaris_example', get_string('pluginname', 'local_polaris_example'));
    $ADMIN->add('localplugins', $settings);

    // Adresse der POLARIS-Provider-API.
    $settings->add(new admin_setting_configtext('local_polaris_example/api_url',
        get_string('api_url', 'local_polaris_example'), get_string('api_url_desc', 'local_polaris_example'),
        'https://polaris.example.de', PARAM_URL));

    // Provider-Token Ihrer Hochschule: bleibt IMMER auf dem Server, gelangt nie in den Browser.
    $settings->add(new admin_setting_configpasswordunmask('local_polaris_example/provider_token',
        get_string('provider_token', 'local_polaris_example'), get_string('provider_token_desc', 'local_polaris_example'), ''));

    // Engines, deren Ergebnisse die Kachel sehen darf (kommagetrennt).
    $settings->add(new admin_setting_configtext('local_polaris_example/engines',
        get_string('engines', 'local_polaris_example'), get_string('engines_desc', 'local_polaris_example'),
        'moodle_demo_cohort_trend', PARAM_RAW));
}
