/**
 * <polaris-live-demo>: Zugriffe in der aktuellen Stunde und Tagesverlauf, alle 5 Sekunden neu abgefragt.
 * Benoetigt polaris-tiles.js und die Engine `moodle_course_activity_over_time` (Feld today: Wochentag x Stunde).
 * Stunden sind UTC, weil die Engine sie so speichert.
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-live-demo')) { return; }

    T.registerStrings('live-demo', {
        de: {thisHour: 'Zugriffe in dieser Stunde', totalToday: '{n} insgesamt heute', hour: '{h} Uhr',
             hourTip: '{h} Uhr: {v} {unit}', access: 'Zugriff', accesses: 'Zugriffe',
             utcHint: 'Uhrzeiten in UTC (lokale Zeitzone gerade: {tz})'},
        en: {thisHour: 'accesses this hour', totalToday: '{n} in total today', hour: '{h}:00',
             hourTip: '{h}:00: {v} {unit}', access: 'access', accesses: 'accesses',
             utcHint: 'Times in UTC (local time zone right now: {tz})'}
    });
    var WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];

    class PolarisLiveDemo extends T.Tile {
        static get tileConfig() {
            return {scope: 'live-demo', engine: 'moodle_course_activity_over_time', periods: null, showUpdated: true, refreshMs: 5000};
        }

        renderBody(latest, period, body) {
            var S = function(k, p) { return T.t('live-demo', k, p); };
            body.innerHTML = '<div style="display:flex;align-items:baseline;gap:8px;margin-bottom:2px;">'
                + '<span data-r="count" style="font-size:1.75rem;font-weight:700;line-height:1.1;">–</span>'
                + '<span style="font-size:0.8rem;color:#666;">' + T.esc(S('thisHour')) + '</span>'
                + '<span data-r="dot" style="width:7px;height:7px;border-radius:50%;background:#a63391;margin-left:2px;"></span></div>'
                + '<div data-r="total" style="font-size:0.75rem;color:#999;margin-bottom:10px;"></div>'
                + '<div data-r="bars" style="display:flex;align-items:flex-end;gap:2px;height:32px;"></div>'
                + '<div data-r="labels" style="display:flex;gap:2px;font-size:0.7rem;color:#999;margin-top:2px;"></div>'
                + '<div data-r="utc" style="font-size:0.7rem;color:#999;margin-top:4px;"></div>';
            this._r = {};
            [].forEach.call(body.querySelectorAll('[data-r]'), function(el) { this._r[el.getAttribute('data-r')] = el; }.bind(this));
            // Stunden-Beschriftung als 24 Spalten wie die Balken selbst (sonst verschiebt sie sich gegenueber den Balken).
            this._r.labels.innerHTML = Array.from({length: 24}, function(_, h) {
                var show = h === 0 || h === 6 || h === 12 || h === 18 || h === 23;
                return '<div style="flex:1;text-align:center;">' + (show ? T.esc(S('hour', {h: h})) : '') + '</div>';
            }).join('');
            // Offset dynamisch statt hartcodiert, sonst waere der Hinweis im Winter (CET) falsch.
            var off = -(new Date().getTimezoneOffset() / 60);
            var tz = off === 0 ? 'UTC' : 'UTC' + (off > 0 ? '+' : '') + off;
            this._r.utc.textContent = S('utcHint', {tz: tz});
            var visible = true;
            this._dotTimer = setInterval(function() { visible = !visible; this._r.dot.style.opacity = visible ? '1' : '0.25'; }.bind(this), 700);
            this.updateBody(latest);
        }

        updateBody(latest) {
            if (!latest.today) { return; }
            var S = function(k, p) { return T.t('live-demo', k, p); };
            var hours = latest.today[WEEKDAYS[new Date().getUTCDay()]] || new Array(24).fill(0);
            var total = hours.reduce(function(a, b) { return a + b; }, 0);
            // UTC, nicht lokale Stunde: die Engine speichert die Stunde per astimezone(utc).
            var now = new Date().getUTCHours();
            this._r.count.textContent = hours[now];
            this._r.total.textContent = S('totalToday', {n: total});
            var max = Math.max.apply(null, hours.concat([1]));
            this._r.bars.innerHTML = hours.map(function(v, h) {
                var tip = S('hourTip', {h: h, v: v, unit: S(v === 1 ? 'access' : 'accesses')});
                return '<div title="' + T.esc(tip) + '" style="flex:1;height:' + Math.max(4, v / max * 100) + '%;background:'
                    + (h === now ? '#a63391' : '#e2e8f0') + ';border-radius:2px 2px 0 0;"></div>';
            }).join('');
        }

        onDisconnect() { if (this._dotTimer) { clearInterval(this._dotTimer); this._dotTimer = null; } }
    }
    T.define('polaris-live-demo', PolarisLiveDemo);
})();
