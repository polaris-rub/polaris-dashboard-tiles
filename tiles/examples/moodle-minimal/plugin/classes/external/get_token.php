<?php
namespace local_polaris_example\external;

use core_external\external_api;
use core_external\external_function_parameters;
use core_external\external_single_structure;
use core_external\external_value;

defined('MOODLE_INTERNAL') || die();

/**
 * Tauscht den Provider-Token (nur serverseitig bekannt) gegen einen kurzlebigen Visualisierungs-Token
 * fuer GENAU diesen Kurs. Nur dieser Token gelangt in den Browser.
 */
class get_token extends external_api {
    public static function execute_parameters(): external_function_parameters {
        return new external_function_parameters(['courseid' => new external_value(PARAM_INT, 'Kurs-ID')]);
    }

    public static function execute(int $courseid): array {
        global $CFG;
        require_once($CFG->libdir . '/filelib.php');
        ['courseid' => $courseid] = self::validate_parameters(self::execute_parameters(), ['courseid' => $courseid]);

        // 1. Ist der angemeldete Nutzer in diesem Kurs berechtigt? (Hier entscheidet IHR System.)
        $context = \context_course::instance($courseid);
        self::validate_context($context);
        require_capability('local/polaris_example:view', $context);

        // 2. Token bei POLARIS anfordern: Kontext = dieser Kurs, erlaubt sind nur die konfigurierten Engines.
        $config = get_config('local_polaris_example');
        $engines = array_values(array_filter(array_map('trim', explode(',', (string) $config->engines))));
        $client = new \curl();
        $client->setHeader(['Authorization: Basic ' . $config->provider_token, 'Content-Type: application/json']);
        $response = $client->post(
            rtrim($config->api_url, '/') . '/api/v1/provider/visualization-tokens/create',
            json_encode(['engines_with_context' => $engines, 'engines' => [], 'context_id' => 'course_' . $courseid])
        );
        $status = (int) ($client->get_info()['http_code'] ?? 0);
        $data = json_decode((string) $response, true);
        if ($status !== 200 || empty($data['token'])) {
            throw new \moodle_exception('tokenfailed', 'local_polaris_example', '', $status);
        }
        return ['token' => $data['token']];
    }

    public static function execute_returns(): external_single_structure {
        return new external_single_structure(['token' => new external_value(PARAM_RAW, 'Visualisierungs-Token')]);
    }
}
