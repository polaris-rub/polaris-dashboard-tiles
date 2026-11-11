/**
 * POLARIS-Kacheln: gemeinsame Basis (host-unabhaengig, reines JavaScript, kein Build).
 *
 * Ziel: eine Kachel ist ein eigenstaendiges Custom Element, das nur ueber die
 * kleine Host-Schnittstelle unten mit ihrer Umgebung (Moodle, ILIAS, ...)
 * spricht. Nichts in den Kacheln selbst kennt Moodle.
 *
 * Host-Schnittstelle (vom einbindenden System EINMAL aufzurufen):
 *
 *   PolarisTiles.configureHost({
 *       apiUrl:    'https://polaris.example.de',      // Basis-URL der Polaris-Provider-API
 *       getToken:  function() { return Promise.resolve('<visualisation-token>'); },
 *       language:  'de'                               // optional, sonst <html lang>
 *   });
 *
 * Danach genuegt <polaris-cohort-trend></polaris-cohort-trend> o.ae. im Markup.
 */
(function() {
    'use strict';
    if (window.PolarisTiles) { return; }

    var host = null;
    var hostReadyResolvers = [];
    var resultPromise = null;

    function configureHost(config) {
        if (!config || !config.apiUrl || typeof config.getToken !== 'function') {
            throw new Error('PolarisTiles.configureHost: apiUrl und getToken() sind Pflicht.');
        }
        host = config;
        resultPromise = null;
        tokenPromise = null;
        hostReadyResolvers.splice(0).forEach(function(resolve) { resolve(host); });
    }

    function whenHostReady() {
        if (host) { return Promise.resolve(host); }
        return new Promise(function(resolve) { hostReadyResolvers.push(resolve); });
    }

    // Alle Kacheln einer Seite teilen sich EINEN Abruf der Engine-Ergebnisse
    // (der Endpunkt liefert die Ergebnisse aller Engines des Kontexts). Der Token
    // wird einmal geholt und wiederverwendet; {fresh: true} (Kacheln mit Auto-
    // Aktualisierung) ruft die Ergebnisse neu ab, ohne neuen Token.
    var tokenPromise = null;
    function getToken() {
        if (!tokenPromise) {
            tokenPromise = whenHostReady().then(function(h) { return h.getToken(); });
            tokenPromise.catch(function() { tokenPromise = null; });
        }
        return tokenPromise;
    }
    function fetchResults(opts) {
        if (resultPromise && !(opts && opts.fresh)) { return resultPromise; }
        var p = whenHostReady().then(function(h) {
            return getToken().then(function(token) {
                if (!token) { throw new Error('Kein Token'); }
                return fetch(h.apiUrl.replace(/\/$/, '') + '/api/v1/provider/result',
                    {headers: {Authorization: 'Basic ' + token}});
            });
        }).then(function(r) {
            if (!r.ok) {
                if (r.status === 401 || r.status === 403) { tokenPromise = null; }
                throw new Error('HTTP ' + r.status);
            }
            return r.json();
        });
        resultPromise = p;
        p.catch(function() { if (resultPromise === p) { resultPromise = null; } });
        return p;
    }
    // Optionaler Host-Aufruf: Zahl der eingeschriebenen Studierenden (nur fuer Kacheln, die sie zeigen).
    function getEnrolledCount() {
        return whenHostReady().then(function(h) {
            return typeof h.getEnrolledCount === 'function' ? h.getEnrolledCount() : null;
        }).catch(function(e) { window.console.error('Einschreibezahl-Abruf fehlgeschlagen', e); return null; });
    }

    // ---- Texte (DE/EN), pro Kachel registrierbar ---------------------------
    var dictionaries = {};
    function registerStrings(scope, dict) { dictionaries[scope] = dict; }
    function language() {
        var l = (host && host.language) || document.documentElement.lang || 'de';
        return l.toLowerCase().indexOf('en') === 0 ? 'en' : 'de';
    }
    function t(scope, key, params) {
        var dict = dictionaries[scope] || {};
        var text = (dict[language()] || dict.de || {})[key];
        if (text === undefined) { text = key; }
        Object.keys(params || {}).forEach(function(k) { text = text.replace('{' + k + '}', params[k]); });
        return text;
    }

    // ---- Semester (SoSe 1.4.-30.9., WiSe 1.10.-31.3.) ----------------------
    // Schluessel muessen zu semester_key() in den Engines passen
    // (z.B. moodle_course_engagement_overview/main.py).
    var semester = (function() {
        function pad2(n) { return (n < 10 ? '0' : '') + n; }
        function semesterFor(date) {
            var m = date.getMonth() + 1, y = date.getFullYear();
            if (m >= 4 && m <= 9) {
                return {key: 'sose' + y, label: 'SoSe ' + y,
                        start: new Date(y, 3, 1, 0, 0, 0), end: new Date(y, 8, 30, 23, 59, 59)};
            }
            var startYear = (m >= 10) ? y : y - 1, endYear = startYear + 1;
            return {key: 'wise' + startYear + '_' + endYear,
                    label: 'WiSe ' + pad2(startYear % 100) + '/' + pad2(endYear % 100),
                    start: new Date(startYear, 9, 1, 0, 0, 0), end: new Date(endYear, 2, 31, 23, 59, 59)};
        }
        function current() { return semesterFor(new Date()); }
        function previous() {
            return semesterFor(new Date(current().start.getTime() - 24 * 60 * 60 * 1000));
        }
        return {semesterFor: semesterFor, current: current, previous: previous};
    })();

    // ---- Zeitraum-Auswahl --------------------------------------------------
    var PERIOD_LABELS = {
        de: {total: 'Gesamter Zeitraum', today: 'Heute', yesterday: 'Gestern', last_7_days: 'Letzte 7 Tage',
             last_30_days: 'Letzte 30 Tage', current_semester: 'Dieses Semester', previous_semester: 'Letztes Semester'},
        en: {total: 'All time', today: 'Today', yesterday: 'Yesterday', last_7_days: 'Last 7 days',
             last_30_days: 'Last 30 days', current_semester: 'This semester', previous_semester: 'Last semester'}
    };
    function periodLabel(value) {
        var base = PERIOD_LABELS[language()][value] || value;
        if (value === 'current_semester') { return base + ' (' + semester.current().label + ')'; }
        if (value === 'previous_semester') { return base + ' (' + semester.previous().label + ')'; }
        return base;
    }
    // Dropdown-Wert -> Schluessel, unter dem die Engine die Daten ablegt.
    function periodKey(value) {
        if (value === 'current_semester') { return semester.current().key; }
        if (value === 'previous_semester') { return semester.previous().key; }
        return value;
    }

    var ACCENT = '#a63391', TITLE = '#7b256a', MUTED = '#607088';
    var ICON_CALENDAR = '<svg viewBox="0 0 448 512" style="height:13px;fill:currentColor;flex-shrink:0;"><path d="M152 24c0-13.3-10.7-24-24-24s-24 10.7-24 24l0 40L64 64C28.7 64 0 92.7 0 128l0 16 0 48L0 448c0 35.3 28.7 64 64 64l320 0c35.3 0 64-28.7 64-64l0-256 0-48 0-16c0-35.3-28.7-64-64-64l-40 0 0-40c0-13.3-10.7-24-24-24s-24 10.7-24 24l0 40L152 64l0-40zM48 192l352 0 0 256c0 8.8-7.2 16-16 16L64 464c-8.8 0-16-7.2-16-16l0-256z"/></svg>';
    var ICON_DOWN = '<svg viewBox="0 0 320 512" style="height:13px;fill:currentColor;flex-shrink:0;"><path d="M182.6 470.6c-12.5 12.5-32.8 12.5-45.3 0l-128-128c-9.2-9.2-11.9-22.9-6.9-34.9s16.6-19.8 29.6-19.8l256 0c12.9 0 24.6 7.8 29.6 19.8s2.2 25.7-6.9 34.9l-128 128z"/></svg>';
    var POLARIS_ICON = '<svg viewBox="0 0 24 24" style="height:18px;width:18px;flex-shrink:0;" fill="' + TITLE + '"><path d="M24,12 C24,8.7946875 22.7517656,5.78123438 20.4852656,3.51473437 C18.2188125,1.24823438 15.2053125,0 12,0 C10.0126875,0 8.09934375,0.48028125 6.39182812,1.3850625 C4.07559375,0.463453125 2.29195312,0.48553125 1.309875,1.4675625 C0.309984375,2.4675 0.293296875,4.25339062 1.26060938,6.63304687 C0.436171875,8.27873437 0,10.1058281 0,12 C0,15.2053125 1.24823438,18.2187656 3.51473437,20.4852656 C5.78123438,22.7517656 8.7946875,24 12,24 C13.952625,24 15.8337656,23.5359375 17.5185,22.6614375 C18.6303281,23.1003281 19.6189688,23.3214844 20.453625,23.3214375 C21.3447656,23.3213906 22.0611562,23.0701875 22.5656719,22.5656719 C23.5490156,21.5823281 23.5810781,19.8385781 22.6619063,17.5176094 C23.536125,15.8331094 24,13.9522969 24,12 Z M2.06414063,2.221875 C2.6165625,1.66945312 3.74578125,1.63785938 5.21639062,2.09840625 C4.61329687,2.51339062 4.0434375,2.98598437 3.5146875,3.51473437 C2.92434375,4.10507812 2.40379688,4.74646875 1.955625,5.42840625 C1.47407813,3.9256875 1.50628125,2.7796875 2.06414063,2.221875 Z M21.8114062,21.8114063 C21.2656406,22.3573125 20.1565781,22.3948125 18.7114219,21.9512344 C19.3412813,21.5245312 19.9354219,21.0351094 20.4852656,20.4853125 C21.0357188,19.9348594 21.5255156,19.3401094 21.9525,18.7094531 C22.3994062,20.1606094 22.3562344,21.266625 21.8114062,21.8114063 Z M17.4480469,21.4766719 C17.2831406,21.4044375 17.1156563,21.3278906 16.9452656,21.2458125 C14.4141094,20.0263594 11.5519687,17.8865625 8.88604688,15.2205938 C7.57814063,13.9126875 6.36942188,12.5233125 5.34182813,11.150625 L7.29510938,11.6539219 C7.5804375,11.7275156 7.87115625,11.5557188 7.94465625,11.2705781 C8.01815625,10.9853438 7.8465,10.6945313 7.5613125,10.6210313 L4.19578125,9.75384375 C4.03860938,9.71334375 3.87140625,9.74671875 3.74175,9.84435938 C3.61204688,9.94204688 3.53395313,10.0935469 3.52959375,10.255875 L3.43551563,13.7300625 C3.42759375,14.0245313 3.65976563,14.2696406 3.95423438,14.2776562 C3.95915625,14.2777969 3.96403125,14.2778906 3.96890625,14.2778906 C4.25676563,14.2778906 4.49395313,14.0484844 4.50178125,13.7590313 L4.55278125,11.8756875 C5.59682812,13.2610313 6.816,14.659125 8.13192187,15.9750469 C10.7926875,18.6358125 13.6568438,20.7948281 16.2288281,22.0823438 C14.9272969,22.6301719 13.4984531,22.9334531 12.0000469,22.9334531 C5.9713125,22.9334531 1.0666875,18.0286875 1.0666875,12 C1.0666875,7.989 3.23817188,4.47623438 6.46682813,2.57371875 C6.61903125,2.6409375 6.7734375,2.71190625 6.93028125,2.78746875 C9.46139062,4.00692188 12.3235781,6.14671875 14.9894062,8.81264063 C16.2973594,10.1205469 17.5060781,11.5099688 18.5336719,12.8826094 L16.5803906,12.3793125 C16.2950156,12.3057188 16.0042969,12.4774688 15.9308437,12.7626563 C15.8573437,13.0478906 16.029,13.3387031 16.3141875,13.4122031 L19.6797187,14.2794375 C19.7235937,14.2907344 19.7683125,14.2963125 19.8127969,14.2963125 C19.9274062,14.2963125 20.0403281,14.259375 20.1337969,14.188875 C20.2634531,14.0911875 20.3415937,13.9396875 20.3459531,13.7773594 L20.4399844,10.303125 C20.4479531,10.0086563 20.2157344,9.7635 19.9212656,9.75553125 C19.9162969,9.75539063 19.9114687,9.75529688 19.9065937,9.75529688 C19.6187344,9.75529688 19.3815469,9.98470313 19.3737187,10.2741563 L19.3227187,12.1575 C18.2786719,10.7721563 17.0595937,9.37410937 15.7435781,8.05814063 C13.0903125,5.404875 10.2348281,3.25073437 7.66842187,1.96190625 C8.99751562,1.38651563 10.4619844,1.0666875 12,1.0666875 C18.0286406,1.0666875 22.9333125,5.9713125 22.9333125,12 C22.9333125,16.0462969 20.7238594,19.5861563 17.4480469,21.4766719 Z"/></svg>';

    // Weitere Titel-Icons (Attribut icon="question"), Standard ist das POLARIS-Icon.
    var ICONS = {
        question: '<svg viewBox="0 0 24 24" style="height:18px;width:18px;flex-shrink:0;" fill="none"><circle cx="12" cy="12" r="9" stroke="' + TITLE
            + '" stroke-width="1.8"/><path d="M9 10a3 3 0 1 1 4 2.83V14" stroke="' + TITLE + '" stroke-width="1.8" stroke-linecap="round"/>'
            + '<circle cx="12" cy="17" r="1" fill="' + TITLE + '"/></svg>'
    };

    /**
     * Baut eine Zeitraum-Auswahl. values = ['total', 'last_30_days', 'current_semester', ...].
     * onChange(value) wird bei Auswahl aufgerufen.
     */
    function createPeriodDropdown(values, initial, onChange) {
        var current = initial || values[0];
        var root = document.createElement('div');
        root.style.cssText = 'position:relative;display:inline-block;padding-left:5px;';
        var btn = document.createElement('button');
        btn.type = 'button';
        var list = document.createElement('div');
        list.style.cssText = 'display:none;position:absolute;top:calc(100% + 4px);right:0;background:#fff;'
            + 'border:1px solid #ccc;border-radius:4px;box-shadow:0 4px 6px rgba(0,0,0,0.1);z-index:10;';

        function paint() {
            var isDefault = current === values[0];
            var color = isDefault ? MUTED : ACCENT;
            btn.style.cssText = 'color:' + color + ';background:#fff;padding:0.35rem 0.65rem;font-size:0.8rem;'
                + 'border:1px solid ' + (list.style.display === 'block' || !isDefault ? ACCENT : '#aebbd1') + ';'
                + 'cursor:pointer;border-radius:4px;display:flex;align-items:center;gap:0.4rem;min-width:100px;'
                + 'justify-content:right;font-weight:' + (isDefault ? '500' : '700') + ';white-space:nowrap;';
            btn.innerHTML = ICON_CALENDAR + '<span>' + periodLabel(current) + '</span>' + ICON_DOWN;
            [].forEach.call(list.children, function(item) {
                var selected = item.dataset.value === current;
                item.style.color = selected ? ACCENT : '#17253d';
                item.style.fontWeight = selected ? '600' : 'normal';
            });
        }
        values.forEach(function(v) {
            var item = document.createElement('div');
            item.dataset.value = v;
            item.textContent = periodLabel(v);
            item.style.cssText = 'padding:0.5rem 1rem;cursor:pointer;font-size:0.9rem;white-space:nowrap;';
            item.addEventListener('click', function() {
                current = v;
                list.style.display = 'none';
                paint();
                onChange(v);
            });
            list.appendChild(item);
        });
        btn.addEventListener('click', function(evt) {
            evt.stopPropagation();
            list.style.display = list.style.display === 'block' ? 'none' : 'block';
            paint();
        });
        document.addEventListener('click', function(evt) {
            if (!root.contains(evt.target) && list.style.display === 'block') { list.style.display = 'none'; paint(); }
        });
        root.appendChild(btn);
        root.appendChild(list);
        paint();
        return root;
    }

    function formatLastUpdated(iso) {
        if (!iso) { return ''; }
        var isoUtc = /[Zz]|[+-]\d{2}:?\d{2}$/.test(iso) ? iso : iso + 'Z';
        var diffMin = Math.floor((Date.now() - new Date(isoUtc).getTime()) / 60000);
        var de = language() === 'de';
        if (diffMin < 60) { return (de ? 'zuletzt aktualisiert: vor ' + diffMin + ' Min.' : 'updated ' + diffMin + ' min ago'); }
        var h = Math.floor(diffMin / 60);
        if (h < 24) { return (de ? 'zuletzt aktualisiert: vor ' + h + ' Std.' : 'updated ' + h + ' h ago'); }
        var d = Math.floor(h / 24);
        return (de ? 'zuletzt aktualisiert: vor ' + d + ' Tag(en)' : 'updated ' + d + ' day(s) ago');
    }

    // Info-Icon: nutzt die RWTH-Modal-Komponente, sobald sie registriert ist (sie
    // kommt aus einem deferred Skript und ist beim ersten Rendern oft noch nicht
    // da). Gibt es sie im einbindenden System gar nicht, erscheint nach kurzer
    // Wartezeit ein einfaches (i) mit dem Text als Tooltip.
    var INFO_TAG = 'learning-analytics-info-modal-wrapper-icon-component';
    function createInfoIcon(modalTitle, html) {
        var holder = document.createElement('span');
        holder.style.cssText = 'display:inline-flex;align-items:center;';
        var added = false;
        function addModal() {
            if (added) { return; }
            added = true;
            var info = document.createElement(INFO_TAG);
            info.setAttribute('style', '--polaris-color:' + TITLE + ';--polaris-color-texts:' + TITLE + ';');
            info.setAttribute('modalTitle', modalTitle);
            info.innerHTML = html;
            holder.appendChild(info);
        }
        if (window.customElements.get(INFO_TAG)) { addModal(); return holder; }
        window.customElements.whenDefined(INFO_TAG).then(addModal);
        setTimeout(function() {
            if (added) { return; }
            added = true;
            var tmp = document.createElement('div');
            tmp.innerHTML = html;
            var fallback = document.createElement('span');
            fallback.textContent = 'ⓘ';
            fallback.title = tmp.textContent.trim();
            fallback.style.cssText = 'cursor:help;font-size:0.9rem;color:' + TITLE + ';';
            holder.appendChild(fallback);
        }, 3000);
        return holder;
    }

    // ---- Gemeinsame Helfer fuer Kacheln ------------------------------------
    var ENGINE_PERIODS = ['total', 'today', 'yesterday', 'last_7_days', 'last_30_days', 'current_semester', 'previous_semester'];
    function formatNumber(n, digits) {
        var v = (Math.round(n * Math.pow(10, digits || 0)) / Math.pow(10, digits || 0)).toString();
        return language() === 'de' ? v.replace('.', ',') : v;
    }
    /** Balkenliste: entries = [{label, count}], absteigend sortiert; opts = {labelWidth, totalLabel}. */
    function barList(entries, opts) {
        opts = opts || {};
        var lw = opts.labelWidth || 64;
        entries = entries.slice().sort(function(a, b) { return b.count - a.count; });
        var max = entries[0].count;
        var total = entries.reduce(function(sum, e) { return sum + e.count; }, 0);
        var rows = entries.map(function(e) {
            var pct = Math.max(4, (e.count / max) * 100);
            return '<div style="display:flex;align-items:center;gap:8px;">'
                + '<div style="width:' + lw + 'px;color:#666;">' + esc(e.label) + '</div>'
                + '<div style="flex:1;background:#eee;border-radius:3px;height:14px;overflow:hidden;">'
                + '<div style="width:' + pct + '%;height:100%;background:' + ACCENT + ';"></div></div>'
                + '<div style="width:32px;text-align:right;color:#666;">' + e.count + '</div></div>';
        });
        rows.push('<div style="display:flex;align-items:center;gap:8px;margin-top:2px;padding-top:6px;border-top:1px solid #eee;font-weight:600;">'
            + '<div style="width:' + lw + 'px;color:#444;">' + esc(opts.totalLabel || t('core', 'total')) + '</div><div style="flex:1;"></div>'
            + '<div style="width:32px;text-align:right;color:#444;">' + total + '</div></div>');
        return '<div style="display:flex;flex-direction:column;gap:6px;font-size:0.8rem;">' + rows.join('') + '</div>';
    }

    /**
     * Basisklasse: Kachel-Rahmen (Titel, Info, Badge, Zeitraum-Auswahl, Fehlerzustand).
     * Unterklassen setzen `static get tileConfig()` und implementieren renderBody(results, period, bodyEl).
     *
     * tileConfig = {
     *   scope:   'cohort-trend',                // Schluessel fuer registerStrings
     *   engine:  'moodle_demo_cohort_trend',    // Engine-Name im Ergebnis
     *   periods: ['total', 'last_30_days', ...] // leer = keine Zeitraum-Auswahl
     * }
     * Attribute am Element: title, badge (Text), data-basis (Datengrundlage); je mit
     * Sprachvariante (title-en, badge-en, data-basis-en).
     * Kind-Elemente mit Attribut data-info (optional ="de"/"en"): HTML fuer das Info-Modal.
     */
    class PolarisTile extends HTMLElement {
        connectedCallback() {
            // Steht das Skript vor dem Markup, laeuft connectedCallback schon beim
            // oeffnenden Tag - die Kind-Elemente (z.B. data-info) sind dann noch
            // nicht geparst. Deshalb bis DOMContentLoaded warten.
            if (document.readyState === 'loading') {
                document.addEventListener('DOMContentLoaded', this._start.bind(this), {once: true});
            } else {
                this._start();
            }
            this._startTimer();
        }

        disconnectedCallback() {
            if (this._timer) { clearInterval(this._timer); this._timer = null; }
            if (typeof this.onDisconnect === 'function') { this.onDisconnect(); }
        }

        // Auto-Aktualisierung (tileConfig.refreshMs), z.B. bei der Live-Demo.
        _startTimer() {
            var ms = this.constructor.tileConfig.refreshMs;
            if (!ms || this._timer || !this._started) { return; }
            this._timer = setInterval(function() {
                fetchResults({fresh: true}).then(function(results) {
                    this._results = results;
                    this._render();
                }.bind(this)).catch(function(e) { window.console.error('POLARIS-Kachel Aktualisierung fehlgeschlagen', e); });
            }.bind(this), ms);
        }

        _start() {
            if (this._started) { return; }
            this._started = true;
            var cfg = this.constructor.tileConfig;
            this._cfg = cfg;
            this._infoHtml = this._pickInfo();
            // Kind-Elemente (z.B. Antwortmoeglichkeiten der Umfrage) sichern, bevor der Rahmen gebaut wird.
            this._origChildren = [].slice.call(this.children).map(function(c) { return c.cloneNode(true); });
            this.textContent = '';
            this._period = (cfg.periods && cfg.periods[0]) || null;
            this._buildFrame();
            this._startTimer();
            // Kacheln ohne Engine (engine: null) sprechen nur mit Funktionen des einbindenden Systems
            // (Host-Schnittstelle, siehe README) - kein Abruf von Engine-Ergebnissen.
            if (!cfg.engine) {
                whenHostReady().then(function(h) {
                    this._host = h;
                    this._bodyEl.textContent = '';
                    this.renderBody(null, this._period, this._bodyEl, null);
                }.bind(this)).catch(function(e) { window.console.error('POLARIS-Kachel ' + cfg.scope + ' fehlgeschlagen', e); });
                return;
            }
            fetchResults().then(function(results) {
                this._results = results;
                this._render();
            }.bind(this)).catch(function(e) {
                this._showMessage(t('core', 'loadError') + ' (' + e.message + ')');
                window.console.error('POLARIS-Kachel ' + cfg.scope + ' fehlgeschlagen', e);
            }.bind(this));
        }

        // Info-Texte: <div data-info="de">…</div> und <div data-info="en">…</div>;
        // ein <div data-info> ohne Sprache gilt fuer alle. Genommen wird die
        // aktuelle Sprache, sonst Deutsch, sonst der erste.
        _pickInfo() {
            var all = [].slice.call(this.querySelectorAll('[data-info]'));
            if (!all.length) { return ''; }
            var lang = language();
            var pick = all.filter(function(e) { return e.getAttribute('data-info') === lang; })[0]
                || all.filter(function(e) { return !e.getAttribute('data-info'); })[0]
                || all.filter(function(e) { return e.getAttribute('data-info') === 'de'; })[0]
                || all[0];
            return pick.innerHTML;
        }

        /**
         * Speichert das Diagramm als PNG - MIT Kopfbereich (Titel, Badge, Datengrundlage,
         * gewaehlter Zeitraum, Legende) und Fusszeile. opts = {legend, rangeText, filename}.
         */
        exportImage(chartSvgEl, opts) {
            if (!chartSvgEl) { return; }
            opts = opts || {};
            var infoLine = [this._badgeText, this._basisText ? t('core', 'basis') + ' ' + this._basisText : '']
                .filter(Boolean).join(' · ');
            var periodLine = t('core', 'period') + ': ' + periodLabel(this._period)
                + (opts.rangeText ? ' · ' + opts.rangeText : '');
            var now = new Date();
            var stamp = ('0' + now.getDate()).slice(-2) + '.' + ('0' + (now.getMonth() + 1)).slice(-2) + '.' + now.getFullYear();
            var composed = composeExportSvg(chartSvgEl, {
                title: this._titleText,
                lines: [infoLine, periodLine].filter(Boolean),
                legend: opts.legend,
                footer: 'POLARIS · ' + t('core', 'createdAt') + ' ' + stamp
            });
            downloadSvgAsPng(composed.svg, composed.width, composed.height,
                (opts.filename || 'polaris') + '_' + periodKey(this._period) + '.png');
        }

        // Attribut je Sprache: `title` (Standard) und `title-en` fuer Englisch.
        _attr(name) {
            var lang = language();
            return (lang !== 'de' && this.getAttribute(name + '-' + lang)) || this.getAttribute(name);
        }

        _buildFrame() {
            this.style.cssText += ';padding:16px 20px;border:1px solid #ddd;border-radius:8px;box-sizing:border-box;font-family:sans-serif;';
            var head = document.createElement('div');
            head.style.cssText = 'display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;';
            var title = document.createElement('div');
            title.style.cssText = 'font-size:1rem;color:' + TITLE + ';display:flex;align-items:center;gap:6px;';
            title.innerHTML = ICONS[this.getAttribute('icon')] || POLARIS_ICON;
            this._titleText = this._attr('title') || '';
            title.appendChild(document.createTextNode(this._titleText));
            this.removeAttribute('title');
            if (this._infoHtml) { title.appendChild(createInfoIcon(this._titleText, this._infoHtml)); }
            head.appendChild(title);
            var controls = document.createElement('div');
            controls.style.cssText = 'display:flex;align-items:center;gap:4px;';
            // Download-Icon (nur sichtbar, wenn die Kachel ein Diagramm zum Export anbietet).
            this._exportBtn = document.createElement('button');
            this._exportBtn.type = 'button';
            this._exportBtn.title = t('core', 'exportTip');
            this._exportBtn.setAttribute('aria-label', t('core', 'exportTip'));
            this._exportBtn.style.cssText = 'display:none;align-items:center;background:#fff;color:' + MUTED
                + ';border:1px solid #aebbd1;border-radius:4px;padding:0.35rem 0.5rem;cursor:pointer;';
            this._exportBtn.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" '
                + 'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 21h16"/></svg>';
            this._exportBtn.addEventListener('mouseenter', function() { this._exportBtn.style.color = ACCENT; this._exportBtn.style.borderColor = ACCENT; }.bind(this));
            this._exportBtn.addEventListener('mouseleave', function() { this._exportBtn.style.color = MUTED; this._exportBtn.style.borderColor = '#aebbd1'; }.bind(this));
            this._exportBtn.addEventListener('click', function() {
                if (this._exportOpts) { this.exportImage(this._exportOpts.svg, this._exportOpts); }
            }.bind(this));
            controls.appendChild(this._exportBtn);
            if (this._cfg.periods && this._cfg.periods.length) {
                controls.appendChild(createPeriodDropdown(this._cfg.periods, this._period, function(v) {
                    this._period = v;
                    this._render();
                }.bind(this)));
            }
            head.appendChild(controls);
            this.appendChild(head);

            var badgeText = this._attr('badge');
            var basis = this._attr('data-basis');
            this._badgeText = badgeText || '';
            this._basisText = basis || '';
            if (badgeText || basis) {
                var badges = document.createElement('div');
                this._badgesEl = badges;
                badges.style.cssText = 'display:flex;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap;';
                if (badgeText) {
                    var release = this.getAttribute('badge-type') === 'release';
                    var bc = release ? {c: '#1a7f37', bg: '#e6f4ea'} : {c: '#e65d20', bg: '#fff2ec'};
                    badges.innerHTML = '<span style="font-size:0.55rem;font-weight:700;letter-spacing:0.02em;text-transform:uppercase;'
                        + 'color:' + bc.c + ';background:' + bc.bg + ';border:1px solid ' + bc.c + ';border-radius:3px;padding:1px 5px;white-space:nowrap;"></span>';
                    badges.firstChild.textContent = badgeText;
                }
                if (basis) {
                    var b = document.createElement('span');
                    b.style.cssText = 'font-size:0.75rem;color:#888;';
                    b.textContent = t('core', 'basis') + ' ';
                    var strong = document.createElement('span');
                    strong.style.cssText = 'color:' + MUTED + ';font-weight:600;';
                    strong.textContent = basis;
                    b.appendChild(strong);
                    badges.appendChild(b);
                }
                this.appendChild(badges);
            }
            this._bodyEl = document.createElement('div');
            this._bodyEl.textContent = t('core', 'loading');
            this.appendChild(this._bodyEl);
            if (this._cfg.showUpdated) {
                this._updatedEl = document.createElement('div');
                this._updatedEl.style.cssText = 'font-size:0.7rem;color:#999;margin-top:8px;';
                this.appendChild(this._updatedEl);
            }
        }

        /** Diagramm-Export anbieten (Icon oben rechts). opts = {svg, legend, rangeText, filename}; null = ausblenden. */
        setExport(opts) {
            this._exportOpts = opts;
            this._exportBtn.style.display = opts ? 'flex' : 'none';
        }

        _showMessage(text) {
            this._bodyEl.style.cssText = 'font-size:0.85rem;color:#666;';
            this._bodyEl.textContent = text;
        }

        _render() {
            if (!this._results) { return; }
            var engineResult = this._results[this.getAttribute('engine') || this._cfg.engine];
            var latest = engineResult && engineResult.latest_result;
            if (!latest) { this._bodyBuilt = false; this._showMessage(t('core', 'noData')); return; }
            if (this._updatedEl) { this._updatedEl.textContent = formatLastUpdated(engineResult.created_at); }
            // Kacheln mit updateBody() (Auto-Aktualisierung) bauen ihren Inhalt einmal
            // und aktualisieren ihn danach nur noch, statt alles neu aufzubauen.
            if (this._bodyBuilt && typeof this.updateBody === 'function') {
                this.updateBody(latest, this._period, this._bodyEl, engineResult);
                return;
            }
            this._bodyEl.style.cssText = '';
            this._bodyEl.textContent = '';
            this.setExport(null);
            this.renderBody(latest, this._period, this._bodyEl, engineResult);
            this._bodyBuilt = typeof this.updateBody === 'function';
        }

        renderBody(latest, period, body, engineResult) { throw new Error('renderBody() muss von der Kachel implementiert werden.'); }
    }

    // ---- Bild-Export -------------------------------------------------------
    // Ein Diagramm-SVG allein sagt nichts ueber Titel, Zeitraum und Datengrundlage.
    // composeExportSvg baut deshalb ein Gesamtbild: Kopfbereich (Titel, Badge/
    // Datengrundlage, Zeitraum, Legende), darunter das Diagramm, unten Fusszeile.
    function esc(str) {
        return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }
    function svgText(x, y, size, fill, text, weight) {
        return '<text x="' + x + '" y="' + y + '" font-size="' + size + '" fill="' + fill
            + '" font-family="Helvetica, Arial, sans-serif"' + (weight ? ' font-weight="' + weight + '"' : '')
            + '>' + esc(text) + '</text>';
    }
    /** meta = {title, lines: [text], legend: [{color, label}], footer} -> {svg, width, height} */
    function composeExportSvg(chartSvg, meta) {
        var vb = (chartSvg.getAttribute('viewBox') || '0 0 660 160').split(/[\s,]+/).map(Number);
        var W = vb[2], H = vb[3], pad = 16, y = 12, head = '';
        head += svgText(pad, y, 6, TITLE, meta.title, '600');
        (meta.lines || []).forEach(function(line) { y += 6.5; head += svgText(pad, y, 3.8, '#666', line); });
        if (meta.legend && meta.legend.length) {
            y += 8;
            var x = pad;
            meta.legend.forEach(function(item) {
                head += '<rect x="' + x + '" y="' + (y - 2) + '" width="9" height="1.4" fill="' + item.color + '"/>';
                head += svgText(x + 12, y, 3.8, '#666', item.label);
                x += 12 + item.label.length * 2.2 + 10;
            });
        }
        var chartTop = y - 6, total = chartTop + H + 12;
        var body = '<g font-family="Helvetica, Arial, sans-serif" transform="translate(0,' + chartTop + ')">' + chartSvg.innerHTML + '</g>';
        var foot = svgText(pad, total - 4, 3, '#999', meta.footer || '');
        var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + total + '" width="' + W + '" height="' + total + '">'
            + '<rect width="' + W + '" height="' + total + '" fill="#ffffff"/>' + head + body + foot + '</svg>';
        return {svg: svg, width: W, height: total};
    }
    function downloadSvgAsPng(svgString, width, height, filename) {
        var url = URL.createObjectURL(new Blob([svgString], {type: 'image/svg+xml;charset=utf-8'}));
        var img = new Image();
        img.onload = function() {
            var scale = 2.5;
            var canvas = document.createElement('canvas');
            canvas.width = width * scale;
            canvas.height = height * scale;
            var ctx = canvas.getContext('2d');
            ctx.fillStyle = '#ffffff';
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
            URL.revokeObjectURL(url);
            canvas.toBlob(function(blob) {
                var link = document.createElement('a');
                link.href = URL.createObjectURL(blob);
                link.download = filename;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                setTimeout(function() { URL.revokeObjectURL(link.href); }, 1000);
            });
        };
        img.src = url;
    }

    // Custom Elements sind standardmaessig inline; die Kachel braucht block - per
    // Stylesheet statt inline, damit ein Host display:''/'none' zum Ein-/Ausblenden
    // setzen kann, ohne die Kachel danach inline zu lassen.
    function define(name, cls) {
        var style = document.createElement('style');
        style.textContent = name + '{display:block;}';
        document.head.appendChild(style);
        window.customElements.define(name, cls);
    }

    registerStrings('core', {
        de: {loading: 'Lade Daten …', noData: 'Noch keine Daten für diesen Kurs.', loadError: 'Fehler beim Laden', basis: 'Datengrundlage:', period: 'Zeitraum', createdAt: 'Erstellt am', total: 'Gesamt', exportTip: 'Grafik als Bild herunterladen (PNG)', noPeriodData: 'Keine Daten für diesen Zeitraum.'},
        en: {loading: 'Loading data …', noData: 'No data for this course yet.', loadError: 'Failed to load', basis: 'Data basis:', period: 'Period', createdAt: 'Created on', total: 'Total', exportTip: 'Download chart as image (PNG)', noPeriodData: 'No data for this period.'}
    });

    // Beschriftungen, die mehrere Kacheln teilen (Aktivitaetstypen und Verben der xAPI-Daten).
    registerStrings('activity-types', {
        de: {book: 'Buch', quiz: 'Quiz', resource: 'Material', url: 'Link', page: 'Seite', folder: 'Ordner', assign: 'Abgabe',
             forum: 'Forum', lesson: 'Lektion', h5pactivity: 'H5P', scorm: 'SCORM', workshop: 'Workshop', glossary: 'Glossar', wiki: 'Wiki'},
        en: {book: 'Book', quiz: 'Quiz', resource: 'Resource', url: 'Link', page: 'Page', folder: 'Folder', assign: 'Assignment',
             forum: 'Forum', lesson: 'Lesson', h5pactivity: 'H5P', scorm: 'SCORM', workshop: 'Workshop', glossary: 'Glossary', wiki: 'Wiki'}
    });
    registerStrings('verbs', {
        de: {answered: 'Beantwortet', submitted: 'Abgegeben', completed: 'Abgeschlossen', started: 'Gestartet', resumed: 'Fortgesetzt',
             paused: 'Pausiert', updated: 'Aktualisiert', graded: 'Bewertet', created: 'Erstellt', searched: 'Gesucht',
             loggedIn: 'Angemeldet', loggedOut: 'Abgemeldet', hid: 'Inaktivität erkannt', leftUnanswered: 'Unbeantwortet verlassen'},
        en: {answered: 'Answered', submitted: 'Submitted', completed: 'Completed', started: 'Started', resumed: 'Resumed',
             paused: 'Paused', updated: 'Updated', graded: 'Graded', created: 'Created', searched: 'Searched',
             loggedIn: 'Logged in', loggedOut: 'Logged out', hid: 'Inactivity detected', leftUnanswered: 'Left unanswered'}
    });

    window.PolarisTiles = {
        configureHost: configureHost, whenHostReady: whenHostReady, fetchResults: fetchResults, getEnrolledCount: getEnrolledCount, registerStrings: registerStrings, t: t,
        semester: semester, periodKey: periodKey, periodLabel: periodLabel,
        language: language, ENGINE_PERIODS: ENGINE_PERIODS, formatNumber: formatNumber, barList: barList,
        createInfoIcon: createInfoIcon, esc: esc, createPeriodDropdown: createPeriodDropdown, formatLastUpdated: formatLastUpdated,
        Tile: PolarisTile, define: define
    };
})();
