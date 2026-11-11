/**
 * <polaris-survey question="...">: kurze Ein-Frage-Umfrage mit Radio-Buttons; eine Stimme pro Nutzer,
 * erneutes Abstimmen ueberschreibt. Antworten als Kind-Elemente: <div data-answer="1">Text</div>.
 *
 * Keine Engine - das Speichern uebernimmt das einbindende System ueber die Host-Funktionen
 *   host.survey = { get(): Promise<Zahl>  (0 = noch keine Antwort),  save(antwort: Zahl): Promise }
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-survey')) { return; }

    T.registerStrings('survey', {
        de: {submit: 'Abstimmen', already: 'Du hast bereits abgestimmt - du kannst deine Antwort jederzeit ändern.',
             pick: 'Bitte eine Antwort auswählen.', thanks: 'Danke für deine Antwort!', saveError: 'Fehler beim Speichern.',
             unavailable: 'Die Umfrage ist in diesem System nicht eingerichtet.'},
        en: {submit: 'Vote', already: 'You have already voted – you can change your answer at any time.',
             pick: 'Please select an answer.', thanks: 'Thank you for your answer!', saveError: 'Failed to save.',
             unavailable: 'The survey is not set up in this system.'}
    });

    class PolarisSurvey extends T.Tile {
        static get tileConfig() { return {scope: 'survey', engine: null, periods: null}; }

        renderBody(latest, period, body) {
            var S = function(k) { return T.t('survey', k); };
            var api = this._host && this._host.survey;
            if (!api) { body.textContent = S('unavailable'); return; }
            var question = this._attr('question') || '';
            var name = 'polaris-survey-' + Math.random().toString(36).slice(2);
            var answers = this._origChildren.filter(function(c) { return c.hasAttribute('data-answer'); });

            var q = document.createElement('div');
            q.style.cssText = 'font-size:0.9rem;color:#333;margin-bottom:10px;';
            q.textContent = question;
            var options = document.createElement('div');
            options.style.cssText = 'display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin-bottom:14px;';
            answers.forEach(function(a) {
                var label = document.createElement('label');
                label.style.cssText = 'display:flex;align-items:center;gap:6px;font-size:0.85rem;color:#333;cursor:pointer;';
                var input = document.createElement('input');
                input.type = 'radio';
                input.name = name;
                input.value = a.getAttribute('data-answer');
                label.appendChild(input);
                label.appendChild(document.createTextNode(a.textContent.trim()));
                options.appendChild(label);
            });
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.textContent = S('submit');
            btn.style.cssText = 'background:#a63391;color:#fff;border:none;border-radius:4px;padding:6px 16px;font-size:0.85rem;cursor:pointer;';
            var status = document.createElement('span');
            status.style.cssText = 'font-size:0.8rem;color:#666;margin-left:10px;';
            [q, options, btn, status].forEach(function(el) { body.appendChild(el); });

            Promise.resolve(api.get()).then(function(answer) {
                if (answer > 0) {
                    var radio = options.querySelector('input[value="' + answer + '"]');
                    if (radio) { radio.checked = true; }
                    status.textContent = S('already');
                }
            }).catch(function(e) { window.console.error('Umfrage-Antwort laden fehlgeschlagen', e); });

            btn.addEventListener('click', function() {
                var selected = options.querySelector('input:checked');
                if (!selected) { status.textContent = S('pick'); return; }
                btn.disabled = true;
                Promise.resolve(api.save(parseInt(selected.value, 10)))
                    .then(function() { status.textContent = S('thanks'); })
                    .catch(function(e) { status.textContent = S('saveError'); window.console.error('Umfrage-Antwort speichern fehlgeschlagen', e); })
                    .then(function() { btn.disabled = false; });
            });
        }
    }
    T.define('polaris-survey', PolarisSurvey);
})();
