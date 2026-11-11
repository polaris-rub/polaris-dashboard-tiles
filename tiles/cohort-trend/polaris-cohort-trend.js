/**
 * <polaris-cohort-trend>: Verlauf der taeglichen Aktivitaet je Kohorte ueber
 * das Semester. Benoetigt polaris-tiles.js (Basis + Host-Schnittstelle) und die
 * Engine `moodle_demo_cohort_trend` (siehe manifest.json / README.md).
 *
 * Attribute: title, badge, data-basis, engine (optional, Default siehe unten).
 * Kind-Element <div data-info>...</div>: HTML fuer das Info-Modal.
 * Kohorten (Schluessel, Farbe, Anzeigename je Sprache) aus Attribut `cohorts` (JSON), Default siehe DEFAULT_COHORTS.
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-cohort-trend')) { return; }

    // key = Schluessel im Engine-Ergebnis, label = Anzeigename (String oder {de, en}).
    var DEFAULT_COHORTS = [
        {key: 'aktiv', color: '#a63391', label: {de: 'aktiv', en: 'active'}},
        {key: 'abfallend', color: '#ff793f', label: {de: 'abfallend', en: 'declining'}},
        {key: 'inaktiv', color: '#607088', label: {de: 'inaktiv', en: 'inactive'}}
    ];
    function cohortLabel(c) {
        var l = c.label;
        if (!l) { return c.key; }
        return typeof l === 'string' ? l : (l[T.language()] || l.de || c.key);
    }

    T.registerStrings('cohort-trend', {
        de: {tooShort: 'Noch nicht genug Tage für einen Verlauf (mindestens 2 nötig).', noPeriodData: 'Keine Daten für diesen Zeitraum.',
             access: 'Zugriff', accesses: 'Zugriffe'},
        en: {tooShort: 'Not enough days for a trend yet (at least 2 needed).', noPeriodData: 'No data for this period.',
             access: 'access', accesses: 'accesses'}
    });

    function formatDateDe(isoDate) {
        var p = isoDate.split('-');
        return p.length === 3 ? p[2] + '.' + p[1] + '.' + p[0] : isoDate;
    }

    // Tagesdaten ({"YYYY-MM-DD": {kohorte: anzahl}}) auf den gewaehlten Zeitraum begrenzen.
    function filterDaily(daily, period) {
        if (period === 'total') { return daily; }
        var from, to;
        if (period === 'last_7_days' || period === 'last_30_days') {
            to = new Date();
            from = new Date();
            from.setDate(from.getDate() - (period === 'last_7_days' ? 7 : 30));
            from.setHours(0, 0, 0, 0);
        } else {
            var sem = period === 'current_semester' ? T.semester.current() : T.semester.previous();
            from = sem.start;
            to = sem.end;
        }
        var out = {};
        Object.keys(daily).forEach(function(day) {
            var d = new Date(day + 'T12:00:00');
            if (d >= from && d <= to) { out[day] = daily[day]; }
        });
        return out;
    }

    function chartSvg(daily, cohorts) {
        var days = Object.keys(daily).sort();
        var series = {}, max = 1;
        cohorts.forEach(function(c) { series[c.key] = []; });
        days.forEach(function(day) {
            cohorts.forEach(function(c) {
                var v = (daily[day] && daily[day][c.key]) || 0;
                series[c.key].push(v);
                if (v > max) { max = v; }
            });
        });
        var width = 660, height = 160, padLeft = 44, padRight = 16, padTop = 22, padBottom = 34;
        var plotWidth = width - padLeft - padRight, plotHeight = height - padTop - padBottom;
        function xFor(i) { return padLeft + (i / (days.length - 1)) * plotWidth; }
        function yFor(v) { return padTop + plotHeight - (v / max) * plotHeight; }
        var grid = 'rgba(67,89,113,0.3)', out = '';
        for (var i = 0; i <= 12; i++) {
            var y = (padTop + (plotHeight / 12) * i).toFixed(1);
            out += '<line x1="' + padLeft + '" y1="' + y + '" x2="' + (width - padRight) + '" y2="' + y + '" stroke="' + grid + '" stroke-width="0.25"/>';
        }
        days.forEach(function(d, i) {
            var x = xFor(i).toFixed(1);
            out += '<line x1="' + x + '" y1="' + padTop + '" x2="' + x + '" y2="' + (height - padBottom) + '" stroke="' + grid + '" stroke-width="0.25"/>';
        });
        function label(x, yy, anchor, text) {
            return '<text x="' + x + '" y="' + yy + '" text-anchor="' + anchor + '" font-size="3.5" fill="#607088">' + text + '</text>';
        }
        var mid = Math.round(max / 2), midIdx = Math.floor((days.length - 1) / 2), axisY = height - padBottom + 16;
        out += label(padLeft - 4, yFor(0) + 1.5, 'end', '0') + label(padLeft - 4, yFor(mid) + 1.5, 'end', mid)
            + label(padLeft - 4, yFor(max) + 1.5, 'end', max)
            + label(padLeft, axisY, 'middle', formatDateDe(days[0])) + label(xFor(midIdx), axisY, 'middle', formatDateDe(days[midIdx]))
            + label(width - padRight, axisY, 'middle', formatDateDe(days[days.length - 1]));
        // Zeichenreihenfolge: letzte Kohorte zuerst (liegt unten), erste zuletzt (oben).
        cohorts.slice().reverse().forEach(function(c) {
            out += '<polyline points="' + series[c.key].map(function(v, i) { return xFor(i).toFixed(1) + ',' + yFor(v).toFixed(1); }).join(' ')
                + '" fill="none" stroke="' + c.color + '" stroke-width="0.4"/>';
        });
        cohorts.slice().reverse().forEach(function(c) {
            series[c.key].forEach(function(v, i) {
                out += '<circle cx="' + xFor(i).toFixed(1) + '" cy="' + yFor(v).toFixed(1) + '" r="1.2" fill="' + c.color
                    + '" opacity="0.5" style="cursor:pointer;"><title>' + cohortLabel(c) + ', ' + formatDateDe(days[i]) + ': ' + v + ' '
                    + T.t('cohort-trend', v === 1 ? 'access' : 'accesses') + '</title></circle>';
            });
        });
        return '<svg viewBox="0 0 ' + width + ' ' + height + '" style="width:100%;height:auto;">' + out + '</svg>';
    }

    class PolarisCohortTrend extends T.Tile {
        static get tileConfig() {
            return {scope: 'cohort-trend', engine: 'moodle_demo_cohort_trend',
                    periods: ['total', 'last_7_days', 'last_30_days', 'current_semester', 'previous_semester']};
        }

        renderBody(latest, period, body) {
            var cohorts = DEFAULT_COHORTS;
            try { if (this.getAttribute('cohorts')) { cohorts = JSON.parse(this.getAttribute('cohorts')); } } catch (e) { /* Default */ }
            var daily = latest.daily;
            var filtered = daily && filterDaily(daily, period);
            if (!filtered || !Object.keys(filtered).length) { body.textContent = T.t('cohort-trend', 'noPeriodData'); return; }
            if (Object.keys(filtered).length < 2) { body.textContent = T.t('cohort-trend', 'tooShort'); return; }

            var legend = document.createElement('div');
            legend.style.cssText = 'display:flex;flex-wrap:wrap;gap:16px;margin-bottom:8px;font-size:0.75rem;color:#666;';
            cohorts.forEach(function(c) {
                var item = document.createElement('span');
                item.innerHTML = '<span style="display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:4px;background:' + c.color + ';"></span>';
                item.appendChild(document.createTextNode(cohortLabel(c)));
                legend.appendChild(item);
            });
            var chart = document.createElement('div');
            chart.innerHTML = chartSvg(filtered, cohorts);
            var days = Object.keys(filtered).sort();
            var rangeText = formatDateDe(days[0]) + ' – ' + formatDateDe(days[days.length - 1]);
            body.appendChild(legend);
            body.appendChild(chart);
            this.setExport({
                svg: chart.querySelector('svg'),
                filename: 'kohorten-trend',
                rangeText: rangeText,
                legend: cohorts.map(function(c) { return {color: c.color, label: cohortLabel(c)}; })
            });
        }
    }
    T.define('polaris-cohort-trend', PolarisCohortTrend);
})();
