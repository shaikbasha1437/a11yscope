/* a11yscope browser engine: JavaScript port of the Python checker (checker.py, api.py, suppress.py, report.py). */
(function (root) {
  'use strict';
  var isNode = (typeof module !== 'undefined' && module.exports);
  var H = isNode ? require('./htmlparse.js') : root.A11YSCOPE_HTML;
  var C = isNode ? require('./css.js') : root.A11YSCOPE_CSS;
  var RULE_LIST = isNode ? require('./rules.js') : root.A11YSCOPE_RULES;
  var VERSION = '0.1.0';

  var RULES = {};
  RULE_LIST.forEach(function (r) { RULES[r.id] = r; });
  var SEV_ORDER = { error: 0, warning: 1, info: 2 };

  var ARIA_ATTRIBUTES = new Set('aria-activedescendant aria-atomic aria-autocomplete aria-braillelabel aria-brailleroledescription aria-busy aria-checked aria-colcount aria-colindex aria-colindextext aria-colspan aria-controls aria-current aria-describedby aria-description aria-details aria-disabled aria-dropeffect aria-errormessage aria-expanded aria-flowto aria-grabbed aria-haspopup aria-hidden aria-invalid aria-keyshortcuts aria-label aria-labelledby aria-level aria-live aria-modal aria-multiline aria-multiselectable aria-orientation aria-owns aria-placeholder aria-posinset aria-pressed aria-readonly aria-relevant aria-required aria-roledescription aria-rowcount aria-rowindex aria-rowindextext aria-rowspan aria-selected aria-setsize aria-sort aria-valuemax aria-valuemin aria-valuenow aria-valuetext'.split(' '));
  var ARIA_ROLES = new Set('alert alertdialog application article banner blockquote button caption cell checkbox code columnheader combobox complementary contentinfo definition deletion dialog directory document emphasis feed figure form generic grid gridcell group heading img insertion link list listbox listitem log main marquee math menu menubar menuitem menuitemcheckbox menuitemradio meter navigation none note option paragraph presentation progressbar radio radiogroup region row rowgroup rowheader scrollbar search searchbox separator slider spinbutton status strong subscript superscript switch tab table tablist tabpanel term textbox time timer toolbar tooltip tree treegrid treeitem doc-abstract doc-acknowledgments doc-afterword doc-appendix doc-backlink doc-biblioentry doc-bibliography doc-biblioref doc-chapter doc-colophon doc-conclusion doc-cover doc-credit doc-credits doc-dedication doc-endnote doc-endnotes doc-epigraph doc-epilogue doc-errata doc-example doc-footnote doc-foreword doc-glossary doc-glossref doc-index doc-introduction doc-noteref doc-notice doc-pagebreak doc-pagefooter doc-pageheader doc-pagelist doc-part doc-preface doc-prologue doc-pullquote doc-qna doc-subtitle doc-tip doc-toc graphics-document graphics-object graphics-symbol'.split(' '));
  var ABSTRACT_ROLES = new Set('command composite input landmark range roletype section sectionhead select structure widget window'.split(' '));

  var WS = ' \t\n\r\x0b\f\x1c\x1d\x1e\x1f\x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000';
  var WS_CLASS = '[' + WS.replace(/[\\\]\^-]/g, '\\$&') + ']';
  var WS_RE_G = new RegExp(WS_CLASS + '+', 'g');
  var WS_ONE = new RegExp(WS_CLASS);

  var HEADINGS = { h1: 1, h2: 2, h3: 3, h4: 4, h5: 5, h6: 6 };
  var BUTTON_INPUTS = ['button', 'submit', 'reset'];
  var VAGUE = new Set(['click here', 'click', 'here', 'read more', 'more', 'learn more', 'details', 'more details',
    'link', 'this link', 'go', 'continue', 'read', 'info', 'more info', 'more information',
    'see more', 'view more', 'see details', 'view details', 'find out more', 'this', 'page',
    'click this', 'click to read more', 'full story', 'continue reading']);
  var NEW_WINDOW_HINTS = ['new window', 'new tab', 'opens in', 'opens a new', 'external', 'pop-up', 'popup'];

  function lower(s) { return s.replace(/\u0130/g, 'i\u0307').toLowerCase(); }
  function pyStripChars(s, chars) {
    var a = 0, b = s.length;
    while (a < b && chars.indexOf(s[a]) >= 0) a++;
    while (b > a && chars.indexOf(s[b - 1]) >= 0) b--;
    return s.slice(a, b);
  }
  function pyStrip(s) { return pyStripChars(s, WS); }
  function collapse(s) { return pyStrip(s.replace(WS_RE_G, ' ')); }
  function wsSplit(s) { return s.split(new RegExp(WS_CLASS + '+')); }
  function has(set, x) { return set.indexOf(x) >= 0; }

  function truthyHidden(node) { return lower(pyStrip(node.get('aria-hidden') || '')) === 'true'; }

  function isHidden(node) {
    var cur = node;
    while (cur !== null && cur.kind === 'element') {
      if (cur.has('hidden')) return true;
      if (cur.tag === 'input' && lower(cur.get('type') || '') === 'hidden') return true;
      if (has(['template', 'script', 'style', 'datalist'], cur.tag)) return true;
      cur = cur.parent;
    }
    return false;
  }

  function roleOf(node) {
    var raw = node.get('role');
    if (raw === null) return null;
    var toks = wsSplit(pyStrip(raw));
    for (var i = 0; i < toks.length; i++) {
      var t = lower(toks[i]);
      if (ARIA_ROLES.has(t)) return t;
    }
    return null;
  }

  var KNOWN_INPUT = new Set(['hidden', 'text', 'search', 'tel', 'url', 'email', 'password', 'date', 'month', 'week',
    'time', 'datetime-local', 'number', 'range', 'color', 'checkbox', 'radio', 'file',
    'submit', 'image', 'reset', 'button']);
  function inputType(node) {
    var t = lower(pyStrip(node.get('type') || 'text'));
    return KNOWN_INPUT.has(t) ? t : 'text';
  }

  function cmpStr(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  function Checker(doc) {
    this.doc = doc;
    this.elements = doc.elements;
    this.usesClasses = this.elements.some(function (e) { return e.has('class'); });
    this.hasLinks = this.elements.some(function (e) { return e.tag === 'link' && lower(e.get('rel') || '').indexOf('stylesheet') >= 0; });
    this.findings = [];
    this.ids = new Map();
    this.labelsFor = new Map();
    var self = this;
    this.elements.forEach(function (el) {
      var i = el.get('id');
      if (i !== null && i !== '' && !self.ids.has(i)) self.ids.set(i, el);
    });
    this.elements.forEach(function (el) {
      if (el.tag === 'label') {
        var f = el.get('for');
        if (f) {
          if (!self.labelsFor.has(f)) self.labelsFor.set(f, []);
          self.labelsFor.get(f).push(el);
        }
      }
    });
  }

  Checker.prototype.add = function (rule, node, message, fix) {
    var r = RULES[rule];
    this.findings.push({
      rule: rule, severity: r.severity, wcag: r.wcag, level: r.level,
      line: node.line, column: node.col + 1, element: node.kind === 'element' ? node.tag : '',
      message: message, fix: fix, _order: node.order
    });
  };

  Checker.prototype.rawText = function (node) {
    var out = [];
    var self = this;
    node.children.forEach(function (c) {
      if (c.kind === 'text') out.push(c.data);
      else if (c.kind === 'element') out.push(self.rawText(c));
    });
    return out.join('');
  };

  Checker.prototype.textContent = function (node, inLabelOf) {
    var parts = [];
    var self = this;
    function visit(n) {
      n.children.forEach(function (c) {
        if (c.kind === 'text') parts.push(c.data);
        else if (c.kind === 'element') {
          if (c.has('hidden') || truthyHidden(c)) return;
          if (has(['script', 'style', 'template', 'noscript'], c.tag)) return;
          if (c.tag === 'img' || (c.tag === 'input' && inputType(c) === 'image')) {
            parts.push(' ' + (c.get('alt') || '') + ' ');
            return;
          }
          if (c === inLabelOf) return;
          var r = roleOf(c);
          if (has(['img', 'presentation', 'none'], r) && pyStrip(c.get('aria-label') || '')) {
            parts.push(' ' + c.get('aria-label') + ' ');
            return;
          }
          if (c.tag === 'svg') {
            var title = c.walk().find(function (t) { return t.tag === 'title'; });
            var label = pyStrip(c.get('aria-label') || '');
            if (label) parts.push(' ' + c.get('aria-label') + ' ');
            else if (title !== undefined) parts.push(' ' + self.rawText(title) + ' ');
            return;
          }
          visit(c);
        }
      });
    }
    visit(node);
    return collapse(parts.join(''));
  };

  Checker.prototype.labelledbyText = function (node) {
    var ref = node.get('aria-labelledby');
    if (ref === null) return '';
    var parts = [];
    var self = this;
    wsSplit(pyStrip(ref)).forEach(function (i) {
      var target = self.ids.get(i);
      if (target === undefined) return;
      if (target === node) { parts.push(self.textContent(target)); return; }
      var label = pyStrip(target.get('aria-label') || '');
      parts.push(label ? label : self.textContent(target));
    });
    return collapse(parts.join(' '));
  };
  Checker.prototype.ariaName = function (node) {
    var by = this.labelledbyText(node);
    if (by) return by;
    return collapse(node.get('aria-label') || '');
  };
  Checker.prototype.titleName = function (node) { return collapse(node.get('title') || ''); };

  Checker.prototype.altIsFilename = function (alt, src) {
    var a = lower(alt);
    var ext = '\\.(?:jpe?g|png|gif|svg|webp|bmp|avif|tiff?|ico)';
    if (new RegExp(ext + '$').test(a)) return true;
    var s = src.split('?')[0].split('#')[0];
    var slash = s.lastIndexOf('/');
    var base = lower(slash >= 0 ? s.slice(slash + 1) : s);
    if (!base) return false;
    var stem = base.replace(new RegExp(ext + '$'), '');
    return a === base || (a === stem && stem.length > 0 && src !== '');
  };

  Checker.prototype.checkImages = function () {
    var self = this;
    this.elements.forEach(function (el) {
      if (el.tag !== 'img' || isHidden(el)) return;
      var r = roleOf(el);
      if (el.has('alt')) {
        var alt = collapse(el.get('alt') || '');
        if (alt && self.altIsFilename(alt, el.get('src') || '')) {
          self.add('img-alt-filename', el, 'Image alt text "' + alt + '" repeats the file name.',
            'Describe what the image shows, or use alt="" if it is decorative.');
        }
        return;
      }
      if (r === 'presentation' || r === 'none') return;
      if (self.ariaName(el) || self.titleName(el)) return;
      self.add('img-alt-missing', el, 'Image has no alt attribute.',
        'Add alt text that describes the image, or alt="" if it is purely decorative.');
    });
    this.elements.forEach(function (el) {
      if (el.tag === 'area' && el.has('href') && !isHidden(el)) {
        if (!collapse(el.get('alt') || '') && !self.ariaName(el)) {
          self.add('area-alt-missing', el, 'Image map area has no alt text.',
            'Add an alt attribute that describes where the area links to.');
        }
      }
      if (el.tag === 'input' && inputType(el) === 'image' && !isHidden(el)) {
        if (!collapse(el.get('alt') || '') && !self.ariaName(el) && !self.titleName(el)) {
          self.add('input-image-alt-missing', el, 'Image button (input type=image) has no alt text.',
            "Add an alt attribute that describes the button's action.");
        }
      }
      if (el.tag === 'object' && !isHidden(el)) {
        if (!self.textContent(el) && !self.ariaName(el) && !self.titleName(el)) {
          self.add('object-label-missing', el, 'object element has no accessible description.',
            'Put fallback text inside the object element, or add aria-label.');
        }
      }
    });
  };

  Checker.prototype.labelTextFor = function (el) {
    var parts = [];
    var self = this;
    var i = el.get('id');
    if (i) {
      (this.labelsFor.get(i) || []).forEach(function (lab) {
        parts.push(self.textContent(lab));
        if (!parts[parts.length - 1]) parts.push(self.ariaName(lab) || self.titleName(lab));
      });
    }
    var ancs = el.ancestors();
    for (var k = 0; k < ancs.length; k++) {
      var anc = ancs[k];
      if (anc.tag === 'label') {
        parts.push(this.textContent(anc, el));
        if (!collapse(parts.join(' '))) parts.push(this.ariaName(anc) || this.titleName(anc));
        break;
      }
    }
    return collapse(parts.join(' '));
  };

  Checker.prototype.checkForms = function () {
    var self = this;
    this.elements.forEach(function (el) {
      var it = el.tag === 'input' ? inputType(el) : null;
      var isControl = el.tag === 'select' || el.tag === 'textarea' ||
        (el.tag === 'input' && it !== 'hidden' && !has(BUTTON_INPUTS, it) && it !== 'image');
      if (!isControl || isHidden(el)) return;
      if (self.ariaName(el) || self.labelTextFor(el) || self.titleName(el)) return;
      var kind = el.tag !== 'input' ? el.tag : 'input type=' + inputType(el);
      self.add('form-label-missing', el, 'Form control (' + kind + ') has no label.',
        'Add a <label for="id">, wrap the control in a <label>, or add aria-label.');
    });
    var ids = new Set();
    this.elements.forEach(function (el) { if (el.get('id')) ids.add(el.get('id')); });
    this.elements.forEach(function (el) {
      if (el.tag === 'label' && el.has('for')) {
        var f = el.get('for') || '';
        if (pyStrip(f) === '' || !ids.has(f)) {
          self.add('label-for-missing-id', el, 'Label for="' + f + '" does not match any element id.',
            'Point the for attribute at the id of the control it labels.');
        }
      }
    });
  };

  Checker.prototype.contentName = function (el) {
    return this.ariaName(el) || this.textContent(el) || this.titleName(el);
  };

  Checker.prototype.checkButtons = function () {
    var self = this;
    this.elements.forEach(function (el) {
      if (isHidden(el)) return;
      if (el.tag === 'button' || roleOf(el) === 'button') {
        if (!has(['input', 'img', 'a'], el.tag)) {
          if (!self.contentName(el)) {
            self.add('button-name-missing', el, 'Button has no accessible name.',
              'Add text inside the button, or an aria-label if it only shows an icon.');
            return;
          }
        }
      }
      if (el.tag === 'input' && has(BUTTON_INPUTS, inputType(el))) {
        var t = inputType(el);
        var value = collapse(el.get('value') || '');
        if (t === 'button' && !value && !self.ariaName(el) && !self.titleName(el)) {
          self.add('button-name-missing', el, 'Button (input type=button) has no value or label.',
            'Set the value attribute to the button text, or add aria-label.');
        }
      }
    });
  };

  Checker.prototype.isLink = function (el) {
    if (el.tag === 'a' || el.tag === 'area') return el.has('href');
    return roleOf(el) === 'link';
  };

  Checker.prototype.describedbyText = function (el) {
    var ref = el.get('aria-describedby');
    if (!ref) return '';
    var parts = [];
    var self = this;
    wsSplit(pyStrip(ref)).forEach(function (i) {
      var t = self.ids.get(i);
      if (t !== undefined) parts.push(self.textContent(t));
    });
    return parts.join(' ');
  };

  Checker.prototype.hasContextLabel = function (el) {
    var aria = this.ariaName(el);
    if (aria && !VAGUE.has(collapse(pyStripChars(lower(aria), WS + '.!?')))) return true;
    return false;
  };

  Checker.prototype.checkLinks = function () {
    var self = this;
    this.elements.forEach(function (el) {
      if (!self.isLink(el) || isHidden(el) || el.tag === 'area') return;
      var name = self.contentName(el);
      if (!name) {
        self.add('link-name-missing', el, 'Link has no accessible name.',
          'Add link text, or alt text on the image inside, or an aria-label.');
        return;
      }
      var key = pyStripChars(lower(name), WS + '.!?>\u00bb\u203a:\u2026');
      key = collapse(key.replace(/\u2192/g, ' '));
      if (VAGUE.has(key) && !self.hasContextLabel(el)) {
        self.add('link-text-vague', el, 'Link text "' + name + '" does not say where the link goes.',
          'Use link text that describes the destination, or add a descriptive aria-label.');
      }
      if (lower(pyStrip(el.get('target') || '')) === '_blank') {
        var hint = lower([name, el.get('title') || '', el.get('aria-description') || '', self.describedbyText(el), self.textContent(el)].join(' '));
        if (!NEW_WINDOW_HINTS.some(function (h) { return hint.indexOf(h) >= 0; })) {
          self.add('link-new-window', el, 'Link opens a new window or tab without telling the user.',
            'Say so in the link text or a visually hidden span, e.g. "(opens in a new tab)".');
        }
      }
    });
  };

  Checker.prototype.htmlEl = function () {
    var h = this.elements.find(function (e) { return e.tag === 'html'; });
    return h === undefined ? null : h;
  };

  Checker.prototype.checkLang = function () {
    var html = this.htmlEl();
    if (html === null) return;
    var lang = html.get('lang');
    if (lang === null) lang = html.get('xml:lang');
    if (lang === null || collapse(lang) === '') {
      this.add('html-lang-missing', html, 'The html element has no lang attribute.',
        'Add lang to <html>, for example <html lang="en">.');
      return;
    }
    var value = collapse(lang);
    if (!/^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*$/.test(value)) {
      this.add('html-lang-invalid', html, 'lang="' + value + '" does not look like a language tag.',
        'Use a BCP 47 tag such as en, en-US or pt-BR.');
    }
  };

  Checker.prototype.checkTitle = function () {
    if (this.htmlEl() === null) return;
    var head = this.elements.find(function (e) { return e.tag === 'head'; });
    var title = null;
    if (head !== undefined) {
      for (var k = 0; k < head.children.length; k++) {
        var c = head.children[k];
        if (c.kind === 'element' && c.tag === 'title') { title = c; break; }
      }
    } else {
      var t = this.elements.find(function (e) {
        return e.tag === 'title' && !e.ancestors().some(function (a) { return a.tag === 'svg'; });
      });
      title = t === undefined ? null : t;
    }
    var html = this.htmlEl();
    if (title === null) {
      this.add('title-missing', html, 'The document has no title element.',
        'Add a <title> inside <head> that describes the page.');
    } else if (collapse(this.rawText(title)) === '') {
      this.add('title-empty', title, 'The document title is empty.',
        'Put a short description of the page inside <title>.');
    }
  };

  Checker.prototype.checkHeadings = function () {
    var prev = 0, h1s = [], self = this;
    this.elements.forEach(function (el) {
      var level = Object.prototype.hasOwnProperty.call(HEADINGS, el.tag) ? HEADINGS[el.tag] : null;
      if (level === null && roleOf(el) === 'heading') {
        var raw = pyStrip(el.get('aria-level') || '');
        level = (/^[0-9]+$/.test(raw) && parseInt(raw, 10) >= 1) ? parseInt(raw, 10) : 2;
      }
      if (level === null || isHidden(el) || truthyHidden(el)) return;
      if (!self.contentName(el)) {
        self.add('heading-empty', el, 'Heading has no text.',
          'Add text to the heading, or remove it if it is only used for styling.');
      }
      if (prev && level > prev + 1) {
        self.add('heading-skipped', el, 'Heading level jumps from h' + prev + ' to h' + level + '.',
          'Use h' + (prev + 1) + ' here, or reorder the headings so levels increase by one.');
      }
      prev = level;
      if (el.tag === 'h1' || (roleOf(el) === 'heading' && level === 1)) h1s.push(el);
    });
    h1s.slice(1).forEach(function (extra) {
      self.add('heading-multiple-h1', extra, 'Page has more than one h1 heading.',
        'Keep a single h1 for the page title and use h2 for the next level.');
    });
  };

  Checker.prototype.checkIds = function () {
    var seen = new Map(), self = this;
    this.elements.forEach(function (el) {
      var i = el.get('id');
      if (i === null || i === '') return;
      if (seen.has(i)) {
        self.add('id-duplicate', el, 'id="' + i + '" is already used on line ' + seen.get(i).line + '.',
          'Give each element a unique id; labels and ARIA references need unique ids.');
      } else seen.set(i, el);
    });
  };

  Checker.prototype.checkFramesAndTabindex = function () {
    var self = this;
    this.elements.forEach(function (el) {
      if (el.tag === 'iframe' && !isHidden(el) && !truthyHidden(el)) {
        if (!collapse(el.get('title') || '') && !self.ariaName(el)) {
          self.add('iframe-title-missing', el, 'iframe has no title.',
            "Add a title attribute that describes the frame's content.");
        }
      }
      var ti = el.get('tabindex');
      if (ti !== null && !isHidden(el)) {
        var t = pyStrip(ti);
        if (/^\+?[0-9]+$/.test(t) && parseInt(t, 10) > 0) {
          self.add('tabindex-positive', el, 'tabindex="' + t + '" puts this element ahead of the natural focus order.',
            'Use tabindex="0" and place the element in the right spot in the markup.');
        }
      }
    });
  };

  Checker.prototype.isFocusable = function (el) {
    var ti = el.get('tabindex');
    if (ti !== null) {
      var t = pyStrip(ti);
      if (/^[+-]?[0-9]+$/.test(t)) return parseInt(t, 10) >= 0 && !el.has('disabled');
    }
    if (el.has('disabled')) return false;
    if (el.tag === 'a' || el.tag === 'area') return el.has('href');
    if (has(['button', 'select', 'textarea', 'summary'], el.tag)) return true;
    if (el.tag === 'input') return inputType(el) !== 'hidden';
    if (el.tag === 'iframe') return true;
    if (el.tag === 'audio' || el.tag === 'video') return el.has('controls');
    var ce = el.get('contenteditable');
    if (ce !== null && has(['', 'true', 'plaintext-only'], lower(pyStrip(ce)))) return true;
    if (el.tag === 'details') return false;
    return false;
  };

  Checker.prototype.checkAria = function () {
    var self = this;
    this.elements.forEach(function (el) {
      Object.keys(el.attrs).forEach(function (name) {
        if (name.indexOf('aria-') === 0 && !ARIA_ATTRIBUTES.has(name)) {
          self.add('aria-attr-invalid', el, name + ' is not a valid ARIA attribute.',
            'Remove the attribute or correct its spelling (see the WAI-ARIA attribute list).');
        }
      });
      var raw = el.get('role');
      if (raw !== null) {
        var tokens = wsSplit(pyStrip(raw)).filter(function (t) { return t; }).map(lower);
        var bad = tokens.filter(function (t) { return !ARIA_ROLES.has(t); });
        if (!tokens.some(function (t) { return ARIA_ROLES.has(t); })) {
          var nb = bad.filter(function (t) { return !ABSTRACT_ROLES.has(t); });
          bad = nb.length ? nb : (tokens.length ? bad : ['']);
          if (tokens.length === 0) bad = [];
          var shown = bad.join(', ');
          if (bad.length) {
            self.add('aria-role-invalid', el, 'role="' + shown + '" is not a valid ARIA role.',
              'Use a valid WAI-ARIA role, or remove the role attribute.');
          }
        }
      }
      if (truthyHidden(el) && !isHidden(el)) {
        if (self.isFocusable(el)) {
          self.add('aria-hidden-focusable', el, 'aria-hidden=true is set on a focusable element.',
            'Remove aria-hidden, or take the element out of the tab order.');
        } else {
          var inner = el.walk().find(function (d) { return d !== el && self.isFocusable(d) && !isHidden(d); });
          if (inner !== undefined) {
            self.add('aria-hidden-focusable', el, 'aria-hidden=true hides a focusable <' + inner.tag + '> (line ' + inner.line + ').',
              'Move aria-hidden off the container, or take the focusable content out of the tab order.');
          }
        }
      }
    });
  };

  function ownerTable(cell) {
    var ancs = cell.ancestors();
    for (var i = 0; i < ancs.length; i++) if (ancs[i].tag === 'table') return ancs[i];
    return null;
  }

  Checker.prototype.referencedByHeaders = function (i) {
    return this.elements.some(function (el) {
      var h = el.get('headers');
      return h && wsSplit(pyStrip(h)).indexOf(i) >= 0;
    });
  };

  Checker.prototype.checkTables = function () {
    var self = this;
    this.elements.forEach(function (el) {
      if (el.tag === 'table' && !isHidden(el)) {
        var r = roleOf(el);
        if (r === 'presentation' || r === 'none') return;
        var cells = el.walk().filter(function (d) { return (d.tag === 'td' || d.tag === 'th') && ownerTable(d) === el; });
        if (!cells.length) return;
        var hasTh = cells.some(function (d) { return d.tag === 'th'; }) ||
          cells.some(function (d) { var rr = roleOf(d); return rr === 'columnheader' || rr === 'rowheader'; });
        if (!hasTh) {
          self.add('table-header-missing', el, 'Table has no header cells (th).',
            'Use <th scope="col"> or <th scope="row"> for header cells, or role="presentation" if the table is only for layout.');
        }
      }
      if (el.tag === 'th' && !isHidden(el) && !el.has('scope')) {
        var table = ownerTable(el);
        if (table !== null) { var tr = roleOf(table); if (tr === 'presentation' || tr === 'none') return; }
        if (el.has('id') && self.referencedByHeaders(el.get('id') || '')) return;
        self.add('th-scope-missing', el, 'th element has no scope attribute.',
          'Add scope="col" or scope="row" so screen readers can associate cells with headers.');
      }
    });
  };

  Checker.prototype.checkMediaViewportSkip = function () {
    var self = this;
    this.elements.forEach(function (el) {
      if ((el.tag === 'audio' || el.tag === 'video') && el.has('autoplay') && !el.has('muted')) {
        self.add('media-autoplay', el, el.tag + ' autoplays with sound.',
          'Remove autoplay, or add muted and let users start playback themselves.');
      }
      if (el.tag === 'meta' && lower(pyStrip(el.get('name') || '')) === 'viewport') {
        var content = lower(el.get('content') || '');
        var problems = [];
        var m = new RegExp('user-scalable' + WS_CLASS + '*=' + WS_CLASS + '*([^,;' + WS.slice(1) + ']+)').exec(content);
        if (m && (m[1] === 'no' || m[1] === '0')) problems.push('user-scalable=' + m[1]);
        m = new RegExp('maximum-scale' + WS_CLASS + '*=' + WS_CLASS + '*([0-9]*\\.?[0-9]+)').exec(content);
        if (m && parseFloat(m[1]) < 2) problems.push('maximum-scale=' + m[1]);
        if (problems.length) {
          self.add('viewport-zoom-disabled', el, 'Viewport setting limits zoom: ' + problems.join(', ') + '.',
            'Use <meta name="viewport" content="width=device-width, initial-scale=1"> without user-scalable=no or maximum-scale.');
        }
      }
    });
    this.checkSkipLink();
  };

  Checker.prototype.checkSkipLink = function () {
    if (this.htmlEl() === null) return;
    var navs = this.elements.filter(function (e) { return (e.tag === 'nav' || roleOf(e) === 'navigation') && !isHidden(e); });
    if (!navs.length) return;
    var navLinks = 0;
    navs.forEach(function (n) { n.walk().forEach(function (d) { if (d.tag === 'a' && d.has('href')) navLinks++; }); });
    if (navLinks < 2) return;
    var ids = this.ids;
    var links = this.elements.filter(function (e) { return e.tag === 'a' && e.has('href'); });
    var first = links.slice(0, 5);
    for (var k = 0; k < first.length; k++) {
      var href = pyStrip(first[k].get('href') || '');
      if (href.indexOf('#') === 0 && href.length > 1 && ids.has(href.slice(1))) return;
    }
    this.add('skip-link-missing', navs[0], 'Page has navigation but no skip link before it.',
      'Add a link such as <a href="#main">Skip to main content</a> as the first focusable element.');
  };

  // ------------------------------------------------------------ contrast
  var CSSWS = ' \t\n\r\f';
  function cssStrip(s) { return pyStripChars(s, CSSWS); }

  function splitSelectorList(sel) {
    var out = [], depth = 0, cur = '';
    for (var i = 0; i < sel.length; i++) {
      var ch = sel[i];
      if (ch === '(' || ch === '[') depth++;
      else if (ch === ')' || ch === ']') depth = Math.max(0, depth - 1);
      if (ch === ',' && depth === 0) { out.push(cur); cur = ''; }
      else cur += ch;
    }
    out.push(cur);
    return out.filter(function (s) { return cssStrip(s); });
  }

  function setProp(props, prop, value, important, rank) {
    var old = props.get(prop);
    if (old === undefined) { props.set(prop, [value, important, rank]); return; }
    if (old[1] && !important) return;
    props.set(prop, [value, important, rank]);
  }

  function backgroundShorthandColor(value) {
    var v = cssStrip(value);
    var low = lower(v);
    if (low.indexOf('url(') >= 0 || low.indexOf('gradient(') >= 0 || low.indexOf('image(') >= 0 || low.indexOf('var(') >= 0) return 'unknown';
    var tokens = [], depth = 0, cur = '';
    for (var i = 0; i < v.length; i++) {
      var ch = v[i];
      if (ch === '(') depth++;
      else if (ch === ')') depth--;
      if (CSSWS.indexOf(ch) >= 0 && depth === 0) { if (cur) { tokens.push(cur); cur = ''; } }
      else cur += ch;
    }
    if (cur) tokens.push(cur);
    if (!tokens.length) return 'unknown';
    var first = tokens[0];
    if (has(['inherit', 'initial', 'unset', 'revert'], lower(first))) return lower(first) !== 'initial' ? 'unknown' : [0.0, 0.0, 0.0, 0.0];
    var c = C.parseColor(first);
    if (c === null || c === 'currentcolor') return 'unknown';
    return c[3] === 0 ? null : c;
  }

  var FONT_SCALE = { h1: 2.0, h2: 1.5, h3: 1.17, h4: 1.0, h5: 0.83, h6: 0.67, small: 0.8333, big: 1.2 };
  var ABS_SIZES = { 'xx-small': 9.0, 'x-small': 10.0, small: 13.0, medium: 16.0, large: 18.0, 'x-large': 24.0, 'xx-large': 32.0, 'xxx-large': 48.0 };

  function lengthPx(raw, parent) {
    if (Object.prototype.hasOwnProperty.call(ABS_SIZES, raw)) return ABS_SIZES[raw];
    if (raw === 'smaller') return parent / 1.2;
    if (raw === 'larger') return parent * 1.2;
    var m = /^([+-]?(?:\d+\.?\d*|\.\d+))(px|pt|pc|em|rem|%|ex|ch)?$/.exec(raw);
    if (!m) return null;
    var v = parseFloat(m[1]);
    var unit = m[2] || '';
    if (unit === 'px') return v;
    if (unit === '') return null;
    if (unit === 'pt') return v * 96.0 / 72.0;
    if (unit === 'pc') return v * 16.0;
    if (unit === 'em') return v * parent;
    if (unit === 'rem') return v * 16.0;
    if (unit === '%') return v * parent / 100.0;
    if (unit === 'ex' || unit === 'ch') return v * parent / 2.0;
    return null;
  }

  function pyFloat(s) {
    // Python float(): optional sign, digits, inf/nan not needed; underscores allowed between digits
    var t = s.trim();
    if (!/^[+-]?(?:(?:\d(?:_?\d)*)\.?\d*|\.\d(?:_?\d)*)(?:[eE][+-]?\d(?:_?\d)*)?$/.test(t)) return null;
    return parseFloat(t.replace(/_/g, ''));
  }

  Checker.prototype.hasDirectText = function (el) {
    return el.children.some(function (c) { return c.kind === 'text' && collapse(c.data); });
  };

  Checker.prototype.checkContrast = function () {
    var rules = [], order = 0, self = this;
    this.elements.forEach(function (st) {
      if (st.tag !== 'style') return;
      if (!has(['text/css', ''], lower(pyStrip(st.get('type') || 'text/css')))) return;
      var media = st.get('media');
      if (media !== null && !has(['', 'all', 'screen'], lower(pyStrip(media)))) return;
      var css = st.children.filter(function (c) { return c.kind === 'text'; }).map(function (c) { return c.data; }).join('');
      var parsed = C.parseStylesheet(css)[0];
      parsed.forEach(function (rule) {
        splitSelectorList(rule[0]).forEach(function (one) {
          var ps = C.parseSelector(one);
          order++;
          if (ps === null) return;
          rules.push([C.specificity(ps), order, ps, rule[1]]);
        });
      });
    });
    var styled = this.elements.filter(function (el) { return self.hasDirectText(el); });
    if (!styled.length) return;
    var cache = new Map();
    function computed(el) {
      if (cache.has(el)) return cache.get(el);
      var matched = [];
      rules.forEach(function (r) { if (C.matches(el, r[2])) matched.push([r[0], r[1], r[3]]); });
      matched.sort(function (a, b) {
        for (var k = 0; k < 3; k++) { if (a[0][k] !== b[0][k]) return a[0][k] - b[0][k]; }
        return a[1] - b[1];
      });
      var props = new Map();
      var rank = 0;
      matched.forEach(function (m) {
        m[2].forEach(function (d) { rank++; setProp(props, d[0], d[1], d[2], rank); });
      });
      if (el.has('style')) {
        C.splitDeclarations(el.get('style') || '').forEach(function (d) {
          rank++;
          var old = props.get(d[0]);
          if (old === undefined || d[2] || !old[1]) props.set(d[0], [d[1], d[2], rank]);
        });
      }
      cache.set(el, props);
      return props;
    }
    this.computed = computed;
    styled.forEach(function (el) {
      if (isHidden(el) || truthyHidden(el) || self.cssHidden(el, computed)) return;
      if (has(['option', 'optgroup', 'title'], el.tag)) return;
      self.contrastFor(el, computed);
    });
  };

  Checker.prototype.cssHidden = function (el, computed) {
    var cur = el;
    while (cur !== null && cur.kind === 'element') {
      var p = computed(cur);
      if (p.has('display') && lower(pyStrip(p.get('display')[0])) === 'none') return true;
      if (p.has('visibility') && has(['hidden', 'collapse'], lower(pyStrip(p.get('visibility')[0])))) return true;
      cur = cur.parent;
    }
    return false;
  };

  Checker.prototype.inherited = function (el, computed, names) {
    var cur = el;
    while (cur !== null && cur.kind === 'element') {
      var p = computed(cur);
      var best = null;
      names.forEach(function (n) {
        if (p.has(n) && (best === null || p.get(n)[2] > best[1][2])) best = [n, p.get(n)];
      });
      if (best !== null) return [cur, best[0], best[1][0]];
      cur = cur.parent;
    }
    return [null, null, null];
  };

  Checker.prototype.ownBackground = function (el, computed) {
    var p = computed(el);
    if (el.tag === 'body' && el.has('bgcolor') && !p.has('background') && !p.has('background-color')) {
      var raw = pyStrip(el.get('bgcolor') || '');
      var c0 = C.parseColor((raw.indexOf('#') === 0 || !/^[0-9a-fA-F]{3,6}$/.test(raw)) ? raw : '#' + raw);
      return c0 !== null ? c0 : 'unknown';
    }
    var cands = [];
    ['background', 'background-color'].forEach(function (n) { if (p.has(n)) cands.push([p.get(n)[2], n, p.get(n)[0]]); });
    if (p.has('background-image') && lower(pyStrip(p.get('background-image')[0])) !== 'none') {
      if (!cands.length || p.get('background-image')[2] > Math.max.apply(null, cands.map(function (c) { return c[0]; }))) return 'unknown';
    }
    if (!cands.length) return null;
    var best = cands[0];
    cands.forEach(function (c) { if (c[0] > best[0]) best = c; }); // max() returns the first maximal item
    var name = best[1], value = best[2];
    if (name === 'background-color') {
      var c = C.parseColor(value);
      if (c === null || c === 'currentcolor') return 'unknown';
      return c[3] === 0 ? null : c;
    }
    return backgroundShorthandColor(value);
  };

  Checker.prototype.ownOpacity = function (el, computed) {
    var p = computed(el);
    if (!p.has('opacity')) return 1.0;
    var v = pyStrip(p.get('opacity')[0]);
    if (v.endsWith('%')) { var f = pyFloat(v.slice(0, -1)); return f === null ? null : f / 100.0; }
    return pyFloat(v);
  };

  Checker.prototype.fontSizePx = function (el, computed) {
    var chain = [], cur = el;
    while (cur !== null && cur.kind === 'element') { chain.push(cur); cur = cur.parent; }
    var size = 16.0;
    for (var i = chain.length - 1; i >= 0; i--) {
      var node = chain[i];
      var p = computed(node);
      var raw = null;
      if (p.has('font-size')) raw = p.get('font-size')[0];
      else if (p.has('font')) {
        var m = /(\d*\.?\d+(?:px|pt|em|rem|%))/.exec(p.get('font')[0]);
        raw = m ? m[1] : null;
      }
      if (raw === null) {
        if (Object.prototype.hasOwnProperty.call(FONT_SCALE, node.tag)) size = size * FONT_SCALE[node.tag];
        continue;
      }
      var parsed = lengthPx(lower(cssStrip(raw)), size);
      if (parsed !== null) size = parsed;
    }
    return size;
  };

  Checker.prototype.isLargeText = function (el, computed) {
    var size = this.fontSizePx(el, computed);
    var weight = this.inherited(el, computed, ['font-weight'])[2];
    var bold = false;
    if (weight !== null) {
      var w = lower(pyStrip(weight));
      bold = w === 'bold' || w === 'bolder' || (/^\d+$/.test(w) && parseInt(w, 10) >= 700);
    } else if ([el].concat(el.ancestors()).some(function (a) { return a.tag === 'b' || a.tag === 'strong'; })) bold = true;
    return size >= 24.0 || (bold && size >= 18.6667);
  };

  function fmt2(x) {
    // fixed 2 decimals of a value that is already a multiple of 0.01
    return x.toFixed(2);
  }

  Checker.prototype.contrastFor = function (el, computed) {
    var colorRaw = this.inherited(el, computed, ['color'])[2];
    if (colorRaw === null) return;
    var fg = C.parseColor(colorRaw);
    if (fg === null || fg === 'currentcolor') return;
    var layers = [], cur = el, base = null;
    while (cur !== null && cur.kind === 'element') {
      var bg = this.ownBackground(cur, computed);
      if (bg === 'unknown') return;
      var op = this.ownOpacity(cur, computed);
      if (op === null) return;
      if (bg !== null) {
        if (op < 1) return;
        layers.push(bg);
        if (bg[3] >= 1) { base = bg; break; }
      } else if (op < 1) return;
      cur = cur.parent;
    }
    if (base === null) {
      if (this.usesClasses || this.hasLinks) return;
      base = [255.0, 255.0, 255.0, 1.0];
    }
    var result = base;
    var top = (layers.length && base === layers[layers.length - 1]) ? layers.slice(0, -1) : layers;
    for (var i = top.length - 1; i >= 0; i--) result = C.composite(top[i], result);
    var bgFinal = result;
    var fgFinal = fg[3] >= 1 ? fg : C.composite(fg, bgFinal);
    var ratio = C.contrastRatio(fgFinal, bgFinal);
    var large = this.isLargeText(el, computed);
    var threshold = large ? 3.0 : 4.5;
    var shown = Math.floor(ratio * 100 + 1e-9) / 100;
    if (shown < threshold) {
      this.add('contrast-low', el,
        'Text contrast is ' + fmt2(shown) + ':1, below ' + (large ? '3' : '4.5') + ':1' + (large ? ' for large text.' : ' for normal text.'),
        'Darken the text or lighten the background until the contrast ratio is high enough.');
    }
  };

  Checker.prototype.run = function () {
    this.checkLang();
    this.checkTitle();
    this.checkImages();
    this.checkForms();
    this.checkButtons();
    this.checkLinks();
    this.checkHeadings();
    this.checkIds();
    this.checkFramesAndTabindex();
    this.checkAria();
    this.checkTables();
    this.checkMediaViewportSkip();
    this.checkContrast();
    var fs = this.findings;
    fs.sort(function (a, b) {
      return (a.line - b.line) || (a.column - b.column) || (a._order - b._order) || cmpStr(a.rule, b.rule);
    });
    fs.forEach(function (f) { delete f._order; });
    return fs;
  };

  // ------------------------------------------------------------ suppressions
  function parseDirectives(comments) {
    var directives = [], warnings = [];
    var re = /^[ \t\n\r\f]*a11yscope-(disable-next-line|disable-line|disable|enable)\b([\s\S]*?)[ \t\n\r\f]*$/;
    comments.forEach(function (c) {
      var m = re.exec(c.data);
      if (!m) return;
      var kind = m[1];
      var toks = m[2].replace(/,/g, ' ').split(/\s+/).filter(function (t) { return t; });
      // Python str.split() splits on any whitespace
      toks = pyStrip(m[2].replace(/,/g, ' ')).split(new RegExp(WS_CLASS + '+')).filter(function (t) { return t; });
      toks.forEach(function (t) {
        if (!Object.prototype.hasOwnProperty.call(RULES, t) && t !== 'all') {
          warnings.push('line ' + c.line + ": unknown rule id '" + t + "' in a11yscope-" + kind + ' comment');
        }
      });
      var ids = new Set(toks.filter(function (t) { return Object.prototype.hasOwnProperty.call(RULES, t); }));
      var allRules = toks.length === 0 || toks.indexOf('all') >= 0;
      directives.push({ kind: kind, rules: allRules ? null : ids, line: c.line });
    });
    return [directives, warnings];
  }

  function covers(rules, rule) { return rules === null || rules.has(rule); }

  function suppressedBy(f, directives) {
    var line = f.line, rule = f.rule;
    var disabledAll = false, disabled = new Set();
    for (var i = 0; i < directives.length; i++) {
      var d = directives[i];
      if (d.line > line) break;
      if (d.kind === 'disable') {
        if (d.rules === null) disabledAll = true;
        else d.rules.forEach(function (r) { disabled.add(r); });
      } else if (d.kind === 'enable') {
        if (d.rules === null) { disabledAll = false; disabled.clear(); }
        else if (disabledAll) {
          // re-enable only these rules: everything else stays off
          disabledAll = false;
          disabled = new Set(Object.keys(RULES).filter(function (r) { return !d.rules.has(r); }));
        } else d.rules.forEach(function (r) { disabled.delete(r); });
      }
    }
    if (disabledAll || disabled.has(rule)) return 'disable comment';
    for (var j = 0; j < directives.length; j++) {
      var e = directives[j];
      if (e.kind === 'disable-next-line' && e.line + 1 === line && covers(e.rules, rule)) return 'disable-next-line comment';
      if (e.kind === 'disable-line' && e.line === line && covers(e.rules, rule)) return 'disable-line comment';
    }
    return null;
  }

  function applySuppressions(findings, comments) {
    var pd = parseDirectives(comments);
    var directives = pd[0], warnings = pd[1];
    if (!directives.length) return [findings, [], warnings];
    var active = [], suppressed = [];
    findings.forEach(function (f) {
      var reason = suppressedBy(f, directives);
      if (reason === null) active.push(f);
      else { var g = Object.assign({}, f); g.suppressed_by = reason; suppressed.push(g); }
    });
    return [active, suppressed, warnings];
  }

  function checkSource(text, path, disabled) {
    if (path === undefined) path = '<stdin>';
    var doc = H.parseHtml(text);
    var findings = new Checker(doc).run();
    var s = applySuppressions(findings, doc.comments);
    var active = s[0], suppressed = s[1], warnings = s[2];
    if (disabled && disabled.length) {
      var kept = [];
      active.forEach(function (f) {
        if (disabled.indexOf(f.rule) >= 0) { var g = Object.assign({}, f); g.suppressed_by = '--disable option'; suppressed.push(g); }
        else kept.push(f);
      });
      active = kept;
      suppressed.sort(function (a, b) { return (a.line - b.line) || (a.column - b.column) || cmpStr(a.rule, b.rule); });
    }
    return { path: path, findings: active, suppressed: suppressed, warnings: warnings };
  }

  function checkHtml(text) { return checkSource(text).findings; }

  // ------------------------------------------------------------ results and reports
  function summarize(files) {
    var counts = { error: 0, warning: 0, info: 0 };
    var suppressed = 0;
    files.forEach(function (f) {
      f.findings.forEach(function (x) { counts[x.severity]++; });
      suppressed += f.suppressed.length;
    });
    counts.suppressed = suppressed;
    counts.files = files.length;
    return counts;
  }
  function gateHit(files, failOn) {
    if (failOn === 'none') return false;
    var limit = SEV_ORDER[failOn];
    return files.some(function (f) { return f.findings.some(function (x) { return SEV_ORDER[x.severity] <= limit; }); });
  }
  function buildResult(files, failOn) {
    return { tool: 'a11yscope', version: VERSION, fail_on: failOn, failed: gateHit(files, failOn), summary: summarize(files), files: files };
  }
  function summaryLine(s) {
    var files = s.files + ' file' + (s.files === 1 ? '' : 's');
    return s.error + ' error, ' + s.warning + ' warning, ' + s.info + ' info in ' + files + ' (' + s.suppressed + ' suppressed)';
  }
  function where(f) { return f.line + ':' + f.column; }
  function padStart(s, n) { while (s.length < n) s = ' ' + s; return s; }
  function padEnd(s, n) { while (s.length < n) s = s + ' '; return s; }
  // Python len() counts code points
  function cpLen(s) { return Array.from(s).length; }
  function padStartCp(s, n) { var k = cpLen(s); while (k < n) { s = ' ' + s; k++; } return s; }
  function padEndCp(s, n) { var k = cpLen(s); while (k < n) { s = s + ' '; k++; } return s; }

  function renderText(result) {
    var lines = [];
    result.files.forEach(function (f) {
      lines.push(f.path);
      var active = f.findings;
      if (!active.length) lines.push(f.suppressed.length ? '  No unsuppressed issues found.' : '  No issues found.');
      var width = 0;
      active.forEach(function (x) { width = Math.max(width, x.severity.length); });
      active.forEach(function (x) {
        lines.push('  ' + padStartCp(where(x), 8) + '  ' + padEnd(x.severity.toUpperCase(), width) + '  ' + x.rule + '  (WCAG ' + x.wcag + ' ' + x.level + ')');
        lines.push('  ' + '        ' + '  ' + padEnd('', width) + '  ' + x.message);
        lines.push('  ' + '        ' + '  ' + padEnd('', width) + '  Fix: ' + x.fix);
      });
      if (f.suppressed.length) {
        lines.push('  Suppressed:');
        f.suppressed.forEach(function (x) {
          lines.push('    ' + where(x) + '  ' + x.severity.toUpperCase() + '  ' + x.rule + '  (' + x.suppressed_by + ')');
        });
      }
      f.warnings.forEach(function (w) { lines.push('  warning: ' + w); });
      lines.push('');
    });
    lines.push('Summary: ' + summaryLine(result.summary));
    lines.push('Result: ' + (result.failed ? 'FAIL' : 'PASS') + ' (fail-on ' + result.fail_on + ')');
    return lines.join('\n') + '\n';
  }

  function pyJsonDumps(value, indent, level) {
    // json.dumps(value, indent=2, ensure_ascii=False)
    if (value === null || value === undefined) return 'null';
    if (typeof value === 'boolean') return value ? 'true' : 'false';
    if (typeof value === 'number') return String(value);
    if (typeof value === 'string') return JSON.stringify(value);
    var pad = '', padIn = '';
    for (var i = 0; i < indent * level; i++) pad += ' ';
    for (var j = 0; j < indent * (level + 1); j++) padIn += ' ';
    if (Array.isArray(value)) {
      if (!value.length) return '[]';
      return '[\n' + value.map(function (v) { return padIn + pyJsonDumps(v, indent, level + 1); }).join(',\n') + '\n' + pad + ']';
    }
    var keys = Object.keys(value);
    if (!keys.length) return '{}';
    return '{\n' + keys.map(function (k) { return padIn + JSON.stringify(k) + ': ' + pyJsonDumps(value[k], indent, level + 1); }).join(',\n') + '\n' + pad + '}';
  }
  function renderJson(result) { return pyJsonDumps(result, 2, 0) + '\n'; }

  var BT = '`';
  function md(text) { return String(text).replace(/\|/g, '\\|').replace(/\n/g, ' '); }
  function code(text) { return BT + md(text).replace(/`/g, "'") + BT; }

  function renderMarkdown(result) {
    var s = result.summary;
    var verdict = result.failed ? 'fail' : 'pass';
    var lines = ['## a11yscope: accessibility check (' + verdict + ')', '',
      '**' + s.error + ' error**, ' + s.warning + ' warning, ' + s.info + ' info in ' + s.files + ' ' + (s.files === 1 ? 'file' : 'files') + ', ' + s.suppressed + ' suppressed.', ''];
    result.files.forEach(function (f) {
      lines.push('### ' + code(f.path));
      lines.push('');
      if (f.findings.length) {
        lines.push('| Severity | Rule | WCAG | Line | Issue | Fix |');
        lines.push('| --- | --- | --- | --- | --- | --- |');
        f.findings.forEach(function (x) {
          lines.push('| ' + x.severity + ' | ' + code(x.rule) + ' | ' + x.wcag + ' ' + x.level + ' | ' + where(x) + ' | ' + md(x.message) + ' | ' + md(x.fix) + ' |');
        });
      } else lines.push('No unsuppressed issues found.');
      if (f.suppressed.length) { lines.push(''); lines.push('Suppressed: ' + f.suppressed.length); }
      f.warnings.forEach(function (w) { lines.push('- Warning: ' + md(w)); });
      lines.push('');
    });
    lines.push('Gate: ' + verdict + ' (fail-on ' + code(result.fail_on) + ').');
    return lines.join('\n') + '\n';
  }

  var SARIF_LEVEL = { error: 'error', warning: 'warning', info: 'note' };
  var REPO = 'https://github.com/shaikbasha1437/a11yscope';

  function renderSarif(result) {
    var rules = RULE_LIST.map(function (r) {
      return { id: r.id, shortDescription: { text: r.description }, helpUri: 'https://www.w3.org/WAI/WCAG22/Understanding/',
        defaultConfiguration: { level: SARIF_LEVEL[r.severity] },
        properties: { severity: r.severity, wcag: r.wcag, level: r.level, criterion: r.criterion } };
    });
    var index = {};
    RULE_LIST.forEach(function (r, i) { index[r.id] = i; });
    var results = [];
    result.files.forEach(function (f) {
      f.findings.forEach(function (x) {
        results.push({ ruleId: x.rule, ruleIndex: index[x.rule], level: SARIF_LEVEL[x.severity],
          message: { text: x.message + ' Fix: ' + x.fix },
          locations: [{ physicalLocation: { artifactLocation: { uri: f.path }, region: { startLine: x.line, startColumn: x.column } } }],
          properties: { severity: x.severity, wcag: x.wcag } });
      });
    });
    var doc = { $schema: 'https://json.schemastore.org/sarif-2.1.0.json', version: '2.1.0',
      runs: [{ tool: { driver: { name: 'a11yscope', version: VERSION, informationUri: REPO, rules: rules } }, results: results }] };
    return pyJsonDumps(doc, 2, 0) + '\n';
  }

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;');
  }

  function renderHtml(result) {
    var s = result.summary;
    var verdict = result.failed ? 'FAIL' : 'PASS';
    var out = ['<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
      '<meta name="viewport" content="width=device-width, initial-scale=1">', '<title>a11yscope accessibility report</title>', '<style>',
      'body{font-family:system-ui,sans-serif;margin:0;color:#1c1f26;background:#fff}',
      'main{max-width:1100px;margin:0 auto;padding:16px}',
      'table{border-collapse:collapse;width:100%;font-size:14px}',
      'th,td{border-bottom:1px solid #d0d4dc;padding:6px 8px;text-align:left;vertical-align:top}',
      'th{background:#f1f3f8}',
      '.error{color:#b00020;font-weight:600}.warning{color:#7a5200;font-weight:600}.info{color:#1a4fa0}',
      '.pass{color:#1a7f37}.fail{color:#b00020}',
      'code{background:#f1f3f8;padding:1px 4px;border-radius:4px}',
      '</style>', '</head>', '<body>', '<main>', '<h1>a11yscope accessibility report</h1>',
      '<p>' + s.error + ' error, ' + s.warning + ' warning, ' + s.info + ' info in ' + s.files + ' ' + (s.files === 1 ? 'file' : 'files') +
      ', ' + s.suppressed + ' suppressed. Result: <strong class="' + verdict.toLowerCase() + '">' + verdict + '</strong> (fail-on ' + esc(result.fail_on) + ').</p>'];
    result.files.forEach(function (f) {
      out.push('<h2><code>' + esc(f.path) + '</code></h2>');
      if (f.findings.length) {
        out.push('<table>');
        out.push('<thead><tr><th scope="col">Severity</th><th scope="col">Rule</th><th scope="col">WCAG</th><th scope="col">Line</th><th scope="col">Issue</th><th scope="col">Suggested fix</th></tr></thead>');
        out.push('<tbody>');
        f.findings.forEach(function (x) {
          out.push('<tr><td class="' + x.severity + '">' + x.severity + '</td><td><code>' + esc(x.rule) + '</code></td>' +
            '<td>' + x.wcag + ' ' + x.level + '</td><td>' + where(x) + '</td><td>' + esc(x.message) + '</td>' +
            '<td>' + esc(x.fix) + '</td></tr>');
        });
        out.push('</tbody>');
        out.push('</table>');
      } else out.push('<p>No unsuppressed issues found.</p>');
      if (f.suppressed.length) out.push('<p>Suppressed: ' + f.suppressed.length + '</p>');
      f.warnings.forEach(function (w) { out.push('<p>Warning: ' + esc(w) + '</p>'); });
    });
    out.push('<p>Generated by <a href="' + REPO + '">a11yscope</a> ' + esc(VERSION) + '.</p>');
    out.push('</main>');
    out.push('</body>');
    out.push('</html>');
    return out.join('\n') + '\n';
  }

  function render(result, fmt) {
    return { text: renderText, json: renderJson, markdown: renderMarkdown, sarif: renderSarif, html: renderHtml }[fmt](result);
  }

  var api = { VERSION: VERSION, checkHtml: checkHtml, checkSource: checkSource, buildResult: buildResult, render: render,
    parseHtml: H.parseHtml, RULES: RULE_LIST };
  if (isNode) module.exports = api;
  else root.A11YSCOPE = api;
})(this);
