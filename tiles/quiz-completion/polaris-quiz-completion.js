/**
 * <polaris-quiz-completion>: Anteil abgegebener Quiz-Versuche an den gestarteten Versuchen.
 * Benoetigt polaris-tiles.js und die Engine `moodle_course_activity_over_time`
 * (verb_counts.total: started / submitted).
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-quiz-completion')) { return; }

    T.registerStrings('quiz-completion', {
        de: {none: 'Noch keine Quiz-Versuche für diesen Kurs.', of: '{submitted} von {started} gestarteten Versuchen abgegeben'},
        en: {none: 'No quiz attempts for this course yet.', of: '{submitted} of {started} started attempts submitted'}
    });

    class PolarisQuizCompletion extends T.Tile {
        static get tileConfig() {
            return {scope: 'quiz-completion', engine: 'moodle_course_activity_over_time', periods: null, showUpdated: true};
        }

        renderBody(latest, period, body) {
            var counts = latest.verb_counts && latest.verb_counts.total;
            var started = (counts && counts.started) || 0, submitted = (counts && counts.submitted) || 0;
            if (!started) { body.textContent = T.t('quiz-completion', 'none'); return; }
            var pct = Math.round(submitted / started * 100);
            body.innerHTML = '<div style="font-size:1.25rem;font-weight:600;color:#7b256a;">' + pct + '%</div>'
                + '<div style="font-size:0.85rem;color:#555;margin:2px 0 10px;">'
                + T.esc(T.t('quiz-completion', 'of', {submitted: submitted, started: started})) + '</div>'
                + '<div style="background:#eee;border-radius:4px;height:10px;overflow:hidden;max-width:400px;">'
                + '<div style="width:' + Math.min(pct, 100) + '%;height:100%;background:#a63391;"></div></div>';
        }
    }
    T.define('polaris-quiz-completion', PolarisQuizCompletion);
})();
