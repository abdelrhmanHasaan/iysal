/* Iysal · index.html
   Everything on this page is rendered from assets/site/data.js, which
   scripts/build_site_data.py writes out of results/*.jsonl. No numbers live here. */
(function () {
  'use strict';

  var D = window.IYSAL;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  if (!D) return;

  /* ── helpers ─────────────────────────────────────────────────────── */
  var AR = /[\u0600-\u06FF\u0750-\u077F]/;

  function node(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function isAr(s) { return AR.test(String(s || '')); }
  function money(v) {
    if (v == null || v === '') return null;
    return Number(v).toFixed(2);
  }
  function pct(x) { return (x * 100).toFixed(1) + '%'; }
  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function mdInline(s) {
    return esc(s).replace(/`([^`]+)`/g, '<code>$1</code>');
  }
  function arSpan(text, cls) {
    var n = node('span', cls || '');
    n.textContent = text;
    n.dir = 'auto';
    if (isAr(text)) n.lang = 'ar';
    return n;
  }

  var FIELDS = [
    { k: 'merchant', en: 'Merchant', ar: 'التاجر', type: 'text' },
    { k: 'date', en: 'Date', ar: 'التاريخ', type: 'text' },
    { k: 'total', en: 'Total', ar: 'الإجمالي', type: 'money' },
    { k: 'vat', en: 'VAT', ar: 'ضريبة القيمة المضافة', type: 'money' },
    { k: 'items', en: 'Line items', ar: 'بنود الفاتورة', type: 'items' }
  ];

  var RUNS = {
    'tesseract/prep': {
      name: 'Tesseract', cond: 'prep',
      note: 'trim the page margin, scale the long side into 1400–2200 px, autocontrast'
    },
    'tesseract/native': {
      name: 'Tesseract', cond: 'native',
      note: 'the image exactly as the corpus stores it, no preprocessing'
    },
    'paddle/prep': {
      name: 'PaddleOCR', cond: 'prep',
      note: 'its own detector and recogniser, on the same preprocessed image'
    },
    'oracle/gold': {
      name: 'Oracle', cond: 'gold text',
      note: 'not an OCR engine: the same extractor run on the ground-truth text, so this is the parser’s own ceiling'
    }
  };

  function receiptById(id) {
    for (var i = 0; i < D.receipts.length; i++) if (D.receipts[i].id === id) return D.receipts[i];
    return null;
  }

  /* State of one field for one run: hit, partial, miss. */
  function fieldState(rec, run, k) {
    var s = rec.s[run][k];
    if (k === 'items') {
      if (s.f1 >= 0.9999) return 'hit';
      if (s.tp > 0) return 'partial';
      return 'miss';
    }
    if (s[0]) return 'hit';
    if (s[1]) return 'partial';
    return 'miss';
  }

  function runNote(key) {
    var t = D.totals[key], e = t.engine || {};
    var bits = [];
    if (e.engine === 'tesseract') {
      bits.push('Tesseract ' + String(e.version || '').replace('tesseract ', ''));
      if (e.langs) bits.push(e.langs);
      if (e.psm) bits.push('psm ' + e.psm);
    } else if (e.engine === 'paddleocr') {
      bits.push('PaddleOCR ' + String(e.version || '').replace('paddleocr ', ''));
      if (e.rec_model) bits.push(e.rec_model);
    } else {
      bits.push('extractor on gold text');
    }
    bits.push(t.seconds_per_image + ' s / image');
    return bits.join(' · ');
  }

  /* ── theme ───────────────────────────────────────────────────────── */
  var themeBtn = $('#theme-btn');
  function applyTheme(t) {
    document.documentElement.dataset.theme = t;
    themeBtn.setAttribute('aria-label', t === 'light' ? 'Switch to dark theme' : 'Switch to light theme');
  }
  applyTheme(document.documentElement.dataset.theme || 'dark');
  themeBtn.addEventListener('click', function () {
    var next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    applyTheme(next);
    try { localStorage.setItem('iysal-theme', next); } catch (e) {}
  });

  /* ── nav: mark the section you are in ────────────────────────────── */
  var navLinks = $$('.nav a');
  var byId = {};
  navLinks.forEach(function (a) { byId[a.getAttribute('href').slice(1)] = a; });
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        var a = byId[en.target.id];
        if (!a) return;
        if (en.isIntersecting) {
          navLinks.forEach(function (x) { x.classList.remove('is-here'); });
          a.classList.add('is-here');
        }
      });
    }, { rootMargin: '-20% 0px -70% 0px' });
    $$('main section[id]').forEach(function (s) { io.observe(s); });
  }

  /* ── 01 · inspector ──────────────────────────────────────────────── */
  var insp = {
    rec: 0,
    run: 'tesseract/prep',
    zoom: false
  };

  var ZOOM = { 'page-mode-receipt': { scale: 2.4, x: '55.5%', y: '40%' } };

  var imgWrap = $('#img-wrap');
  var img = $('#rec-img');
  var zoomBtn = $('#zoom-btn');
  var imgNote = $('#img-note');
  var recId = $('#rec-id');
  var recMeta = $('#rec-meta');
  var runNoteEl = $('#run-note');
  var fieldList = $('#field-list');
  var ocrText = $('#ocr-text');
  var ocrLen = $('#ocr-len');
  var ocrBox = $('#ocr');

  function currentShowcase() { return D.showcase[insp.rec]; }

  function renderMedia() {
    var s = currentShowcase();
    var rec = receiptById(s.id);
    img.src = s.image;
    img.alt = 'Receipt ' + s.id + ', a ' + (rec.cat || '').replace(/_/g, ' ') +
      ' receipt rendered by the corpus.';
    recId.textContent = s.id;
    var bits = [
      (rec.cat || '').replace(/_/g, ' '),
      'mode ' + rec.mode,
      rec.digits === 'indic' ? 'Arabic-Indic digits' : 'Western digits',
      rec.style,
      rec.gov || ''
    ].filter(Boolean);
    recMeta.textContent = bits.join(' · ');

    var z = ZOOM[s.slug];
    zoomBtn.hidden = !z;
    imgWrap.style.setProperty('--zoom', z ? z.scale : 1);
    imgWrap.style.transformOrigin = z ? z.x + ' ' + z.y : 'center';
    if (z) {
      zoomBtn.textContent = insp.zoom ? 'Show the whole frame' : 'Zoom to the slip';
      imgNote.textContent = insp.zoom
        ? 'Zoomed with CSS on the same file. The slip is a fifth of the frame, which is the failure.'
        : 'The corpus render, unmodified.';
    } else {
      imgNote.textContent = 'The corpus render, unmodified.';
    }
    imgWrap.classList.toggle('is-zoomed', !!(z && insp.zoom));
  }

  function valueCell(text, kind) {
    var n = node('span', 'f-v' + (kind === 'null' ? ' is-null' : '') + (isAr(text) ? ' is-ar' : ''));
    n.textContent = text;
    if (isAr(text)) { n.dir = 'rtl'; n.lang = 'ar'; }
    return n;
  }

  function goldValue(rec, k) {
    if (k === 'merchant') return rec.g.m || 'not printed';
    if (k === 'date') return rec.g.d || 'not printed';
    if (k === 'total') return rec.g.t == null ? 'not printed' : money(rec.g.t);
    if (k === 'vat') return rec.g.v == null ? 'not printed' : money(rec.g.v);
    return rec.g.n + (rec.g.n === 1 ? ' row' : ' rows');
  }

  function predValue(rec, run, k, score) {
    var p = rec.p[run];
    if (k === 'merchant') return p.m || null;
    if (k === 'date') return p.d || null;
    if (k === 'total') return p.t == null ? null : money(p.t);
    if (k === 'vat') {
      if (score[2]) return p.v == null ? 'no VAT' : money(p.v);
      return p.v == null ? null : money(p.v);
    }
    return p.it.length + (p.it.length === 1 ? ' row' : ' rows');
  }

  function itemsExtra(rec, run, k) {
    if (k !== 'items') return null;
    var s = rec.s[run].items;
    var box = node('div', 'f-extra');
    var head = node('div', '');
    head.innerHTML = '<b style="color:var(--ink-2)">' + s.tp + '</b> of ' + s.gr +
      ' ground-truth rows matched · ' + s.pr + ' predicted · row F1 ' + pct(s.f1);
    box.appendChild(head);

    var show = currentShowcase();
    var pairs = show && show.pairs[run];
    var goldRows = rec.g.it, predRows = rec.p[run].it;

    if (goldRows.length) {
      var h1 = node('div', 'rowlist-head', 'the receipt has');
      box.appendChild(h1);
      var ul = node('ul', 'rowlist');
      goldRows.forEach(function (r, i) {
        var li = node('li');
        var mark = pairs ? (pairs.g[i] ? '✓' : '✗') : '·';
        li.appendChild(node('span', 'rk ' + (pairs ? (pairs.g[i] ? 'ok' : 'no') : ''), mark));
        li.appendChild(arSpan(r[0] || '', 'rn'));
        li.appendChild(node('span', 'ra', (r[1] != null ? r[1] + ' × ' : '') + (r[2] != null ? money(r[2]) : '')));
        ul.appendChild(li);
      });
      box.appendChild(ul);
    }
    if (predRows.length) {
      box.appendChild(node('div', 'rowlist-head', 'the engine returned'));
      var ul2 = node('ul', 'rowlist');
      predRows.forEach(function (r, i) {
        var li = node('li');
        var mark = pairs ? (pairs.p[i] ? '✓' : '✗') : '·';
        li.appendChild(node('span', 'rk ' + (pairs ? (pairs.p[i] ? 'ok' : 'no') : ''), mark));
        li.appendChild(arSpan(r[0] || '', 'rn'));
        li.appendChild(node('span', 'ra', (r[1] != null ? r[1] + ' × ' : '') + (r[2] != null ? money(r[2]) : '')));
        ul2.appendChild(li);
      });
      box.appendChild(ul2);
    }
    return box;
  }

  function renderFields() {
    var show = currentShowcase();
    var rec = receiptById(show.id);
    var run = insp.run;
    var score = rec.s[run];

    fieldList.innerHTML = '';
    var hits = 0, scalar = 0;

    FIELDS.forEach(function (f) {
      var state = fieldState(rec, run, f.k);
      if (f.k !== 'items') { scalar++; if (state === 'hit') hits++; }
      var li = node('li', 'field');
      li.dataset.state = state;

      var name = node('div', 'f-name');
      name.appendChild(node('b', '', f.en));
      var ar = node('span', 'ar');
      ar.textContent = f.ar;
      ar.lang = 'ar';
      ar.dir = 'rtl';
      name.appendChild(ar);

      var g = node('div', 'f-gold');
      g.appendChild(node('span', 'f-k', 'receipt says'));
      var gv = goldValue(rec, f.k);
      g.appendChild(valueCell(gv, gv === 'not printed' ? 'null' : ''));

      var o = node('div', 'f-got');
      o.appendChild(node('span', 'f-k', 'returned'));
      var pv = predValue(rec, run, f.k, score[f.k]);
      o.appendChild(valueCell(pv == null ? 'nothing' : pv, pv == null ? 'null' : ''));

      var mark = node('div', 'f-mark', state === 'miss' ? '✗' : state === 'partial' ? '~' : '✓');
      mark.setAttribute('aria-label',
        state === 'miss' ? 'wrong' : state === 'partial' ? 'right after normalising' : 'right');

      li.appendChild(name);
      li.appendChild(g);
      li.appendChild(o);
      li.appendChild(mark);

      var extra = itemsExtra(rec, run, f.k);
      if (extra) li.appendChild(extra);

      fieldList.appendChild(li);
    });

    var sl = $('#scoreline');
    if (sl) {
      var s = rec.s[run].items;
      sl.innerHTML = '<span><b>' + hits + '</b> of ' + scalar + ' fields exact</span>' +
        '<span><b>' + s.tp + '</b> of ' + s.gr + ' item rows</span>' +
        '<span class="mono">' + (RUNS[run] ? RUNS[run].name + ' / ' + RUNS[run].cond : run) + '</span>';
    }

    runNoteEl.innerHTML = '';
    var rn = RUNS[run];
    runNoteEl.appendChild(node('b', '', rn.name + (rn.cond ? ' / ' + rn.cond : '')));
    runNoteEl.appendChild(document.createTextNode(' · ' + rn.note + ' · ' + runNote(run)));
  }

  function renderOcr() {
    var show = currentShowcase();
    var text = show.ocr[insp.run] || '';
    ocrText.textContent = text;
    ocrLen.textContent = text.length ? text.length + ' chars' : 'empty';
  }

  function renderInspector() {
    renderMedia();
    renderFields();
    renderOcr();
    $$('.chips-receipt .chip').forEach(function (b, i) {
      var on = i === insp.rec;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    $$('.chips-engine .chip').forEach(function (b) {
      var on = b.dataset.run === insp.run;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
  }

  $$('.chips-receipt .chip').forEach(function (b) {
    b.addEventListener('click', function () {
      insp.rec = +b.dataset.receipt;
      insp.zoom = false;
      renderInspector();
    });
  });
  $$('.chips-engine .chip').forEach(function (b) {
    b.addEventListener('click', function () {
      insp.run = b.dataset.run;
      renderInspector();
    });
  });
  zoomBtn.addEventListener('click', function () {
    insp.zoom = !insp.zoom;
    renderMedia();
  });
  /* ── 02 · accuracy table ─────────────────────────────────────────── */
  var RUN_ORDER = ['oracle/gold', 'paddle/prep', 'tesseract/native', 'tesseract/prep'];

  function renderTable() {
    var body = $('#acc-body');
    body.innerHTML = '';
    var printed = D.totals['tesseract/prep'].vat.printed;
    var rows = D.totals['tesseract/prep'].items.gold;

    FIELDS.forEach(function (f) {
      var tr = node('tr');

      var td = node('td', 'td-field');
      td.appendChild(document.createTextNode(f.en));
      var ar = node('span', 'ar');
      ar.textContent = f.ar; ar.lang = 'ar'; ar.dir = 'rtl';
      td.appendChild(ar);
      if (f.k === 'vat') td.appendChild(node('span', 'fnote', 'printed on ' + printed + ' of ' + D.n));
      if (f.k === 'items') td.appendChild(node('span', 'fnote', rows + ' ground-truth rows'));
      tr.appendChild(td);

      RUN_ORDER.forEach(function (run) {
        var t = D.totals[run][f.k];
        var cell = node('td', 'cell' + (run === 'tesseract/prep' ? ' is-best' : ''));
        var v, sub;
        if (f.k === 'items') {
          v = t.f1;
          sub = t.tp + ' / ' + t.pred + ' rows · P ' + Math.round(t.p * 100) + ' · R ' + Math.round(t.r * 100);
        } else {
          v = t.exact / t.n;
          sub = t.exact + ' / ' + t.n + ' exact · ' + (100 * t.norm / t.n).toFixed(1) + '% norm';
        }
        var big = node('div', 'cell-v');
        big.appendChild(document.createTextNode((v * 100).toFixed(1)));
        big.appendChild(node('span', 'pc', '%'));
        cell.appendChild(big);
        var bar = node('div', 'cell-bar');
        var fill = node('i');
        fill.style.width = Math.max(1.5, v * 100) + '%';
        bar.appendChild(fill);
        cell.appendChild(bar);
        cell.appendChild(node('div', 'cell-m', sub));
        tr.appendChild(cell);
      });

      body.appendChild(tr);
    });

    var vp = $('#vat-printed');
    if (vp) vp.textContent = D.totals['tesseract/prep'].vat.printed_exact;
  }

  /* ── dot matrix ──────────────────────────────────────────────────── */
  var mfield = 'merchant';
  var msel = null;

  function dotKind(rec, run, k) {
    var s = rec.s[run][k];
    if (k === 'items') return s.f1 >= 0.9999 ? 'hit' : (s.tp > 0 ? 'part' : 'miss');
    if (s[2]) return s[0] ? 'absent' : 'miss';
    return s[0] ? 'hit' : 'miss';
  }

  function dotLabel(rec, run, k) {
    var s = rec.s[run][k];
    if (k === 'items') {
      return rec.id + ' · ' + s.tp + ' of ' + s.gr + ' item rows matched, ' + s.pr + ' predicted';
    }
    var g = goldValue(rec, k);
    var p = predValue(rec, run, k, s);
    return rec.id + ' · says ' + g + ' · returned ' + (p == null ? 'nothing' : p);
  }

  function renderMatrix() {
    var wrap = $('#matrix');
    wrap.innerHTML = '';
    var legend = $('#matrix-legend');

    if (legend) {
      legend.innerHTML = '';
      [['sw-hit', 'exact match'], ['sw-miss', 'miss'], ['sw-part', 'some rows right'],
       ['sw-absent', 'VAT not printed, scored correct for reporting none']].forEach(function (p) {
        if (p[0] === 'sw-part' && mfield !== 'items') return;
        if (p[0] === 'sw-absent' && mfield !== 'vat') return;
        var sp = node('span');
        sp.appendChild(node('i', 'sw ' + p[0]));
        sp.appendChild(document.createTextNode(p[1]));
        legend.appendChild(sp);
      });
    }

    RUN_ORDER.forEach(function (run) {
      var row = node('div', 'mrow');
      var head = node('div', 'mrow-head');
      var name = node('div', 'mrow-name');
      name.appendChild(document.createTextNode(RUNS[run].name));
      name.appendChild(node('em', '', RUNS[run].cond));
      head.appendChild(name);

      var t = D.totals[run][mfield];
      var sc = node('div', 'mrow-score');
      if (mfield === 'items') {
        sc.innerHTML = '<b>' + (t.f1 * 100).toFixed(1) + '%</b> row F1 · ' + t.tp + ' / ' + t.pred + ' rows';
      } else {
        sc.innerHTML = '<b>' + t.exact + '</b> / ' + t.n + ' exact';
      }
      head.appendChild(sc);
      row.appendChild(head);

      var dots = node('div', 'dots');
      D.receipts.forEach(function (rec) {
        var kind = dotKind(rec, run, mfield);
        var b = node('button', 'dot');
        b.type = 'button';
        b.dataset.k = kind;
        b.title = dotLabel(rec, run, mfield);
        b.setAttribute('aria-label', b.title);
        b.addEventListener('click', function () {
          msel = { id: rec.id, run: run };
          $$('.dot', wrap).forEach(function (x) { x.classList.remove('is-sel'); });
          b.classList.add('is-sel');
          renderMatrixDetail();
        });
        dots.appendChild(b);
      });
      row.appendChild(dots);
      wrap.appendChild(row);
    });

    renderMatrixDetail();
  }

  function renderMatrixDetail() {
    var box = $('#matrix-detail');
    box.innerHTML = '';
    if (!msel) return;
    var rec = receiptById(msel.id);
    var run = msel.run;

    var head = node('div', 'md-head');
    var idEl = node('b', '', rec.id);
    head.appendChild(idEl);
    head.appendChild(node('span', '', RUNS[run].name + ' / ' + RUNS[run].cond));
    head.appendChild(node('span', '',
      (rec.cat || '').replace(/_/g, ' ') + ' · mode ' + rec.mode + ' · ' +
      (rec.digits === 'indic' ? 'Arabic-Indic digits' : 'Western digits') + ' · ' + rec.style));
    box.appendChild(head);

    var grid = node('div', 'md-grid');
    FIELDS.forEach(function (f) {
      var s = rec.s[run][f.k];
      var state = fieldState(rec, run, f.k);
      var g = node('div', 'md-item');
      g.appendChild(node('div', 'md-k', f.en));
      var pv = predValue(rec, run, f.k, s);
      var line = node('div', 'md-v' + (isAr(pv) ? ' is-ar' : '') + (state === 'miss' ? ' no' : (pv == null ? ' na' : '')));
      line.textContent = (pv == null ? 'nothing' : pv) + '  ←  ' + goldValue(rec, f.k);
      line.title = 'returned, then what the receipt says';
      g.appendChild(line);
      grid.appendChild(g);
    });
    box.appendChild(grid);
    var foot = node('div', 'md-head');
    foot.style.marginTop = '10px';
    foot.style.marginBottom = '0';
    foot.textContent = 'value returned ← what the receipt says';
    box.appendChild(foot);
  }

  $$('.chips-field .chip').forEach(function (b) {
    b.addEventListener('click', function () {
      mfield = b.dataset.field;
      msel = null;
      $$('.chips-field .chip').forEach(function (x) {
        var on = x === b;
        x.classList.toggle('is-on', on);
        x.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      renderMatrix();
    });
  });

  /* ── 03 · failure cards ──────────────────────────────────────────── */
  function renderFailures() {
    var host = $('#failures-list');
    if (!host) return;
    host.innerHTML = '';

    D.failures.forEach(function (f, i) {
      var show = null;
      D.showcase.forEach(function (s) { if (s.slug === f.slug) show = s; });
      if (!show) return;
      var rec = receiptById(show.id);

      var card = node('article', 'failure');

      var media = node('div', 'fail-media');
      var frame = node('figure', 'receipt-frame');
      var wrap = node('div', 'receipt-img-wrap');
      var im = node('img');
      im.src = show.image;
      im.loading = 'lazy';
      im.alt = 'Receipt ' + show.id + ' from the measured set, the corpus render.';
      wrap.appendChild(im);
      frame.appendChild(wrap);
      var cap = node('figcaption', 'receipt-cap');
      cap.appendChild(node('span', 'mono', show.id));
      cap.appendChild(node('span', '', '· ' + (rec.cat || '').replace(/_/g, ' ') + ' · mode ' + rec.mode +
        ' · ' + (rec.digits === 'indic' ? 'Arabic-Indic digits' : 'Western digits')));
      frame.appendChild(cap);
      media.appendChild(frame);
      card.appendChild(media);

      var body = node('div', 'fail-body');
      body.appendChild(node('p', 'fail-n', 'Failure ' + (i + 1)));
      body.appendChild(node('h3', '', f.title));

      var prose = node('div', 'fail-prose');
      f.paras.forEach(function (p) {
        var el = node('p');
        el.innerHTML = mdInline(p);
        prose.appendChild(el);
      });
      body.appendChild(prose);

      body.appendChild(failTable(rec));

      var det = node('details', 'fail-ocr');
      det.appendChild(node('summary', '', 'What Tesseract returned for this receipt'));
      var pre = node('pre', 'ocr-text');
      pre.dir = 'rtl';
      pre.lang = 'ar';
      pre.textContent = show.ocr['tesseract/prep'] || '';
      det.appendChild(pre);
      body.appendChild(det);

      card.appendChild(body);
      host.appendChild(card);
    });
  }

  function failTable(rec) {
    var table = node('table', 'fail-table');
    var thead = node('thead');
    var trh = node('tr');
    ['Field', 'The receipt says', 'Tesseract / prep', 'PaddleOCR / prep'].forEach(function (h) {
      trh.appendChild(node('th', '', h));
    });
    thead.appendChild(trh);
    table.appendChild(thead);

    var tb = node('tbody');
    [['merchant', 'Merchant'], ['date', 'Date'], ['total', 'Total'], ['vat', 'VAT']].forEach(function (pair) {
      var k = pair[0];
      var tr = node('tr');
      tr.appendChild(node('td', '', pair[1]));
      var g = goldValue(rec, k);
      var gtd = node('td', isAr(g) ? 'is-ar' : '');
      gtd.textContent = g;
      tr.appendChild(gtd);
      ['tesseract/prep', 'paddle/prep'].forEach(function (run) {
        var s = rec.s[run][k];
        var pv = predValue(rec, run, k, s);
        var td = node('td');
        td.textContent = pv == null ? 'nothing' : pv;
        td.className = (s[0] ? 'ok' : 'no') + (isAr(pv) ? ' is-ar' : '') + (pv == null ? ' nil' : '');
        tr.appendChild(td);
      });
      tb.appendChild(tr);
    });

    var tr = node('tr');
    tr.appendChild(node('td', '', 'Item rows'));
    tr.appendChild(node('td', '', rec.g.n + ' rows'));
    ['tesseract/prep', 'paddle/prep'].forEach(function (run) {
      var s = rec.s[run].items;
      var td = node('td', s.f1 >= 0.9999 ? 'ok' : 'no', s.tp + ' of ' + s.gr + ' matched');
      tr.appendChild(td);
    });
    tb.appendChild(tr);

    table.appendChild(tb);
    return table;
  }

  /* ── 05 · method ─────────────────────────────────────────────────── */
  function renderMethod() {
    var body = $('#run-body');
    if (body) {
      body.innerHTML = '';
      RUN_ORDER.slice().reverse().forEach(function (run) {
        var t = D.totals[run];
        var e = t.engine || {};
        var tr = node('tr', run === 'oracle/gold' ? 'is-ceiling' : '');
        var name = node('td', '', RUNS[run].name);
        tr.appendChild(name);
        var ver = node('td');
        var v = e.version || '';
        if (e.engine === 'tesseract') v = 'tesseract ' + String(v).replace('tesseract ', '') + (e.langs ? ', ' + e.langs : '');
        if (e.engine === 'paddleocr') v = String(v) + (e.rec_model ? ', ' + e.rec_model : '');
        if (e.engine === 'oracle-text') v = 'parser only, no OCR';
        ver.appendChild(node('span', 'ver', v));
        tr.appendChild(ver);
        tr.appendChild(node('td', '', t.seconds_per_image + ' s'));
        var at = String(t.run_at || '');
        tr.appendChild(node('td', '', at.slice(0, 16).replace('T', ' ')));
        body.appendChild(tr);
      });
    }

    var prov = {
      '#prov-dataset': D.source.dataset,
      '#prov-commit': D.source.commit,
      '#prov-n': D.n + ' receipts · ' + D.source.item_rows + ' item rows',
      '#prov-cats': D.categories.length + ' categories',
      '#prov-modes': Object.keys(D.modes).map(function (k) { return D.modes[k] + ' ' + k; }).join(' · '),
      '#prov-digits': Object.keys(D.digits).map(function (k) {
        return D.digits[k] + ' ' + (k === 'indic' ? 'Arabic-Indic' : k);
      }).join(' · ')
    };
    Object.keys(prov).forEach(function (sel) {
      var el = $(sel);
      if (el) el.textContent = prov[sel];
    });
  }

  /* ── 04 · limits, verbatim from the README ───────────────────────── */
  function renderLimits() {
    var ul = $('#limits-list');
    if (!ul) return;
    ul.innerHTML = '';
    D.limits.forEach(function (html) {
      var li = node('li');
      li.innerHTML = html;
      ul.appendChild(li);
    });
  }

  /* ── copy buttons ────────────────────────────────────────────────── */
  $$('.copy').forEach(function (b) {
    b.addEventListener('click', function () {
      var code = b.parentNode.querySelector('code');
      if (!code) return;
      var text = code.textContent;
      var done = function () {
        b.textContent = 'copied';
        b.classList.add('is-done');
        setTimeout(function () { b.textContent = 'copy'; b.classList.remove('is-done'); }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () {});
      }
    });
  });

  /* ── boot ────────────────────────────────────────────────────────── */
  renderTable();
  renderMatrix();
  renderFailures();
  renderLimits();
  renderMethod();
  renderInspector();
})();
