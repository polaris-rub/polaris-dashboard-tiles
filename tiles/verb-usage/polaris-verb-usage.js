/**
 * <polaris-verb-usage>: alle Lernaktivitaeten-Verben (beantwortet, abgegeben, ...) je Zeitraum als
 * Balkenliste; "angesehen" ist nach Inhaltstyp aufgeschluesselt. Benoetigt polaris-tiles.js und die
 * Engine `moodle_course_activity_over_time` (Felder verb_counts + activity_type_counts).
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-verb-usage')) { return; }

    T.registerStrings('verb-usage', {
        de: {viewed: 'Angesehen'},
        en: {viewed: 'Viewed'}
    });
    // "accessed" verwaessert sonst alle anderen Verben (wird nach Inhaltstyp aufgeschluesselt),
    // "hid" (Tab verlassen) zaehlt nicht als Lernaktivitaet.
    var EXCLUDED = ['accessed', 'hid'];

    class PolarisVerbUsage extends T.Tile {
        static get tileConfig() {
            return {scope: 'verb-usage', engine: 'moodle_course_activity_over_time', periods: T.ENGINE_PERIODS, showUpdated: true};
        }

        renderBody(latest, period, body) {
            if (!latest.verb_counts) { body.textContent = T.t('core', 'noData'); return; }
            var key = T.periodKey(period);
            var verbs = latest.verb_counts[key];
            var entries = verbs ? Object.keys(verbs).filter(function(k) { return EXCLUDED.indexOf(k) === -1; })
                .map(function(k) { return {label: T.t('verbs', k), count: verbs[k]}; }) : [];
            var access = latest.activity_type_counts && latest.activity_type_counts[key];
            if (access) {
                Object.keys(access).forEach(function(k) {
                    entries.push({label: T.t('verb-usage', 'viewed') + ': ' + T.t('activity-types', k), count: access[k]});
                });
            }
            if (!entries.length) { body.textContent = T.t('core', 'noPeriodData'); return; }
            body.innerHTML = T.barList(entries, {labelWidth: 140});
        }
    }
    T.define('polaris-verb-usage', PolarisVerbUsage);
})();
