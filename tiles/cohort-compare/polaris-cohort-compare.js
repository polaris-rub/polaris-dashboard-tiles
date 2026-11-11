/**
 * <polaris-cohort-compare>: Moodle-Aktivitaet und Klausurerfolg im Kohortenvergleich (Moodle + Dynexite).
 * Drei gleich grosse Gruppen nach Moodle-Aktivitaet: durchschnittliches Klausurergebnis, Anteil bestanden,
 * Anteil nicht angetreten, dazu je Person ein anonymer Punkt. Benoetigt polaris-tiles.js und die Engine
 * `dynexite_moodle_cohorts` (siehe manifest.json).
 *
 * Attribute: title, badge, data-basis, engine (optional), hints-url und hints-url-en (optional: PDF mit didaktischen
 * Hinweisen je Sprache, erscheint als Symbol "Didaktische Hinweise" oberhalb des Diagramms).
 * Kind-Element <div data-info>...</div>: HTML fuer das Info-Modal.
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-cohort-compare')) { return; }

    // Aktivitaetsstufen: eine Farbe in drei Helligkeiten (hell = wenig, dunkel = viel), passend zum POLARIS-Violett.
    var COLORS = ['#dcb1d4', '#b8639f', '#7b256a'];
    var INK = '#2b3441', MUTED = '#607088', GRID = 'rgba(67,89,113,0.18)';

    T.registerStrings('cohort-compare', {
        de: {
            low: 'wenig aktiv', mid: 'mittel aktiv', high: 'sehr aktiv', events: 'Ereignisse', people: 'Personen',
            finalMean: 'Durchschnittliches Klausurergebnis', finalMeanSub: 'Prozent der erreichbaren Punkte',
            passed: 'Klausur bestanden', passedSub: 'Anteil der Angetretenen',
            noShow: 'Nicht zur Klausur angetreten', noShowSub: 'Anteil der Gruppe',
            scatter: 'Jede Person ein Punkt: Moodle-Aktivität gegen Klausurergebnis',
            scatterSub: 'Jeder Punkt ist eine Person, die zur Klausur angetreten ist. Nach rechts: mehr Moodle-Ereignisse im Kurs (Zugriffe und Aktionen). '
                + 'Nach oben: mehr Prozent der Klausurpunkte. Über der gestrichelten Linie (50 %) gilt die Klausur als bestanden. '
                + 'Die gepunkteten senkrechten Linien trennen die drei Aktivitätsgruppen.',
            xAxis: 'Moodle-Ereignisse im Kurs', yAxis: 'Klausurergebnis (% der Punkte)', midterm: 'Zwischentest', final: 'Klausur', notTaken: 'nicht angetreten',
            hints: 'Didaktische Hinweise (PDF)', hintsTip: 'Didaktische Hinweise zu dieser Auswertung öffnen (PDF)',
            midtermR: 'Zwischentest und Klausur hängen nur schwach zusammen (r = {r}, {n} Personen). Die Moodle-Aktivität erklärt mehr.',
            midtermRStrong: 'Zwischentest und Klausur: Zusammenhang r = {r} ({n} Personen).',
            basisBefore: 'Gezählt werden die Moodle-Ereignisse bis zum Klausurtag ({date}).',
            basisTotal: 'Gezählt wird die gesamte Moodle-Aktivität, weil vor der Klausur ({date}) zu wenige Daten vorliegen.',
            noExam: 'Für diesen Kurs liegen noch keine Dynexite-Prüfungsdaten vor.',
            tooFew: 'Zu wenige Studierende für einen Gruppenvergleich (mindestens 15 nötig).',
            tooSmall: 'Die Moodle-Aktivität trennt die Studierenden nicht in drei ausreichend große Gruppen.'
        },
        en: {
            low: 'low activity', mid: 'medium activity', high: 'high activity', events: 'events', people: 'people',
            finalMean: 'Average exam result', finalMeanSub: 'percent of attainable points',
            passed: 'Exam passed', passedSub: 'share of those who took it',
            noShow: 'Did not take the exam', noShowSub: 'share of the group',
            scatter: 'One dot per person: Moodle activity vs. exam result',
            scatterSub: 'Each dot is one person who took the exam. Further right: more Moodle events in the course (page views and actions). '
                + 'Higher up: more percent of the exam points. Above the dashed line (50 %) the exam counts as passed. '
                + 'The dotted vertical lines separate the three activity groups.',
            xAxis: 'Moodle events in the course', yAxis: 'Exam result (% of points)', midterm: 'Midterm', final: 'Exam', notTaken: 'did not take it',
            hints: 'Didactic notes (PDF)', hintsTip: 'Open didactic notes for this analysis (PDF)',
            midtermR: 'Midterm and exam are only weakly related (r = {r}, {n} people). Moodle activity explains more.',
            midtermRStrong: 'Midterm and exam: correlation r = {r} ({n} people).',
            basisBefore: 'Counts Moodle events up to the exam day ({date}).',
            basisTotal: 'Counts all Moodle activity because there is too little data before the exam ({date}).',
            noExam: 'There is no Dynexite exam data for this course yet.',
            tooFew: 'Too few students for a group comparison (at least 15 needed).',
            tooSmall: 'Moodle activity does not split the students into three large enough groups.'
        }
    });
    function s(key, params) { return T.t('cohort-compare', key, params); }
    function esc(x) { return T.esc(x); }
    function num(x, digits) { return x.toLocaleString(T.language() === 'en' ? 'en-GB' : 'de-DE', {minimumFractionDigits: digits || 0, maximumFractionDigits: digits || 0}); }
    function dateDe(iso) { var p = iso.split('-'); return T.language() === 'en' ? iso : p[2] + '.' + p[1] + '.' + p[0]; }
    var NAMES = ['low', 'mid', 'high'];

    function cohortRange(c) { return c.activity_min + '–' + c.activity_max + ' ' + s('events'); }

    function legendHtml(cohorts) {
        return cohorts.map(function(c, i) {
            return '<span style="display:inline-flex;align-items:center;gap:6px;"><span style="width:12px;height:12px;border-radius:3px;background:'
                + COLORS[i] + ';display:inline-block;"></span><b style="color:' + INK + ';">' + esc(s(NAMES[i])) + '</b> ('
                + esc(cohortRange(c)) + ', ' + c.n + ' ' + esc(s('people')) + ')</span>';
        }).join('');
    }

    // Waagerechte Balken aus HTML (keine SVG-Skalierung, die Schrift bleibt in jeder Spaltenbreite gleich gross):
    // eine Zeile je Gruppe, Balkenlaenge = Prozentwert (0-100 %).
    function barPanel(title, sub, cohorts, field) {
        var rows = cohorts.map(function(c, i) {
            var v = c[field];
            var tip = esc(s(NAMES[i])) + ' (' + esc(cohortRange(c)) + '): ' + (v === null ? '–' : v + ' %') + ' · ' + c.n + ' ' + esc(s('people'));
            var width = v === null ? 0 : Math.max(v, v > 0 ? 1.5 : 0);
            return '<div title="' + tip + '" style="display:flex;align-items:center;gap:8px;margin:5px 0;">'
                + '<div style="width:84px;flex:none;font-size:0.72rem;color:' + MUTED + ';">' + esc(s(NAMES[i])) + '</div>'
                + '<div style="flex:1;height:18px;background:#eef0f4;border-radius:4px;overflow:hidden;">'
                + '<div style="width:' + width + '%;height:100%;background:' + COLORS[i] + ';border-radius:0 4px 4px 0;'
                + (v === 0 ? 'min-width:2px;' : '') + '"></div></div>'
                + '<div style="width:38px;flex:none;text-align:right;font-size:0.8rem;font-weight:600;color:' + INK + ';">'
                + (v === null ? '–' : v + ' %') + '</div></div>';
        }).join('');
        return '<div style="margin-bottom:12px;"><div style="font-size:0.85rem;font-weight:600;color:' + INK + ';">' + esc(title)
            + '</div><div style="font-size:0.72rem;color:' + MUTED + ';margin-bottom:2px;">' + esc(sub) + '</div>' + rows + '</div>';
    }

    // Streudiagramm: x = Moodle-Ereignisse, y = Klausurergebnis in %, Farbe = Gruppe.
    // width = tatsaechliche Breite der Spalte in Pixeln: Das Diagramm wird in dieser Breite gezeichnet, nicht skaliert,
    // damit Schrift und Punkte bei breiter Kachel nicht mitwachsen. Y-Skala links und rechts, darunter die drei Gruppen.
    function scatterSvg(latest, width) {
        var W = Math.max(width || 640, 300), H = 308, L = 58, R = W - 52, Tp = 14, B = 242, out = '';
        var maxX = Math.max.apply(null, latest.cohorts.map(function(c) { return c.activity_max; })) * 1.05 || 1;
        function xm(v) { return L + (R - L) * v / maxX; }
        function ym(v) { return B - (B - Tp) * v / 100; }
        [0, 25, 50, 75, 100].forEach(function(v) {
            out += '<line x1="' + L + '" x2="' + R + '" y1="' + ym(v) + '" y2="' + ym(v) + '" stroke="' + (v === 50 ? MUTED : GRID) + '" stroke-width="' + (v === 50 ? 1.2 : 1)
                + '"' + (v === 50 ? ' stroke-dasharray="6 5"' : '') + '/>'
                + '<text x="' + (L - 8) + '" y="' + (ym(v) + 4) + '" text-anchor="end" font-size="10" fill="' + MUTED + '">' + v + ' %</text>'
                + '<text x="' + (R + 8) + '" y="' + (ym(v) + 4) + '" text-anchor="start" font-size="10" fill="' + MUTED + '">' + v + ' %</text>';
        });
        out += '<text transform="translate(12 ' + ((Tp + B) / 2) + ') rotate(-90)" text-anchor="middle" font-size="10.5" fill="' + MUTED + '">' + esc(s('yAxis')) + '</text>';
        var step = (W > 700 && maxX > 100) ? 50 : (maxX > 200 ? 100 : (maxX > 80 ? 50 : 10));
        for (var v = 0; v <= maxX; v += step) {
            out += '<text x="' + xm(v) + '" y="' + (B + 15) + '" text-anchor="middle" font-size="10" fill="' + MUTED + '">' + v + '</text>';
        }
        var edges = [0, latest.thresholds.t1 + 0.5, latest.thresholds.t2 + 0.5, maxX];
        [edges[1], edges[2]].forEach(function(t) {
            out += '<line x1="' + xm(t) + '" x2="' + xm(t) + '" y1="' + Tp + '" y2="' + (B + 24) + '" stroke="' + GRID + '" stroke-dasharray="2 4"/>';
        });
        NAMES.forEach(function(name, i) {
            var cx = xm((edges[i] + edges[i + 1]) / 2), label = s(name), half = label.length * 2.9;
            out += '<circle cx="' + (cx - half - 8) + '" cy="' + (B + 30) + '" r="4" fill="' + COLORS[i] + '"/>'
                + '<text x="' + cx + '" y="' + (B + 34) + '" text-anchor="middle" font-size="10" font-weight="600" fill="' + INK + '">' + esc(label) + '</text>';
        });
        out += '<text x="' + ((L + R) / 2) + '" y="' + (B + 54) + '" text-anchor="middle" font-size="10.5" fill="' + MUTED + '">' + esc(s('xAxis')) + '</text>';
        latest.points.forEach(function(p) {
            var tip = esc(s(NAMES[p.c])) + ', ' + p.m + ' ' + esc(s('events')) + '\n' + esc(s('final')) + ': ' + num(p.k, 1) + ' %\n'
                + esc(s('midterm')) + ': ' + (p.z === null ? esc(s('notTaken')) : num(p.z, 1) + ' %');
            out += '<circle cx="' + xm(p.m).toFixed(1) + '" cy="' + ym(p.k).toFixed(1) + '" r="4.5" fill="' + COLORS[p.c]
                + '" stroke="#fff" stroke-width="1.6" style="cursor:pointer;"><title>' + tip + '</title></circle>';
        });
        out += '<line x1="' + L + '" x2="' + R + '" y1="' + B + '" y2="' + B + '" stroke="' + MUTED + '" stroke-opacity="0.5" stroke-width="1.5"/>';
        return '<svg viewBox="0 0 ' + W + ' ' + H + '" style="width:100%;max-width:' + W + 'px;height:auto;" role="img" aria-label="' + esc(s('scatter')) + '">' + out + '</svg>';
    }

    var HINT_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        + 'stroke-linejoin="round" aria-hidden="true"><path d="M9 18h6"/><path d="M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7c.7.6 1 1.4 1 2.3h6c0-.9.3-1.7 1-2.3A7 7 0 0 0 12 2z"/></svg>';

    class PolarisCohortCompare extends T.Tile {
        static get tileConfig() {
            return {scope: 'cohort-compare', engine: 'dynexite_moodle_cohorts', periods: null, showUpdated: true};
        }

        onDisconnect() {
            if (this._resizeObserver) { this._resizeObserver.disconnect(); this._resizeObserver = null; }
        }

        renderBody(latest, period, body) {
            var msg = {no_exam_data: 'noExam', too_few_students: 'tooFew', cohorts_too_small: 'tooSmall'}[latest.status];
            if (latest.status !== 'ok') { body.textContent = s(msg || 'noExam'); return; }

            var top = document.createElement('div');
            top.style.cssText = 'display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-start;gap:8px 16px;margin-bottom:10px;';
            var legend = document.createElement('div');
            legend.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px 18px;font-size:0.75rem;color:#666;flex:1 1 320px;';
            legend.innerHTML = legendHtml(latest.cohorts);
            top.appendChild(legend);
            var hintsUrl = this._attr('hints-url');   // hints-url-en für Englisch, sonst hints-url
            if (hintsUrl) {
                var a = document.createElement('a');
                a.href = hintsUrl;
                a.target = '_blank';
                a.rel = 'noopener';
                a.title = s('hintsTip');
                a.style.cssText = 'display:inline-flex;align-items:center;gap:6px;font-size:0.78rem;font-weight:600;color:#7b256a;text-decoration:none;'
                    + 'border:1px solid #aebbd1;border-radius:999px;padding:4px 12px 4px 9px;background:#fff;white-space:nowrap;';
                a.innerHTML = HINT_ICON + '<span>' + esc(s('hints')) + '</span>';
                a.addEventListener('mouseenter', function() { a.style.borderColor = '#a63391'; });
                a.addEventListener('mouseleave', function() { a.style.borderColor = '#aebbd1'; });
                top.appendChild(a);
            }
            body.appendChild(top);

            // Zwei Spalten: links die drei Balkenblocke, rechts das Streudiagramm; auf schmalen Anzeigen untereinander.
            var row = document.createElement('div');
            row.style.cssText = 'display:flex;flex-wrap:wrap;gap:12px 32px;align-items:flex-start;margin-bottom:6px;';
            var bars = document.createElement('div');
            bars.style.cssText = 'flex:1 1 0;min-width:300px;';
            bars.innerHTML = barPanel(s('finalMean'), s('finalMeanSub'), latest.cohorts, 'final_mean_pct')
                + barPanel(s('passed'), s('passedSub'), latest.cohorts, 'passed_pct')
                + barPanel(s('noShow'), s('noShowSub'), latest.cohorts, 'no_show_pct');
            row.appendChild(bars);
            var scatter = document.createElement('div');
            scatter.style.cssText = 'flex:1 1 0;min-width:300px;';
            scatter.innerHTML = '<div style="font-size:0.85rem;font-weight:600;color:' + INK + ';">' + esc(s('scatter')) + '</div>'
                + '<div style="font-size:0.72rem;color:' + MUTED + ';margin-bottom:2px;">' + esc(s('scatterSub')) + '</div><div data-scatter></div>';
            row.appendChild(scatter);
            body.appendChild(row);
            var plot = scatter.querySelector('[data-scatter]');
            var drawnWidth = 0;
            function draw() {
                var w = Math.round(plot.clientWidth);
                if (!w || w === drawnWidth) { return; }
                drawnWidth = w;
                plot.innerHTML = scatterSvg(latest, w);
            }
            draw();
            if (!drawnWidth) { plot.innerHTML = scatterSvg(latest, 640); }
            if (window.ResizeObserver) {
                if (this._resizeObserver) { this._resizeObserver.disconnect(); }
                this._resizeObserver = new window.ResizeObserver(draw);
                this._resizeObserver.observe(plot);
            }

            var notes = document.createElement('div');
            notes.style.cssText = 'font-size:0.72rem;color:' + MUTED + ';margin-top:6px;line-height:1.5;';
            var lines = [s(latest.activity_basis === 'total' ? 'basisTotal' : 'basisBefore', {date: dateDe(latest.activity_cutoff)})];
            if (latest.midterm_final_r !== null && latest.midterm_final_r !== undefined) {
                lines.push(s(latest.midterm_final_r < 0.5 ? 'midtermR' : 'midtermRStrong', {r: num(latest.midterm_final_r, 2), n: latest.n_both}));
            }
            notes.innerHTML = lines.map(esc).join('<br>');
            body.appendChild(notes);
        }
    }
    T.define('polaris-cohort-compare', PolarisCohortCompare);
})();
