/**
 * <polaris-module-usage>: Zugriffe je Aktivitaetstyp (Buch, Quiz, Material, ...) als Balkenliste,
 * je Zeitraum. Benoetigt polaris-tiles.js und die Engine `moodle_course_activity_over_time`
 * (Feld activity_type_counts, siehe manifest.json).
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-module-usage')) { return; }

    class PolarisModuleUsage extends T.Tile {
        static get tileConfig() {
            return {scope: 'module-usage', engine: 'moodle_course_activity_over_time', periods: T.ENGINE_PERIODS, showUpdated: true};
        }

        renderBody(latest, period, body) {
            var all = latest.activity_type_counts;
            if (!all) { body.textContent = T.t('core', 'noData'); return; }
            var counts = all[T.periodKey(period)];
            if (!counts || !Object.keys(counts).length) { body.textContent = T.t('core', 'noPeriodData'); return; }
            var entries = Object.keys(counts).map(function(k) { return {label: T.t('activity-types', k), count: counts[k]}; });
            body.innerHTML = T.barList(entries, {labelWidth: 64});
        }
    }
    T.define('polaris-module-usage', PolarisModuleUsage);
})();
