/* JavaScript port of Python's html.parser.HTMLParser tokenizer (whole-input, feed + close)
   plus the a11yscope tree builder. Checked against Python by the parity tests. */
(function (root) {
  'use strict';
  var ENTITIES = (typeof module !== 'undefined' && module.exports) ? require('./entities.js') : root.A11YSCOPE_ENTITIES;

  // Python's \s for str patterns (Unicode whitespace), which differs from JavaScript's \s.
  var S = '\\t\\n\\x0b\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
  var WS_RE = new RegExp('[' + S + ']');

  function lower(s) {
    // Python str.lower(): U+0130 maps to 'i' + U+0307.
    return s.replace(/\u0130/g, 'i\u0307').toLowerCase();
  }
  function countNL(s, i, j) { var n = 0; for (var k = i; k < j; k++) if (s.charCodeAt(k) === 10) n++; return n; }
  function rindexNL(s, i, j) { for (var k = j - 1; k >= i; k--) if (s.charCodeAt(k) === 10) return k; return -1; }
  function isPySpace(ch) { return ch !== '' && WS_RE.test(ch); }
  function pyStrip(s) {
    var a = 0, b = s.length;
    while (a < b && isPySpace(s[a])) a++;
    while (b > a && isPySpace(s[b - 1])) b--;
    return s.slice(a, b);
  }
  // m[0] of a sticky match at i, or null
  function mAt(re, s, i) { re.lastIndex = i; var m = re.exec(s); return (m && m.index === i) ? m : null; }
  function sAt(re, s, i) { re.lastIndex = i; var m = re.exec(s); return m ? m.index : -1; }

  var starttagopen = new RegExp('<[a-zA-Z]', 'y');
  var endtagopen = new RegExp('</[a-zA-Z]', 'y');
  var endtagfind = new RegExp('</[' + S + ']*([a-zA-Z][-.a-zA-Z0-9:_]*)[' + S + ']*>', 'y');
  var commentclose = new RegExp('--[' + S + ']*>', 'g');
  var tagfind_tolerant = new RegExp('([a-zA-Z][^\\t\\n\\r\\f />\\x00]*)(?:[' + S + ']|/(?!>))*', 'y');
  var attrfind_tolerant = new RegExp(
    "((?<=['\"" + S + "/])[^" + S + "/>][^" + S + "/=>]*)([" + S + "]*=+[" + S + "]*" +
    "('[^']*'|\"[^\"]*\"|(?!['\"])[^>" + S + "]*))?(?:[" + S + "]|/(?!>))*", 'y');
  var locatestarttagend_tolerant = new RegExp(
    '<[a-zA-Z][^\\t\\n\\r\\f />\\x00]*' +
    '(?:[' + S + '/]*' +
      "(?<=['\"" + S + "/])[^" + S + "/>][^" + S + "/=>]*" +
      '(?:[' + S + ']*=+[' + S + ']*' +
        "(?:'[^']*'" +
          '|\"[^\"]*\"' +
          "|(?!['\"])[^>" + S + "]*" +
        ')' +
        '[' + S + ']*' +
      ')?(?:[' + S + ']|/(?!>))*' +
    ')*' +
    '[' + S + ']*', 'y');
  var attr_charref = /&(#[0-9]+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*)[;=]?/g;

  var INVALID_CHARREFS = {0x00:'\ufffd',0x0d:'\r',0x80:'\u20ac',0x81:'\x81',0x82:'\u201a',0x83:'\u0192',0x84:'\u201e',0x85:'\u2026',0x86:'\u2020',0x87:'\u2021',0x88:'\u02c6',0x89:'\u2030',0x8a:'\u0160',0x8b:'\u2039',0x8c:'\u0152',0x8d:'\x8d',0x8e:'\u017d',0x8f:'\x8f',0x90:'\x90',0x91:'\u2018',0x92:'\u2019',0x93:'\u201c',0x94:'\u201d',0x95:'\u2022',0x96:'\u2013',0x97:'\u2014',0x98:'\u02dc',0x99:'\u2122',0x9a:'\u0161',0x9b:'\u203a',0x9c:'\u0153',0x9d:'\x9d',0x9e:'\u017e',0x9f:'\u0178'};
  var INVALID_CODEPOINTS = {};
  (function () {
    var i;
    for (i = 0x1; i <= 0x8; i++) INVALID_CODEPOINTS[i] = 1;
    for (i = 0xe; i <= 0x1f; i++) INVALID_CODEPOINTS[i] = 1;
    for (i = 0x7f; i <= 0x9f; i++) INVALID_CODEPOINTS[i] = 1;
    for (i = 0xfdd0; i <= 0xfdef; i++) INVALID_CODEPOINTS[i] = 1;
    [0xb, 0xfffe, 0xffff, 0x1fffe, 0x1ffff, 0x2fffe, 0x2ffff, 0x3fffe, 0x3ffff, 0x4fffe, 0x4ffff,
     0x5fffe, 0x5ffff, 0x6fffe, 0x6ffff, 0x7fffe, 0x7ffff, 0x8fffe, 0x8ffff, 0x9fffe, 0x9ffff,
     0xafffe, 0xaffff, 0xbfffe, 0xbffff, 0xcfffe, 0xcffff, 0xdfffe, 0xdffff, 0xefffe, 0xeffff,
     0xffffe, 0xfffff, 0x10fffe, 0x10ffff].forEach(function (c) { INVALID_CODEPOINTS[c] = 1; });
  })();

  function unescape(s) {
    if (s.indexOf('&') < 0) return s;
    var re = /&(#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)/g;
    return s.replace(re, function (whole, ref) {
      if (ref[0] === '#') {
        var num;
        if (ref[1] === 'x' || ref[1] === 'X') num = parseInt(ref.slice(2).replace(/;+$/, ''), 16);
        else num = parseInt(ref.slice(1).replace(/;+$/, ''), 10);
        if (Object.prototype.hasOwnProperty.call(INVALID_CHARREFS, num)) return INVALID_CHARREFS[num];
        if ((num >= 0xD800 && num <= 0xDFFF) || num > 0x10FFFF) return '\uFFFD';
        if (INVALID_CODEPOINTS[num]) return '';
        return String.fromCodePoint(num);
      }
      if (Object.prototype.hasOwnProperty.call(ENTITIES, ref)) return ENTITIES[ref];
      for (var x = ref.length - 1; x > 1; x--) {
        var pre = ref.slice(0, x);
        if (Object.prototype.hasOwnProperty.call(ENTITIES, pre)) return ENTITIES[pre] + ref.slice(x);
      }
      return '&' + ref;
    });
  }

  function unescapeAttr(s) {
    return s.replace(attr_charref, function (ref) {
      if (ref.indexOf('&#') === 0) return unescape(ref);
      var key = ref.slice(1);
      if (ref[ref.length - 1] !== '=' && Object.prototype.hasOwnProperty.call(ENTITIES, key)) return unescape(ref);
      return ref;
    });
  }

  // Tokenizer: records events [kind, ...]
  function tokenize(src, events) {
    var rawdata = src;
    var lineno = 1, offset = 0;
    var cdata_elem = null;
    var cdataRe = null;
    function updatepos(i, j) {
      if (i >= j) return j;
      var nlines = countNL(rawdata, i, j);
      if (nlines) { lineno += nlines; offset = j - (rindexNL(rawdata, i, j) + 1); }
      else offset += j - i;
      return j;
    }
    function pos() { return [lineno, offset]; }
    function setCdata(elem) {
      cdata_elem = lower(elem);
      cdataRe = new RegExp('</[' + S + ']*' + cdata_elem + '[' + S + ']*>', 'gi');
    }

    function parse_comment(i) {
      var p = sAt(commentclose, rawdata, i + 4);
      if (p < 0) return -1;
      commentclose.lastIndex = p;
      var m = commentclose.exec(rawdata);
      events.push(['comment', rawdata.slice(i + 4, p), pos()]);
      return m.index + m[0].length;
    }
    function parse_bogus_comment(i) {
      var p = rawdata.indexOf('>', i + 2);
      if (p === -1) return -1;
      events.push(['comment', rawdata.slice(i + 2, p), pos()]);
      return p + 1;
    }
    function parse_marked_section(i) {
      var nameRe = new RegExp('[a-zA-Z][-_.a-zA-Z0-9]*[' + S + ']*', 'y');
      var m = mAt(nameRe, rawdata, i + 3);
      var n = rawdata.length;
      var sectName, j;
      if (m) {
        var g = m[0];
        sectName = pyStrip(g).toLowerCase ? lower(pyStrip(g)) : g;
        if (i + 3 + g.length === n) { sectName = null; j = -1; }
        else j = m.index + g.length;
      } else if (i + 3 === n) { sectName = null; j = -1; }
      else throw new Error('expected name token');
      if (j < 0) return -1;
      var match;
      if (['temp', 'cdata', 'ignore', 'include', 'rcdata'].indexOf(sectName) >= 0) {
        var re1 = new RegExp('\\][' + S + ']*\\][' + S + ']*>', 'g');
        var p = sAt(re1, rawdata, i + 3);
        match = p < 0 ? null : [p, p + (function () { re1.lastIndex = p; return re1.exec(rawdata)[0].length; })()];
      } else if (['if', 'else', 'endif'].indexOf(sectName) >= 0) {
        var re2 = new RegExp('\\][' + S + ']*>', 'g');
        var q = sAt(re2, rawdata, i + 3);
        match = q < 0 ? null : [q, q + (function () { re2.lastIndex = q; return re2.exec(rawdata)[0].length; })()];
      } else {
        return null; // AssertionError in Python: fall back to treating as text
      }
      if (!match) return -1;
      return match[1];
    }
    function parse_html_declaration(i) {
      if (rawdata.slice(i, i + 4) === '<!--') return parse_comment(i);
      if (rawdata.slice(i, i + 9) === '<![CDATA[') return parse_marked_section(i);
      if (lower(rawdata.slice(i, i + 9)) === '<!doctype') {
        var gt = rawdata.indexOf('>', i + 9);
        if (gt === -1) return -1;
        return gt + 1;
      }
      return parse_bogus_comment(i);
    }
    function parse_pi(i) {
      var j = rawdata.indexOf('>', i + 2);
      if (j < 0) return -1;
      return j + 1;
    }
    function check_for_whole_start_tag(i) {
      var m = mAt(locatestarttagend_tolerant, rawdata, i);
      if (m) {
        var j = i + m[0].length;
        var next = rawdata.slice(j, j + 1);
        if (next === '>') return j + 1;
        if (next === '/') {
          if (rawdata.startsWith('/>', j)) return j + 2;
          if (rawdata.startsWith('/', j)) return -1;
          if (j > i) return j;
          return i + 1;
        }
        if (next === '') return -1;
        if ('abcdefghijklmnopqrstuvwxyz=/ABCDEFGHIJKLMNOPQRSTUVWXYZ'.indexOf(next) >= 0) return -1;
        if (j > i) return j;
        return i + 1;
      }
      throw new Error('we should not get here!');
    }
    function parse_starttag(i) {
      var endpos = check_for_whole_start_tag(i);
      if (endpos < 0) return endpos;
      var attrs = [];
      var match = mAt(tagfind_tolerant, rawdata, i + 1);
      var k = i + 1 + match[0].length;
      var tag = lower(match[1]);
      while (k < endpos) {
        var m = mAt(attrfind_tolerant, rawdata, k);
        if (!m) break;
        var attrname = m[1], rest = m[2], attrvalue = m[3];
        if (!rest) attrvalue = null;
        else if ((attrvalue[0] === "'" && attrvalue[attrvalue.length - 1] === "'") ||
                 (attrvalue[0] === '"' && attrvalue[attrvalue.length - 1] === '"')) attrvalue = attrvalue.slice(1, -1);
        if (attrvalue) attrvalue = unescapeAttr(attrvalue);
        attrs.push([lower(attrname), attrvalue === undefined ? null : attrvalue]);
        k += m[0].length;
      }
      var end = pyStrip(rawdata.slice(k, endpos));
      if (end !== '>' && end !== '/>') {
        events.push(['data', rawdata.slice(i, endpos), pos()]);
        return endpos;
      }
      if (end.slice(-2) === '/>') {
        events.push(['startendtag', tag, attrs, pos()]);
      } else {
        events.push(['starttag', tag, attrs, pos()]);
        if (tag === 'script' || tag === 'style') setCdata(tag);
      }
      return endpos;
    }
    function parse_endtag(i) {
      var n = rawdata.length;
      if (i + 2 >= n && i + 2 === n) {
        // end of input right after '</': handled by caller when incomplete; with close() '<' is data
      }
      var gt = rawdata.indexOf('>', i + 1);
      if (gt < 0) return -1;
      var gtpos = gt + 1;
      var m = mAt(endtagfind, rawdata, i);
      if (!m) {
        if (cdata_elem !== null) {
          events.push(['data', rawdata.slice(i, gtpos), pos()]);
          return gtpos;
        }
        var namematch = mAt(tagfind_tolerant, rawdata, i + 2);
        if (!namematch) {
          if (rawdata.slice(i, i + 3) === '</>') return i + 3;
          return parse_bogus_comment(i);
        }
        var tagname = lower(namematch[1]);
        var g2 = rawdata.indexOf('>', i + 2 + namematch[0].length);
        events.push(['endtag', tagname, pos()]);
        return g2 + 1;
      }
      var elem = lower(m[1]);
      if (cdata_elem !== null) {
        if (elem !== cdata_elem) {
          events.push(['data', rawdata.slice(i, gtpos), pos()]);
          return gtpos;
        }
        events.push(['endtag', elem, pos()]);
        cdata_elem = null;
        return gtpos;
      }
      events.push(['endtag', elem, pos()]);
      return gtpos;
    }

    var n = rawdata.length;
    var i = 0;
    while (i < n) {
      var end = 1; // whole input then close: behave like close() for the tail
      var j;
      if (!cdata_elem) {
        j = rawdata.indexOf('<', i);
        if (j < 0) j = n;
      } else {
        var mm = sAt(cdataRe, rawdata, i);
        if (mm >= 0) j = mm;
        else break;
      }
      if (i < j) events.push(['data', cdata_elem ? rawdata.slice(i, j) : unescape(rawdata.slice(i, j)), pos()]);
      i = updatepos(i, j);
      if (i === n) break;
      var k;
      if (rawdata[i] === '<') {
        if (mAt(starttagopen, rawdata, i)) k = parse_starttag(i);
        else if (rawdata.startsWith('</', i)) k = parse_endtag(i);
        else if (rawdata.startsWith('<!--', i)) k = parse_comment(i);
        else if (rawdata.startsWith('<?', i)) k = parse_pi(i);
        else if (rawdata.startsWith('<!', i)) k = parse_html_declaration(i);
        else {
          events.push(['data', '<', pos()]);
          k = i + 1;
        }
        if (k === null) {
          // Python raises AssertionError on odd input; treat the '<' as text
          events.push(['data', '<', pos()]);
          k = i + 1;
        }
        if (k < 0) {
          if (mAt(starttagopen, rawdata, i)) { /* pass */ }
          else if (rawdata.startsWith('</', i)) {
            if (i + 2 === n) events.push(['data', '</', pos()]);
            else if (mAt(endtagopen, rawdata, i)) { /* pass */ }
            else events.push(['comment', rawdata.slice(i + 2), pos()]);
          }
          else if (rawdata.startsWith('<!--', i)) {
            var jj = n;
            var suffixes = ['--!', '--', '-'];
            for (var si = 0; si < suffixes.length; si++) {
              var suf = suffixes[si];
              if (rawdata.slice(i + 4).slice(-suf.length) === suf && rawdata.length - suf.length >= i + 4) { jj -= suf.length; break; }
            }
            events.push(['comment', rawdata.slice(i + 4, jj), pos()]);
          }
          else if (rawdata.startsWith('<![CDATA[', i)) { /* unknown decl */ }
          else if (lower(rawdata.slice(i, i + 9)) === '<!doctype') { /* decl */ }
          else if (rawdata.startsWith('<!', i)) events.push(['comment', rawdata.slice(i + 2), pos()]);
          else if (rawdata.startsWith('<?', i)) { /* pi */ }
          k = n;
        }
        i = updatepos(i, k);
      } else {
        break;
      }
    }
    if (i < n) {
      if (!cdata_elem) events.push(['data', unescape(rawdata.slice(i, n)), pos()]);
      else events.push(['data', rawdata.slice(i, n), pos()]);
    }
  }

  // ---------------------------------------------------------------- tree
  var VOID = 'area base br col embed hr img input link meta param source track wbr'.split(' ');
  var CLOSE_SAME = {
    li: [['li'], ['ul', 'ol', 'menu']],
    dt: [['dt', 'dd'], ['dl']],
    dd: [['dt', 'dd'], ['dl']],
    option: [['option'], ['select', 'datalist', 'optgroup']],
    tr: [['tr'], ['table', 'thead', 'tbody', 'tfoot']],
    td: [['td', 'th'], ['tr', 'table']],
    th: [['td', 'th'], ['tr', 'table']],
    thead: [['thead', 'tbody', 'tfoot'], ['table']],
    tbody: [['thead', 'tbody', 'tfoot'], ['table']],
    tfoot: [['thead', 'tbody', 'tfoot'], ['table']]
  };
  var P_CLOSERS = 'address article aside blockquote details dialog div dl fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr main menu nav ol p pre section table ul'.split(' ');
  var P_BOUNDARY = 'button td th applet caption html marquee object template a'.split(' ');

  function Node(kind, tag, line, col) {
    this.kind = kind; this.tag = tag || ''; this.attrs = {}; this.children = [];
    this.parent = null; this.line = line === undefined ? 1 : line; this.col = col || 0;
    this.data = ''; this.order = 0;
  }
  Node.prototype.has = function (name) { return Object.prototype.hasOwnProperty.call(this.attrs, name); };
  Node.prototype.get = function (name) {
    if (!this.has(name)) return null;
    var v = this.attrs[name];
    return v === null ? '' : v;
  };
  Node.prototype.ancestors = function () {
    var out = [], node = this.parent;
    while (node !== null && node.kind === 'element') { out.push(node); node = node.parent; }
    return out;
  };
  Node.prototype.walk = function () {
    var out = [];
    (function rec(n) {
      if (n.kind === 'element') out.push(n);
      for (var i = 0; i < n.children.length; i++) rec(n.children[i]);
    })(this);
    return out;
  };

  function parseHtml(text) {
    var events = [];
    tokenize(text, events);
    var root = new Node('root');
    var stack = [root];
    var comments = [], elements = [], counter = 0;

    function append(node, parent) { node.parent = parent; parent.children.push(node); }
    function closeUntil(targets, boundaries) {
      for (var depth = stack.length - 1; depth > 0; depth--) {
        var tag = stack[depth].tag;
        if (targets.indexOf(tag) >= 0) { stack.length = depth; return; }
        if (boundaries.indexOf(tag) >= 0 && targets.indexOf(tag) < 0) return;
      }
    }
    function closeImplied(tag) {
      if (Object.prototype.hasOwnProperty.call(CLOSE_SAME, tag)) {
        closeUntil(CLOSE_SAME[tag][0].slice(), CLOSE_SAME[tag][1]);
      }
      if (P_CLOSERS.indexOf(tag) >= 0) closeUntil(['p'], P_BOUNDARY);
    }
    function newElement(tag, attrs, p) {
      closeImplied(tag);
      var node = new Node('element', tag, p[0], p[1]);
      for (var a = 0; a < attrs.length; a++) {
        if (!node.has(attrs[a][0])) node.attrs[attrs[a][0]] = attrs[a][1];
      }
      counter++;
      node.order = counter;
      append(node, stack[stack.length - 1]);
      elements.push(node);
      return node;
    }
    for (var e = 0; e < events.length; e++) {
      var ev = events[e];
      if (ev[0] === 'starttag') {
        var nd = newElement(ev[1], ev[2], ev[3]);
        if (VOID.indexOf(ev[1]) < 0) stack.push(nd);
      } else if (ev[0] === 'startendtag') {
        newElement(ev[1], ev[2], ev[3]);
      } else if (ev[0] === 'endtag') {
        if (VOID.indexOf(ev[1]) >= 0) continue;
        for (var d = stack.length - 1; d > 0; d--) {
          if (stack[d].tag === ev[1]) { stack.length = d; break; }
        }
      } else if (ev[0] === 'data') {
        var t = new Node('text', '', ev[2][0], ev[2][1]);
        t.data = ev[1];
        append(t, stack[stack.length - 1]);
      } else if (ev[0] === 'comment') {
        var c = new Node('comment', '', ev[2][0], ev[2][1]);
        c.data = ev[1];
        append(c, stack[stack.length - 1]);
        comments.push(c);
      }
    }
    return { root: root, comments: comments, elements: elements, events: events };
  }

  var api = { parseHtml: parseHtml, tokenize: function (t) { var ev = []; tokenize(t, ev); return ev; }, unescape: unescape, Node: Node };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.A11YSCOPE_HTML = api;
})(this);
