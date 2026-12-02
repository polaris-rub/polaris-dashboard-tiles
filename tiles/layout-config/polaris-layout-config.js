/**
 * <polaris-layout-config containers='[...]'>: "Kacheln anpassen" - der Nutzer blendet Kacheln ein/aus und
 * sortiert sie per Pfeil-Knoepfen. Baut die Liste automatisch aus dem, was auf der Seite steht:
 *   - Sichtbarkeit pro Kachel:   alle Elemente mit data-widget-key (Label: data-widget-label)
 *   - Reihenfolge pro Gruppe:    die direkten .polaris-order-block-Kinder je Container (Label: data-order-label)
 * Neue Kacheln tauchen ohne weitere Pflege hier auf.
 *
 * Attribut containers = JSON-Liste, je Gruppe:
 *   {selector, prefKey, label, "label-en", defaultOrder}
 *   selector      CSS-Selektor des Containers, dessen .polaris-order-block-Kinder sortiert werden
 *   prefKey       Schluessel im gespeicherten Objekt ("order", "gridorder", ...)
 *   label         Zwischenueberschrift im Menue (optional, fuer Unter-Gruppen)
 *   defaultOrder  Standard-Reihenfolge (Liste von data-order-key), synchron beim ersten Rendern angewandt;
 *                 Bloecke, die in einer gespeicherten Reihenfolge fehlen (neue Kacheln), werden nach ihrer
 *                 Position in defaultOrder eingefuegt statt ans Ende gehaengt
 *   legacy        {prefKey, expand} - Umrechnung eines frueheren ZWEI-Ebenen-Formats: die alte Top-Reihenfolge
 *                 (prefKey) enthielt einen Sammelblock (expand), dessen Inhalt in dieser Gruppe lag. Beim Laden wird
 *                 der Sammelblock durch die gespeicherte Reihenfolge dieser Gruppe ersetzt (Seite sieht aus wie vorher).
 *
 * Speichern (optional): host.layoutPrefs = { load(): Promise<JSON-String|Objekt>, save(jsonString): Promise }
 * Ohne diese Funktion funktioniert das Menue, die Einstellung gilt dann nur bis zum Neuladen.
 * Gespeichertes Format: {visibility: {schluessel: bool}, order: [...], gridorder: [...]} (abwaertskompatibel).
 *
 * Wichtig (Erfahrung 05.09.2026): Sortieren heisst technisch appendChild ans Ende des EIGENEN Eltern-Containers.
 * Eine Kachel wird dadurch nie aus ihrer Gruppe gerissen. Die Kachel-Uebersicht ist ein CSS-Grid mit
 * Auto-Placement (nur grid-column:span N je Kachel, keine feste Startzeile) - die Position ergibt sich aus der
 * DOM-Reihenfolge. Das alte feste 12-Spalten-Raster liegt als Backup unter
 * obsidian/cmb-vault/demo_polaris/dashboard/backups/dashboards.mustache.vor-einzelsortierung-2026-09-05.bak.
 */
(function() {
    'use strict';
    var T = window.PolarisTiles;
    if (!T || window.customElements.get('polaris-layout-config')) { return; }

    T.registerStrings('layout-config', {
        de: {toggle: 'Kacheln anpassen', which: 'Welche Kacheln sollen angezeigt werden?', tiles: 'Kacheln', order: 'Reihenfolge',
             up: 'Nach oben', down: 'Nach unten', saveFailed: 'Kachel-Präferenz speichern fehlgeschlagen', loadFailed: 'Kachel-Präferenzen laden fehlgeschlagen'},
        en: {toggle: 'Customize tiles', which: 'Which tiles should be shown?', tiles: 'Tiles', order: 'Order',
             up: 'Move up', down: 'Move down', saveFailed: 'Saving tile preferences failed', loadFailed: 'Loading tile preferences failed'}
    });
    var S = function(k) { return T.t('layout-config', k); };

    // Hervorhebung der zuletzt verschobenen Zeile: sie springt nach jedem Klick an eine neue Stelle der Liste.
    var HIGHLIGHT = 'background:#e3edfb;box-shadow:inset 3px 0 0 #4a7fd6;';
    var ROW_BASE = 'display:flex;align-items:center;gap:8px;padding:4px 6px;font-size:0.9rem;border-radius:4px;';

    // Anzeigename: bei Englisch der title-en einer darin liegenden Kachel bzw. data-*-label-en, sonst das deutsche Label.
    function labelOf(el, attr, fallback) {
        if (T.language() === 'en') {
            var explicit = el.getAttribute('data-' + attr + '-label-en');
            if (explicit) { return explicit; }
            var tile = el.hasAttribute('title-en') ? el : el.querySelector('[title-en]');
            if (tile) { return tile.getAttribute('title-en'); }
        }
        return el.getAttribute('data-' + attr + '-label') || fallback;
    }

    function heading(text, margin) {
        var h = document.createElement('div');
        h.textContent = text;
        h.style.cssText = 'font-size:0.7rem;text-transform:uppercase;color:#666;margin:' + margin + ';';
        return h;
    }
    function arrowButton(symbol, title) {
        var b = document.createElement('button');
        b.type = 'button';
        b.textContent = symbol;
        b.title = title;
        b.style.cssText = 'width:24px;height:24px;line-height:1;border:1px solid #aebbd1;background:#fff;border-radius:4px;cursor:pointer;color:#607088;';
        return b;
    }

    class PolarisLayoutConfig extends HTMLElement {
        connectedCallback() {
            // Die Container stehen weiter unten auf der Seite - erst nach dem Parsen suchen.
            if (document.readyState === 'loading') {
                document.addEventListener('DOMContentLoaded', this._init.bind(this), {once: true});
            } else {
                this._init();
            }
        }

        _init() {
            if (this._inited) { return; }
            this._inited = true;
            var cfgs = [];
            try { cfgs = JSON.parse(this.getAttribute('containers') || '[]'); } catch (e) { window.console.error('layout-config: containers ungueltig', e); }
            this.style.cssText += ';margin-bottom:16px;font-family:sans-serif;';

            var bar = document.createElement('div');
            bar.style.cssText = 'display:flex;align-items:center;gap:16px;flex-wrap:wrap;';
            var toggle = document.createElement('button');
            toggle.type = 'button';
            toggle.textContent = S('toggle');
            toggle.style.cssText = 'color:#607088;background:#fff;padding:0.5rem 1rem;font-size:0.9rem;border:1px solid #aebbd1;cursor:pointer;border-radius:4px;';
            bar.appendChild(toggle);
            var panel = document.createElement('div');
            panel.style.cssText = 'display:none;margin-top:8px;padding:12px 16px;border:1px solid #ddd;border-radius:8px;max-width:420px;';
            var intro = document.createElement('div');
            intro.textContent = S('which');
            intro.style.cssText = 'font-size:0.75rem;color:#666;margin-bottom:8px;';
            panel.appendChild(intro);
            this.appendChild(bar);
            this.appendChild(panel);
            toggle.addEventListener('click', function() { panel.style.display = panel.style.display === 'block' ? 'none' : 'block'; });

            var slots = [].slice.call(document.querySelectorAll('[data-widget-key]'));
            var checkboxes = [];
            var highlighted = null;
            var prefs = {visibility: {}};
            var groups = [];

            // --- Sichtbarkeit ---
            panel.appendChild(heading(S('tiles'), '10px 0 4px'));
            slots.forEach(function(slot) {
                var key = slot.dataset.widgetKey;
                var label = document.createElement('label');
                label.style.cssText = 'display:flex;align-items:center;gap:8px;padding:4px 0;font-size:0.9rem;';
                var cb = document.createElement('input');
                cb.type = 'checkbox';
                cb.checked = true;
                cb.dataset.widgetKey = key;
                label.appendChild(cb);
                label.appendChild(document.createTextNode(labelOf(slot, 'widget', key)));
                panel.appendChild(label);
                checkboxes.push(cb);
            });

            // --- Reihenfolge ---
            panel.appendChild(heading(S('order'), '14px 0 4px'));
            var host = null;
            function persist() {
                groups.forEach(function(g) { prefs[g.prefKey] = currentOrder(g); });
                if (host && host.layoutPrefs) {
                    Promise.resolve(host.layoutPrefs.save(JSON.stringify(prefs)))
                        .catch(function(e) { window.console.error(S('saveFailed'), e); });
                }
            }
            function currentOrder(g) {
                return [].map.call(g.container.querySelectorAll(':scope > .polaris-order-block'), function(b) { return b.dataset.orderKey; });
            }
            // Bekannte Reihenfolge zuerst, unbekannte/neue Bloecke danach in ihrer urspruenglichen Reihenfolge.
            // Sortiert Dashboard-Bloecke UND Menue-Zeilen synchron.
            function applyOrder(g, order) {
                var byKey = {}, placed = {};
                g.blocks.forEach(function(b) { byKey[b.dataset.orderKey] = b; });
                function place(key) {
                    g.container.appendChild(byKey[key]);
                    if (g.rows[key]) { g.rowsContainer.appendChild(g.rows[key]); }
                    placed[key] = true;
                }
                (order || []).forEach(function(key) { if (byKey[key]) { place(key); } });
                g.blocks.forEach(function(b) { if (!placed[b.dataset.orderKey]) { place(b.dataset.orderKey); } });
            }
            function move(g, key, dir) {
                var order = currentOrder(g), i = order.indexOf(key), j = i + dir;
                if (i === -1 || j < 0 || j >= order.length) { return; }
                var t = order[i]; order[i] = order[j]; order[j] = t;
                applyOrder(g, order);
                if (highlighted && highlighted !== g.rows[key]) { highlighted.style.cssText = ROW_BASE; }
                g.rows[key].style.cssText = ROW_BASE + HIGHLIGHT;
                highlighted = g.rows[key];
                persist();
            }

            cfgs.forEach(function(cfg) {
                var container = document.querySelector(cfg.selector);
                if (!container) { return; }
                var g = {container: container, prefKey: cfg.prefKey || 'order', rows: {}, defaultOrder: cfg.defaultOrder || [], legacy: cfg.legacy || null};
                g.blocks = [].slice.call(container.querySelectorAll(':scope > .polaris-order-block'));
                var sub = (T.language() === 'en' && cfg['label-en']) || cfg.label;
                if (sub) {
                    var subEl = document.createElement('div');
                    subEl.textContent = sub;
                    subEl.style.cssText = 'font-size:0.75rem;color:#666;margin:10px 0 2px;';
                    panel.appendChild(subEl);
                }
                g.rowsContainer = document.createElement('div');
                panel.appendChild(g.rowsContainer);
                g.blocks.forEach(function(block) {
                    var key = block.dataset.orderKey;
                    var row = document.createElement('div');
                    row.style.cssText = ROW_BASE;
                    var text = document.createElement('span');
                    text.textContent = labelOf(block, 'order', key);
                    text.style.cssText = 'flex:1;';
                    var up = arrowButton('↑', S('up')), down = arrowButton('↓', S('down'));
                    row.appendChild(text); row.appendChild(up); row.appendChild(down);
                    g.rowsContainer.appendChild(row);
                    g.rows[key] = row;
                    up.addEventListener('click', function() { move(g, key, -1); });
                    down.addEventListener('click', function() { move(g, key, 1); });
                });
                groups.push(g);
                // Standard-Reihenfolge SOFORT und synchron anwenden, noch bevor gespeicherte Werte da sind:
                // die Quelltext-Reihenfolge ist historisch gewachsen und soll nicht kurz aufblitzen.
                if (g.defaultOrder.length) { applyOrder(g, g.defaultOrder); }
            });

            function applyVisibility() {
                slots.forEach(function(slot) {
                    var v = prefs.visibility, key = slot.dataset.widgetKey;
                    slot.style.display = (!(key in v) || v[key] !== false) ? '' : 'none';
                });
                checkboxes.forEach(function(cb) {
                    var v = prefs.visibility, key = cb.dataset.widgetKey;
                    cb.checked = !(key in v) || v[key] !== false;
                });
            }
            checkboxes.forEach(function(cb) {
                cb.addEventListener('change', function() {
                    prefs.visibility[cb.dataset.widgetKey] = cb.checked;
                    applyVisibility();
                    persist();
                });
            });

            // Fehlende Schluessel (neue Kacheln) nach ihrer Position in der Standard-Reihenfolge einfuegen.
            function mergeMissing(saved, def) {
                var result = saved.slice();
                def.forEach(function(key, i) {
                    if (result.indexOf(key) !== -1) { return; }
                    var at = 0;
                    for (var k = i - 1; k >= 0; k--) {
                        var pos = result.indexOf(def[k]);
                        if (pos !== -1) { at = pos + 1; break; }
                    }
                    result.splice(at, 0, key);
                });
                return result;
            }

            // Gespeicherte Einstellung laden (Host-Funktion, optional).
            T.whenHostReady().then(function(h) {
                host = h;
                if (!h.layoutPrefs) { return; }
                return Promise.resolve(h.layoutPrefs.load()).then(function(raw) {
                    var parsed = typeof raw === 'string' ? JSON.parse(raw || '{}') : (raw || {});
                    // Abwaertskompatibel mit dem alten flachen {schluessel: bool}-Format.
                    if (!('visibility' in parsed) && !('order' in parsed) && !('gridorder' in parsed)) {
                        parsed = {visibility: parsed};
                    }
                    // Array.isArray: alte, kaputt gespeicherte Werte (JSON "[]" statt "{}") abfangen, sonst gehen
                    // spaetere Sichtbarkeits-Aenderungen beim Speichern still verloren.
                    prefs = Object.assign({}, parsed, {visibility: (parsed.visibility && !Array.isArray(parsed.visibility)) ? parsed.visibility : {}});
                    applyVisibility();
                    groups.forEach(function(g) {
                        var saved = Array.isArray(parsed[g.prefKey]) ? parsed[g.prefKey] : [];
                        var legacy = g.legacy, old = legacy && parsed[legacy.prefKey];
                        if (legacy && Array.isArray(old) && old.length) {
                            // Frueheres Zwei-Ebenen-Format: Sammelblock durch dessen gespeicherte Reihenfolge ersetzen.
                            var flat = [];
                            old.forEach(function(key) { if (key === legacy.expand) { flat.push.apply(flat, saved); } else { flat.push(key); } });
                            if (old.indexOf(legacy.expand) === -1) { flat.push.apply(flat, saved); }
                            saved = flat;
                            delete prefs[legacy.prefKey];
                        }
                        applyOrder(g, g.defaultOrder.length ? mergeMissing(saved, g.defaultOrder) : saved);
                    });
                });
            }).catch(function(e) { window.console.error(S('loadFailed'), e); });
        }
    }
    T.define('polaris-layout-config', PolarisLayoutConfig);
})();
