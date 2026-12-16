/* JavaScript port of a11yscope/css.py: CSS colours, contrast maths, stylesheets and selectors. */
(function (root) {
  'use strict';
  var NAMED_COLORS = {
    aliceblue:'f0f8ff',antiquewhite:'faebd7',aqua:'00ffff',aquamarine:'7fffd4',azure:'f0ffff',beige:'f5f5dc',bisque:'ffe4c4',black:'000000',
    blanchedalmond:'ffebcd',blue:'0000ff',blueviolet:'8a2be2',brown:'a52a2a',burlywood:'deb887',cadetblue:'5f9ea0',chartreuse:'7fff00',chocolate:'d2691e',
    coral:'ff7f50',cornflowerblue:'6495ed',cornsilk:'fff8dc',crimson:'dc143c',cyan:'00ffff',darkblue:'00008b',darkcyan:'008b8b',darkgoldenrod:'b8860b',
    darkgray:'a9a9a9',darkgreen:'006400',darkgrey:'a9a9a9',darkkhaki:'bdb76b',darkmagenta:'8b008b',darkolivegreen:'556b2f',darkorange:'ff8c00',
    darkorchid:'9932cc',darkred:'8b0000',darksalmon:'e9967a',darkseagreen:'8fbc8f',darkslateblue:'483d8b',darkslategray:'2f4f4f',darkslategrey:'2f4f4f',
    darkturquoise:'00ced1',darkviolet:'9400d3',deeppink:'ff1493',deepskyblue:'00bfff',dimgray:'696969',dimgrey:'696969',dodgerblue:'1e90ff',
    firebrick:'b22222',floralwhite:'fffaf0',forestgreen:'228b22',fuchsia:'ff00ff',gainsboro:'dcdcdc',ghostwhite:'f8f8ff',gold:'ffd700',goldenrod:'daa520',
    gray:'808080',green:'008000',greenyellow:'adff2f',grey:'808080',honeydew:'f0fff0',hotpink:'ff69b4',indianred:'cd5c5c',indigo:'4b0082',
    ivory:'fffff0',khaki:'f0e68c',lavender:'e6e6fa',lavenderblush:'fff0f5',lawngreen:'7cfc00',lemonchiffon:'fffacd',lightblue:'add8e6',lightcoral:'f08080',
    lightcyan:'e0ffff',lightgoldenrodyellow:'fafad2',lightgray:'d3d3d3',lightgreen:'90ee90',lightgrey:'d3d3d3',lightpink:'ffb6c1',lightsalmon:'ffa07a',
    lightseagreen:'20b2aa',lightskyblue:'87cefa',lightslategray:'778899',lightslategrey:'778899',lightsteelblue:'b0c4de',lightyellow:'ffffe0',
    lime:'00ff00',limegreen:'32cd32',linen:'faf0e6',magenta:'ff00ff',maroon:'800000',mediumaquamarine:'66cdaa',mediumblue:'0000cd',
    mediumorchid:'ba55d3',mediumpurple:'9370db',mediumseagreen:'3cb371',mediumslateblue:'7b68ee',mediumspringgreen:'00fa9a',mediumturquoise:'48d1cc',
    mediumvioletred:'c71585',midnightblue:'191970',mintcream:'f5fffa',mistyrose:'ffe4e1',moccasin:'ffe4b5',navajowhite:'ffdead',navy:'000080',
    oldlace:'fdf5e6',olive:'808000',olivedrab:'6b8e23',orange:'ffa500',orangered:'ff4500',orchid:'da70d6',palegoldenrod:'eee8aa',palegreen:'98fb98',
    paleturquoise:'afeeee',palevioletred:'db7093',papayawhip:'ffefd5',peachpuff:'ffdab9',peru:'cd853f',pink:'ffc0cb',plum:'dda0dd',
    powderblue:'b0e0e6',purple:'800080',rebeccapurple:'663399',red:'ff0000',rosybrown:'bc8f8f',royalblue:'4169e1',saddlebrown:'8b4513',salmon:'fa8072',
    sandybrown:'f4a460',seagreen:'2e8b57',seashell:'fff5ee',sienna:'a0522d',silver:'c0c0c0',skyblue:'87ceeb',slateblue:'6a5acd',slategray:'708090',
    slategrey:'708090',snow:'fffafa',springgreen:'00ff7f',steelblue:'4682b4',tan:'d2b48c',teal:'008080',thistle:'d8bfd8',tomato:'ff6347',
    turquoise:'40e0d0',violet:'ee82ee',wheat:'f5deb3',white:'ffffff',whitesmoke:'f5f5f5',yellow:'ffff00',yellowgreen:'9acd32'
  };
  var TRANSPARENT = [0.0, 0.0, 0.0, 0.0];
  var WS = ' \t\n\r\f';
  var S = '\\t\\n\\x0b\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
  var W = '[\\p{L}\\p{Nl}\\p{Nd}\\p{Mn}\\p{Mc}\\p{Pc}-]'; // Python \w for str (approx.)

  function stripWs(s) {
    var a = 0, b = s.length;
    while (a < b && WS.indexOf(s[a]) >= 0) a++;
    while (b > a && WS.indexOf(s[b - 1]) >= 0) b--;
    return s.slice(a, b);
  }
  function lower(s) { return s.replace(/\u0130/g, 'i\u0307').toLowerCase(); }
  function isPySpace(ch) { return ch !== '' && new RegExp('[' + S + ']').test(ch); }
  function pyStrip(s) {
    var a = 0, b = s.length;
    while (a < b && isPySpace(s[a])) a++;
    while (b > a && isPySpace(s[b - 1])) b--;
    return s.slice(a, b);
  }
  function splitPyWs(s) {
    // re.split(r"[...WS...]+" ...) without leading/trailing empties issues handled by caller
    return s.split(new RegExp('[' + S + ']+'));
  }

  function num(tok) {
    tok = stripWs(tok);
    var pct = tok.endsWith('%');
    if (pct) tok = tok.slice(0, -1);
    if (!/^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)$/.test(tok)) return null;
    var v = parseFloat(tok);
    return pct ? v / 100.0 : v;
  }
  function clamp(v, lo, hi) { return v < lo ? lo : v > hi ? hi : v; }
  function hexColor(h) {
    return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
  }

  function parseColor(value) {
    var v = lower(stripWs(value));
    if (v === 'transparent') return TRANSPARENT.slice();
    if (v === 'currentcolor') return 'currentcolor';
    if (Object.prototype.hasOwnProperty.call(NAMED_COLORS, v)) {
      var c = hexColor(NAMED_COLORS[v]);
      return [c[0], c[1], c[2], 1.0];
    }
    var m = /^#([0-9a-f]+)$/.exec(v);
    if (m) {
      var h = m[1];
      if (h.length === 3 || h.length === 4) h = h.split('').map(function (x) { return x + x; }).join('');
      if (h.length !== 6 && h.length !== 8) return null;
      var a = h.length === 8 ? parseInt(h.slice(6, 8), 16) / 255.0 : 1.0;
      var rgb = hexColor(h);
      return [rgb[0], rgb[1], rgb[2], a];
    }
    m = /^(rgba?)\(([\s\S]*)\)$/.exec(v);
    if (m) {
      var body = m[2].replace(/\//g, ' ').replace(/,/g, ' ');
      var parts = splitPyWs(stripWs(body)).filter(function (p) { return p; });
      if (parts.length !== 3 && parts.length !== 4) return null;
      var comps = [];
      for (var i = 0; i < 3; i++) {
        var nn = num(parts[i]);
        if (nn === null) return null;
        comps.push(clamp(parts[i].endsWith('%') ? nn * 255.0 : nn, 0.0, 255.0));
      }
      var al = 1.0;
      if (parts.length === 4) {
        var na = num(parts[3]);
        if (na === null) return null;
        al = clamp(na, 0.0, 1.0);
      }
      return [comps[0], comps[1], comps[2], al];
    }
    m = /^(hsla?)\(([\s\S]*)\)$/.exec(v);
    if (m) {
      var body2 = m[2].replace(/\//g, ' ').replace(/,/g, ' ');
      var ps = splitPyWs(stripWs(body2)).filter(function (p) { return p; });
      if (ps.length !== 3 && ps.length !== 4) return null;
      var hue = ps[0];
      var unit = '';
      var units = ['deg', 'grad', 'rad', 'turn'];
      for (var u = 0; u < units.length; u++) {
        if (hue.endsWith(units[u])) { unit = units[u]; hue = hue.slice(0, -units[u].length); break; }
      }
      var hh = num(hue);
      var ss = ps[1].endsWith('%') ? num(ps[1]) : null;
      var ll = ps[2].endsWith('%') ? num(ps[2]) : null;
      if (hh === null || ss === null || ll === null) return null;
      if (unit === 'grad') hh = hh * 0.9;
      else if (unit === 'rad') hh = hh * 180.0 / Math.PI;
      else if (unit === 'turn') hh = hh * 360.0;
      var ah = 1.0;
      if (ps.length === 4) {
        var nh = num(ps[3]);
        if (nh === null) return null;
        ah = clamp(nh, 0.0, 1.0);
      }
      var o = hslToRgb(hh, clamp(ss, 0.0, 1.0), clamp(ll, 0.0, 1.0));
      return [o[0], o[1], o[2], ah];
    }
    return null;
  }

  function fmod(a, b) { return a - b * Math.trunc(a / b); }

  function hslToRgb(h, s, li) {
    h = fmod(h, 360.0);
    if (h < 0) h += 360.0;
    var c = (1 - Math.abs(2 * li - 1)) * s;
    var hp = h / 60.0;
    var x = c * (1 - Math.abs(fmod(hp, 2.0) - 1));
    var rp, gp, bp;
    if (hp < 1) { rp = c; gp = x; bp = 0.0; }
    else if (hp < 2) { rp = x; gp = c; bp = 0.0; }
    else if (hp < 3) { rp = 0.0; gp = c; bp = x; }
    else if (hp < 4) { rp = 0.0; gp = x; bp = c; }
    else if (hp < 5) { rp = x; gp = 0.0; bp = c; }
    else { rp = c; gp = 0.0; bp = x; }
    var m = li - c / 2;
    return [(rp + m) * 255.0, (gp + m) * 255.0, (bp + m) * 255.0];
  }

  function relativeLuminance(rgb) {
    function lin(c) { c = c / 255.0; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }
    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2]);
  }
  function contrastRatio(fg, bg) {
    var l1 = relativeLuminance(fg), l2 = relativeLuminance(bg);
    var lighter = l1 >= l2 ? l1 : l2, darker = l1 >= l2 ? l2 : l1;
    return (lighter + 0.05) / (darker + 0.05);
  }
  function composite(top, bottom) {
    var a = top[3];
    return [top[0] * a + bottom[0] * (1 - a), top[1] * a + bottom[1] * (1 - a), top[2] * a + bottom[2] * (1 - a), 1.0];
  }

  function splitDeclarations(body) {
    var out = [], parts = [], depth = 0, quote = '', cur = '';
    for (var k = 0; k < body.length; k++) {
      var ch = body[k];
      if (quote) { cur += ch; if (ch === quote) quote = ''; continue; }
      if (ch === '"' || ch === "'") { quote = ch; cur += ch; }
      else if (ch === '(') { depth++; cur += ch; }
      else if (ch === ')') { depth = Math.max(0, depth - 1); cur += ch; }
      else if (ch === ';' && depth === 0) { parts.push(cur); cur = ''; }
      else cur += ch;
    }
    parts.push(cur);
    for (var p = 0; p < parts.length; p++) {
      var part = parts[p];
      var ci = part.indexOf(':');
      if (ci < 0) continue;
      var prop = lower(stripWs(part.slice(0, ci)));
      var value = stripWs(part.slice(ci + 1));
      var important = false;
      var m = /![ \t\n\r\f]*important[ \t\n\r\f]*$/i.exec(value);
      if (m) { important = true; value = stripWs(value.slice(0, m.index)); }
      if (prop && value) out.push([prop, value, important]);
    }
    return out;
  }

  function parseStylesheet(css) {
    css = css.replace(/\/\*[\s\S]*?\*\//g, '');
    var rules = [], skipped = false;
    function parseBlock(s, allowMedia) {
      var i = 0, n = s.length;
      while (i < n) {
        var brace = s.indexOf('{', i);
        if (brace < 0) return;
        var prelude = stripWs(s.slice(i, brace));
        var depth = 1, j = brace + 1;
        while (j < n && depth) {
          if (s[j] === '{') depth++;
          else if (s[j] === '}') depth--;
          j++;
        }
        var body = depth === 0 ? s.slice(brace + 1, j - 1) : s.slice(brace + 1);
        if (prelude.startsWith('@')) {
          var m = /^@media\b([\s\S]*)/i.exec(prelude);
          if (m && allowMedia) {
            var cond = lower(stripWs(m[1]));
            if (cond === '' ||
                /^(?:only\s+)?(?:screen|all)(?:\s+and\s+\((?:min|max)-width\s*:[^)]*\))*$/.test(cond) ||
                /^\((?:min|max)-width\s*:[^)]*\)(?:\s+and\s+\((?:min|max)-width\s*:[^)]*\))*$/.test(cond)) {
              parseBlock(body, false);
            } else skipped = true;
          } else skipped = true;
        } else if (prelude) {
          rules.push([prelude, splitDeclarations(body)]);
        }
        i = j;
      }
    }
    parseBlock(css, true);
    return [rules, skipped];
  }

  var COMPOUND = new RegExp('^(\\*|[a-zA-Z]' + W + '*)?((?:[.#]' + W + '+|\\[[^\\]]*\\])*)$', 'u');

  function findAll(re, s) { var out = [], m; re.lastIndex = 0; while ((m = re.exec(s)) !== null) { out.push(m); if (m[0] === '') re.lastIndex++; } return out; }

  function parseSelector(sel) {
    sel = stripWs(sel);
    if (!sel || [':', '+', '~', '|'].some(function (c) { return sel.indexOf(c) >= 0; })) return null;
    var sepRe = new RegExp('([' + S + ']*>[' + S + ']*|[' + S + ']+)', 'g');
    var tokens = [], last = 0, mm;
    while ((mm = sepRe.exec(sel)) !== null) {
      tokens.push(sel.slice(last, mm.index));
      tokens.push(mm[0]);
      last = mm.index + mm[0].length;
      if (mm[0] === '') sepRe.lastIndex++;
    }
    tokens.push(sel.slice(last));
    var parts = [], combinator = ' ', expectCompound = true;
    var wsOnly = new RegExp('^[' + S + ']*$'), wsPlus = new RegExp('^[' + S + ']+$');
    for (var t = 0; t < tokens.length; t++) {
      var tok = tokens[t];
      if (tok === '') continue;
      if (!expectCompound) {
        if (tok.indexOf('>') >= 0) combinator = '>';
        else if (wsPlus.test(tok)) combinator = ' ';
        else return null;
        expectCompound = true;
        continue;
      }
      if (wsOnly.test(tok) || tok.indexOf('>') >= 0) return null;
      var m = COMPOUND.exec(tok);
      if (!m) return null;
      var tag = m[1];
      var rest = m[2] || '';
      var outside = rest.replace(/\[[^\]]*\]/g, '');
      var classes = findAll(new RegExp('\\.(' + W + '+)', 'gu'), outside).map(function (x) { return x[1]; });
      var ids = findAll(new RegExp('#(' + W + '+)', 'gu'), outside).map(function (x) { return x[1]; });
      var attrs = [];
      var attrList = findAll(/\[([^\]]*)\]/g, rest);
      for (var ai = 0; ai < attrList.length; ai++) {
        var a = attrList[ai][1];
        var am = new RegExp('^[' + S + ']*(' + W + '+)[' + S + ']*(?:([~|^$*]?=)[' + S + ']*(?:"([^"]*)"|\'([^\']*)\'|([^' + S + ']*))[' + S + ']*(i)?)?[' + S + ']*$', 'u').exec(a);
        if (!am || am[6]) return null;
        var val = null;
        if (am[2]) val = am[3] !== undefined ? am[3] : (am[4] !== undefined ? am[4] : (am[5] || ''));
        attrs.push([lower(am[1]), am[2] === undefined ? null : am[2], val]);
      }
      parts.push([combinator, {
        tag: (tag === undefined || tag === '*') ? null : lower(tag),
        classes: classes, ids: ids, attrs: attrs
      }]);
      expectCompound = false;
    }
    if (expectCompound || !parts.length) return null;
    return parts;
  }

  function classes(node) {
    return splitPyWs(node.get('class') || '').filter(function (c) { return c; });
  }

  function matchCompound(node, comp) {
    if (comp.tag !== null && node.tag !== comp.tag) return false;
    if (comp.ids.length) {
      var nid = node.get('id');
      for (var i = 0; i < comp.ids.length; i++) if (nid !== comp.ids[i]) return false;
    }
    if (comp.classes.length) {
      var cls = classes(node);
      for (var c = 0; c < comp.classes.length; c++) if (cls.indexOf(comp.classes[c]) < 0) return false;
    }
    for (var k = 0; k < comp.attrs.length; k++) {
      var name = comp.attrs[k][0], op = comp.attrs[k][1], val = comp.attrs[k][2];
      if (!node.has(name)) return false;
      if (op === null) continue;
      var actual = node.get(name) || '';
      if (op === '=') { if (actual !== val) return false; }
      else if (op === '~=') { if (!val || splitPyWs(actual).indexOf(val) < 0) return false; }
      else if (op === '^=') { if (!val || !actual.startsWith(val)) return false; }
      else if (op === '$=') { if (!val || !actual.endsWith(val)) return false; }
      else if (op === '*=') { if (!val || actual.indexOf(val) < 0) return false; }
      else if (op === '|=') { if (actual !== val && !actual.startsWith(val + '-')) return false; }
    }
    return true;
  }

  function matches(node, parts) {
    var idx = parts.length - 1;
    if (!matchCompound(node, parts[idx][1])) return false;
    var current = node;
    while (idx > 0) {
      var combinator = parts[idx][0];
      var target = parts[idx - 1][1];
      if (combinator === '>') {
        var parent = current.parent;
        if (parent === null || parent.kind !== 'element' || !matchCompound(parent, target)) return false;
        current = parent;
      } else {
        var found = null;
        var ancs = current.ancestors();
        for (var a = 0; a < ancs.length; a++) if (matchCompound(ancs[a], target)) { found = ancs[a]; break; }
        if (found === null) return false;
        current = found;
      }
      idx--;
    }
    return true;
  }

  function specificity(parts) {
    var a = 0, b = 0, c = 0;
    for (var i = 0; i < parts.length; i++) {
      var comp = parts[i][1];
      a += comp.ids.length;
      b += comp.classes.length + comp.attrs.length;
      c += comp.tag ? 1 : 0;
    }
    return [a, b, c];
  }

  var api = { NAMED_COLORS: NAMED_COLORS, parseColor: parseColor, contrastRatio: contrastRatio, composite: composite,
    splitDeclarations: splitDeclarations, parseStylesheet: parseStylesheet, parseSelector: parseSelector,
    matches: matches, specificity: specificity, stripWs: stripWs, pyStrip: pyStrip, lower: lower, splitPyWs: splitPyWs, S: S };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.A11YSCOPE_CSS = api;
})(this);
