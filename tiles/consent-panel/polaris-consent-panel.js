/**
 * <polaris-consent-panel>: Rahmen um die Einwilligungs-Komponente <polaris-consent-dialog> der rights-engine
 * (Angular-Element, Shadow DOM). Ablauf zweistufig, weil der Provider-Token serverseitig bleiben muss:
 *   1. das einbindende System tauscht ihn gegen eine kurzlebige, nutzergebundene Session (host.consent.getSession),
 *   2. die Komponente holt ihren Inhalt danach selbst bei der rights-engine (base-url + session).
 * Die Entscheidung (Zustimmen/Ablehnen) meldet die Komponente per Event zurueck; das Speichern macht das
 * einbindende System serverseitig (host.consent.saveDecision).
 *
 * Host-Funktionen (Objekt host.consent):
 *   getSession():          Promise<{token, expires}|null>   (null = nichts anzuzeigen)
 *   saveDecision({action, groups}): Promise                  (reject bei Fehler)
 *   reset():               Promise   (optional - zeigt den "Zustimmung zuruecksetzen"-Knopf, nur fuer Demos)
 * Faehrt getSession mit einem Fehler, der "Polaris-Nutzer" enthaelt (Konto ohne Polaris-Nutzer, z.B. Admin),
 * zeigt die Kachel statt der Fehlermeldung einen erklaerenden Hinweis.
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-consent-panel')) { return; }

    T.registerStrings('consent-panel', {
        de: {noUser: 'Für dieses Konto gibt es keinen Polaris-Nutzer (vermutlich als Administrator angemeldet). Der Einwilligungsdialog und das Zurücksetzen funktionieren nur mit einem Demo-Nutzer - bitte als Demo-Nutzer anmelden.',
             loadError: 'Einwilligungs-Dialog: Fehler beim Laden ({msg})', closed: 'Einwilligungs-Dialog geschlossen.',
             reset: 'Zustimmung zurücksetzen (Demo)', resetting: 'Setze zurück...', resetFailed: 'Zurücksetzen fehlgeschlagen: {msg}',
             unavailable: 'Der Einwilligungsdialog ist in diesem System nicht eingerichtet.'},
        en: {noUser: 'This account has no Polaris user (probably signed in as administrator). The consent dialog and the reset only work with a demo user – please sign in as a demo user.',
             loadError: 'Consent dialog: failed to load ({msg})', closed: 'Consent dialog closed.',
             reset: 'Reset consent (demo)', resetting: 'Resetting...', resetFailed: 'Reset failed: {msg}',
             unavailable: 'The consent dialog is not set up in this system.'}
    });

    function friendly(message) {
        return /Polaris-Nutzer/i.test(message || '') ? T.t('consent-panel', 'noUser') : null;
    }

    // Die Webkomponente der rights-engine einmalig als Modul-Skript laden.
    function loadEmbedScript(apiUrl) {
        var src = apiUrl.replace(/\/$/, '') + '/assets/scripts/informed-consent-dialog/polaris-consent-dialog.js';
        if (document.querySelector('script[data-polaris-consent-embed]')) { return; }
        var script = document.createElement('script');
        script.type = 'module';
        script.src = src;
        script.setAttribute('data-polaris-consent-embed', '');
        document.head.appendChild(script);
    }

    class PolarisConsentPanel extends T.Tile {
        static get tileConfig() { return {scope: 'consent-panel', engine: null, periods: null}; }

        renderBody(latest, period, body) {
            var S = function(k, p) { return T.t('consent-panel', k, p); };
            var host = this._host, api = host && host.consent;
            var status = document.createElement('div');
            status.style.cssText = 'font-size:0.75rem;color:#666;margin-bottom:6px;';
            var scroll = document.createElement('div');
            scroll.style.cssText = 'max-height:420px;overflow-y:auto;overflow-x:hidden;';
            body.appendChild(status);
            body.appendChild(scroll);
            if (!api || typeof api.getSession !== 'function') { status.textContent = S('unavailable'); return; }

            // "Zustimmung zuruecksetzen": nur wenn der Host es anbietet (Vorfuehrungen ohne Konsolenzugriff).
            if (typeof api.reset === 'function' && this._badgesEl) {
                var resetBtn = document.createElement('button');
                resetBtn.type = 'button';
                resetBtn.textContent = S('reset');
                resetBtn.style.cssText = 'margin-left:auto;font-size:0.7rem;color:#7b256a;background:#fff;border:1px solid #7b256a;border-radius:4px;padding:2px 8px;cursor:pointer;';
                resetBtn.addEventListener('click', function() {
                    resetBtn.disabled = true;
                    resetBtn.textContent = S('resetting');
                    Promise.resolve(api.reset()).then(function() { window.location.reload(); }).catch(function(e) {
                        resetBtn.disabled = false;
                        resetBtn.textContent = S('reset');
                        window.alert(friendly(e.message) || S('resetFailed', {msg: e.message}));
                    });
                });
                this._badgesEl.appendChild(resetBtn);
            }

            loadEmbedScript(host.apiUrl);
            Promise.resolve(api.getSession()).then(function(session) {
                if (!session) { return; }
                var el = document.createElement('polaris-consent-dialog');
                // Nur Attribute, keine Property-Zuweisung: das Modul-Skript laedt deferred und definiert das Element erst
                // spaeter; eine Property-Zuweisung VOR der Definition schattet den Setter der Komponente dauerhaft ab
                // (sie bliebe bei "loading" haengen). Attribute spielt der Browser beim Upgrade sicher nach.
                el.setAttribute('base-url', host.apiUrl);
                el.setAttribute('session', session.token);
                el.setAttribute('language', T.language());
                // Die Komponente ruft Polaris nie selbst auf (der Provider-Token darf nicht in den Browser) und wartet
                // nach Zustimmen/Ablehnen auf resolve()/reject() vom Host.
                el.addEventListener('polaris-consent-decision', function(ev) {
                    var detail = ev.detail;
                    Promise.resolve(api.saveDecision({action: detail.action, groups: detail.groups}))
                        .then(function() { detail.resolve(); })
                        .catch(function(e) { detail.reject(e.message); });
                });
                // Nur den Dialog-Inhalt leeren, nicht die ganze Kachel (der Reset-Knopf muss erreichbar bleiben).
                el.addEventListener('polaris-consent-close', function() {
                    scroll.innerHTML = '';
                    status.textContent = S('closed');
                });
                // Schriftgroesse laesst sich nicht per CSS in den Shadow DOM geben; einziger Hebel von aussen ist
                // transform:scale() auf die Box (width:125% gleicht die optisch verkleinerte Breite aus).
                var scaler = document.createElement('div');
                scaler.style.cssText = 'transform:scale(0.8);transform-origin:top left;width:125%;';
                scaler.appendChild(el);
                scroll.appendChild(scaler);
            }).catch(function(e) {
                var hint = friendly(e.message);
                status.style.color = hint ? '#607088' : '#666';
                status.textContent = hint || S('loadError', {msg: e.message});
                window.console.error('Consent-Dialog-Session fehlgeschlagen', e);
            });
        }
    }
    T.define('polaris-consent-panel', PolarisConsentPanel);
})();
