/**
 * <polaris-activity-time-stats>: zwei Kennzahlen zur zeitlichen Verteilung der Lernaktivitaet -
 * Wochenend-Anteil und Tageszeit-Verteilung (Tag/Abend/Nacht), je Zeitraum. Benoetigt polaris-tiles.js
 * und die Engine `moodle_course_activity_over_time` (Wochentag x Stunde je Zeitfenster).
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-activity-time-stats')) { return; }

    T.registerStrings('activity-time-stats', {
        de: {weekendShare: 'Wochenend-Anteil', weekendSub: 'Wochenende ggü. Werktagen',
             weekendTip: '<p>Anteil aller Aktivitäten im gewählten Zeitraum, die an einem Samstag oder Sonntag stattfanden (Sa 0 Uhr bis Mo 0 Uhr).</p>',
             timeOfDay: 'Tageszeit-Verteilung', day: 'Tag', evening: 'Abend', night: 'Nacht',
             timeSub: 'Tag 8–17 · Abend 18–23 · Nacht 23–8 Uhr',
             timeTip: '<p>Anteil aller Aktivitäten im gewählten Zeitraum je Tageszeit-Fenster: Tag (8–17 Uhr), Abend (18–23 Uhr), Nacht (23–8 Uhr).</p>'},
        en: {weekendShare: 'Weekend share', weekendSub: 'Weekend vs. weekdays',
             weekendTip: '<p>Share of all activity in the selected period that took place on a Saturday or Sunday (Sat 0:00 to Mon 0:00).</p>',
             timeOfDay: 'Time-of-day distribution', day: 'Day', evening: 'Evening', night: 'Night',
             timeSub: 'Day 8–17 · Evening 18–23 · Night 23–8',
             timeTip: '<p>Share of all activity in the selected period per time window: day (8–17), evening (18–23), night (23–8).</p>'}
    });

    // Farben aus der von RWTH gepflegten Palette (sharedStyles.js), keine neu erfundenen (Design-CI).
    var COLORS = {day: '#a63391', evening: '#17253d', night: '#607088'};

    // windowData: {monday: [24 Werte], ..., sunday: [...]} - Aktivitaeten je Wochentag und Stunde.
    function computeStats(windowData) {
        if (!windowData) { return null; }
        var byHour = new Array(24).fill(0), byDay = {}, total = 0;
        Object.keys(windowData).forEach(function(day) {
            var hours = windowData[day] || [];
            byDay[day] = hours.reduce(function(a, b) { return a + b; }, 0);
            total += byDay[day];
            hours.forEach(function(v, h) { byHour[h] += v; });
        });
        if (!total) { return {total: 0}; }
        var sum = function(a, from, to) { return a.slice(from, to).reduce(function(x, y) { return x + y; }, 0); };
        var dayViews = sum(byHour, 8, 18), eveningViews = sum(byHour, 18, 24);
        return {
            total: total,
            weekendPct: ((byDay.saturday || 0) + (byDay.sunday || 0)) / total * 100,
            dayPct: dayViews / total * 100,
            eveningPct: eveningViews / total * 100,
            nightPct: (total - dayViews - eveningViews) / total * 100
        };
    }

    function splitBar(segments, minWidth, height) {
        var sum = segments.reduce(function(a, s) { return a + s.pct; }, 0) || 1;
        return '<div style="display:flex;height:' + height + 'px;border-radius:3px;overflow:hidden;margin-top:4px;width:100%;min-width:' + minWidth + 'px;">'
            + segments.map(function(s, i) {
                var sep = i < segments.length - 1 && segments.length > 2 ? 'border-right:1px solid #fff;' : '';
                return '<div style="width:' + (s.pct / sum * 100) + '%;background:' + s.color + ';' + sep + '"></div>';
            }).join('') + '</div>';
    }

    function metric(minWidth, label, tip, valueHtml, barHtml, sub) {
        var col = document.createElement('div');
        col.style.cssText = 'display:flex;flex-direction:column;gap:0.15rem;min-width:' + minWidth + 'px;';
        var head = document.createElement('span');
        head.style.cssText = 'font-size:0.75rem;color:#666;';
        head.appendChild(document.createTextNode(label));
        head.appendChild(T.createInfoIcon(label, tip));
        col.appendChild(head);
        col.insertAdjacentHTML('beforeend', valueHtml + barHtml + '<span style="font-size:0.7rem;color:#666;">' + T.esc(sub) + '</span>');
        return col;
    }

    class PolarisActivityTimeStats extends T.Tile {
        static get tileConfig() {
            return {scope: 'activity-time-stats', engine: 'moodle_course_activity_over_time', periods: T.ENGINE_PERIODS, showUpdated: true};
        }

        renderBody(latest, period, body) {
            if (!latest.total) { body.textContent = T.t('core', 'noData'); return; }
            var stats = computeStats(latest[T.periodKey(period)]);
            if (!stats || !stats.total) { body.textContent = T.t('core', 'noPeriodData'); return; }
            var S = function(k) { return T.t('activity-time-stats', k); };
            var f = function(n) { return T.formatNumber(n, 1); };
            body.style.cssText = 'display:flex;flex-wrap:wrap;gap:1.5rem;';
            body.appendChild(metric(150, S('weekendShare'), S('weekendTip'),
                '<span style="font-size:1.15rem;font-weight:600;">' + f(stats.weekendPct) + '&nbsp;%</span>',
                splitBar([{pct: stats.weekendPct, color: '#a63391'}, {pct: 100 - stats.weekendPct, color: '#ddd'}], 120, 6),
                S('weekendSub')));
            body.appendChild(metric(220, S('timeOfDay'), S('timeTip'),
                '<div style="display:flex;gap:0.75rem;font-size:0.85rem;font-weight:600;">'
                    + '<span style="color:' + COLORS.day + ';">' + S('day') + ' ' + f(stats.dayPct) + '%</span>'
                    + '<span style="color:' + COLORS.evening + ';">' + S('evening') + ' ' + f(stats.eveningPct) + '%</span>'
                    + '<span style="color:' + COLORS.night + ';">' + S('night') + ' ' + f(stats.nightPct) + '%</span></div>',
                splitBar([{pct: stats.dayPct, color: COLORS.day}, {pct: stats.eveningPct, color: COLORS.evening},
                          {pct: stats.nightPct, color: COLORS.night}], 180, 12),
                S('timeSub')));
        }
    }
    T.define('polaris-activity-time-stats', PolarisActivityTimeStats);
})();
