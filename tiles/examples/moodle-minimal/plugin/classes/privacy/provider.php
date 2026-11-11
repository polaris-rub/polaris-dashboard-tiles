<?php
namespace local_polaris_example\privacy;

defined('MOODLE_INTERNAL') || die();

// Das Plugin speichert selbst keine personenbezogenen Daten (Pflicht-Angabe fuer Moodle).
class provider implements \core_privacy\local\metadata\null_provider {
    public static function get_reason(): string {
        return 'privacy:metadata';
    }
}
