/**
 * <polaris-activity-level-histogram categories="5|3">: wie viele Studierende in welches Aktivitaetslevel
 * fallen (Vergleich mit dem Kursdurchschnitt der letzten 7 Tage). Benoetigt polaris-tiles.js und die Engine
 * `moodle_student_engagement_risk` (students[*].recent_7_days_count, total_students). Optional liefert der
 * Host per configureHost({getEnrolledCount}) die Zahl der eingeschriebenen Studierenden.
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-activity-level-histogram')) { return; }

    T.registerStrings('activity-level-histogram', {
        de: {none: 'keine Aktivität', low: 'niedrig', medium: 'mittel', high: 'hoch', veryHigh: 'sehr hoch',
             noData: 'Noch keine ausreichenden Daten für diesen Kurs.', noActivity: 'Keine Aktivität in den letzten 7 Tagen für diesen Kurs.',
             reach: '{active} von {enrolled} eingeschriebenen Studierenden waren je aktiv', never: ' ({n} noch nie)',
             headline: 'Verteilung über {n} Studierende, die je aktiv waren',
             disclaimer: 'Illustrativer Prototyp – Schwellenwerte nicht empirisch validiert.'},
        en: {none: 'no activity', low: 'low', medium: 'medium', high: 'high', veryHigh: 'very high',
             noData: 'Not enough data for this course yet.', noActivity: 'No activity in the last 7 days for this course.',
             reach: '{active} of {enrolled} enrolled students have ever been active', never: ' ({n} never)',
             headline: 'Distribution across {n} students who have ever been active',
             disclaimer: 'Illustrative prototype – thresholds not empirically validated.'}
    });

    // Kategorie-Index je Anteil am Kursdurchschnitt (ratio) - Schwellen 30% / 100% / 200%.
    var MODES = {
        5: {labels: ['none', 'low', 'medium', 'high', 'veryHigh'], index: function(count, avg) {
            if (count === 0) { return 0; }
            if (avg <= 0) { return 4; }
            var r = count / avg;
            return r < 0.3 ? 1 : r < 1 ? 2 : r < 2 ? 3 : 4;
        }},
        3: {labels: ['low', 'medium', 'high'], index: function(count, avg) {
            if (avg <= 0) { return 2; }
            var r = count / avg;
            return r < 0.3 ? 0 : r < 1 ? 1 : 2;
        }}
    };

    class PolarisActivityLevelHistogram extends T.Tile {
        static get tileConfig() {
            return {scope: 'activity-level-histogram', engine: 'moodle_student_engagement_risk', periods: null, showUpdated: true};
        }

        renderBody(latest, period, body) {
            var S = function(k, p) { return T.t('activity-level-histogram', k, p); };
            var mode = MODES[this.getAttribute('categories')] || MODES[5];
            var reach = document.createElement('div');
            reach.style.cssText = 'font-size:0.8rem;color:#777;margin-bottom:2px;';
            var headline = document.createElement('div');
            headline.style.cssText = 'font-size:0.85rem;color:#555;margin-bottom:10px;';
            body.appendChild(reach);
            body.appendChild(headline);

            if (!latest.total_students || !latest.students) { headline.textContent = S('noData'); return; }
            var values = Object.keys(latest.students).map(function(id) { return latest.students[id].recent_7_days_count || 0; });
            T.getEnrolledCount().then(function(enrolled) {
                if (!enrolled) { return; }
                var never = Math.max(0, enrolled - latest.total_students);
                reach.textContent = S('reach', {active: latest.total_students, enrolled: enrolled}) + (never ? S('never', {n: never}) : '');
            });
            if (Math.max.apply(null, values.concat([0])) === 0) { headline.textContent = S('noActivity'); return; }

            var avg = values.reduce(function(a, b) { return a + b; }, 0) / values.length;
            var buckets = mode.labels.map(function() { return 0; });
            values.forEach(function(v) { buckets[mode.index(v, avg)]++; });
            headline.textContent = S('headline', {n: latest.total_students});
            var maxBucket = Math.max.apply(null, buckets.concat([1]));

            var chart = document.createElement('div');
            chart.style.cssText = 'display:flex;align-items:flex-end;gap:10px;height:110px;';
            chart.innerHTML = buckets.map(function(count) {
                var pct = count === 0 ? 0 : Math.max(4, count / maxBucket * 100);
                return '<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%;">'
                    + '<div style="font-size:0.7rem;color:#555;margin-bottom:2px;">' + (count > 0 && count < 25 ? '&lt;25' : count) + '</div>'
                    + '<div style="width:100%;height:' + pct + '%;background:#a63391;border-radius:2px 2px 0 0;"></div></div>';
            }).join('');
            var labels = document.createElement('div');
            labels.style.cssText = 'display:flex;gap:10px;font-size:0.7rem;color:#666;margin-top:4px;text-align:center;';
            labels.innerHTML = mode.labels.map(function(k) { return '<div style="flex:1;">' + T.esc(S(k)) + '</div>'; }).join('');
            var note = document.createElement('div');
            note.style.cssText = 'font-size:0.75rem;color:#999;margin-top:8px;';
            note.textContent = S('disclaimer');
            body.appendChild(chart);
            body.appendChild(labels);
            body.appendChild(note);
        }
    }
    T.define('polaris-activity-level-histogram', PolarisActivityLevelHistogram);
})();
