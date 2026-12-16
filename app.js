/* 글자수·바이트·원고지 1초 세기 — 계산 엔진 + UI (2026-12-16)
   모든 계산은 브라우저 안에서만 동작한다. 입력한 글은 서버로 전송하지 않는다.

   세는 기준
   - 글자수(공백 포함): 눈에 보이는 한 글자(유니코드 그래프 클러스터) 단위. 줄바꿈도 1자.
   - 글자수(공백 제외): 띄어쓰기·탭·줄바꿈·전각 공백 등 모든 공백 문자를 뺀 글자 수.
   - EUC-KR(한글 2B): ASCII(영문·숫자·기본 기호·공백·줄바꿈) 1B, 그 외(한글·한자·기호·이모지) 2B.
   - UTF-8: 코드포인트 기준 정확한 바이트(한글 3B, 이모지 4B).
   - 줄바꿈: \r\n·\r → \n 로 정규화한 뒤 1B(1자).
*/
(function () {
  'use strict';

  var SPEED = { reading: 500, speaking: 300 };   /* 분당 글자 수 */
  var MANUSCRIPT_CHARS = 200;
  var STORAGE_TEXT = 'textcalc.v1.text';
  var STORAGE_SETTINGS = 'textcalc.v1.settings';

  var METRICS = {
    chars:   { key: 'chars',   label: '공백 포함 글자', unit: '자' },
    charsNo: { key: 'charsNo', label: '공백 제외 글자', unit: '자' },
    euckr:   { key: 'euckr',   label: 'EUC-KR 바이트', unit: 'B' },
    utf8:    { key: 'utf8',    label: 'UTF-8 바이트', unit: 'B' }
  };

  var PRESETS = [
    {
      id: 'gonggong', short: '공기업 자소서', label: '공기업 자소서 · EUC-KR 1,000B',
      metric: 'euckr', target: 1000,
      note: '공공기관·공기업 자소서에서 흔한 1,000바이트 기준입니다. EUC-KR(한글 2바이트) 기준이라 한글만 약 500자, 띄어쓰기를 섞으면 550~600자 안팎입니다. 기관 공고에 적힌 기준이 항상 우선입니다.'
    },
    {
      id: 'naver', short: '네이버 블로그', label: '네이버 블로그 · 제목 100자',
      metric: 'chars', target: 100,
      note: '네이버 블로그 스마트에디터 ONE의 제목 입력 한도는 최대 100자입니다(네이버 고객센터). 본문은 별도의 글자 수 제한 안내가 없고(글 작성 최대 2MB), 태그는 태그 하나당 30자입니다.'
    },
    {
      id: 'instagram', short: '인스타그램', label: '인스타그램 · 캡션 2,200자',
      metric: 'chars', target: 2200,
      note: '인스타그램 게시물 캡션 한도는 2,200자입니다(Meta 게시 API 문서 기준). 해시태그와 @멘션도 캡션 글자 수에 포함됩니다.'
    },
    {
      id: 'youtube', short: '유튜브 설명', label: '유튜브 설명 · 5,000자',
      metric: 'chars', target: 5000,
      note: '유튜브 동영상 설명 한도는 5,000자(영문 기준)입니다(YouTube 고객센터). 한글을 어떻게 세는지는 공식 안내에 없습니다.'
    }
  ];

  /* ───────────────────────────── 텍스트 정규화 ───────────────────────────── */

  function normalize(text) {
    return String(text == null ? '' : text).replace(/\r\n?/g, '\n');
  }

  /* 코드포인트 하나 읽기: [codepoint, utf16 길이] */
  function cpAt(str, i) {
    var c = str.charCodeAt(i);
    if (c >= 0xD800 && c <= 0xDBFF && i + 1 < str.length) {
      var d = str.charCodeAt(i + 1);
      if (d >= 0xDC00 && d <= 0xDFFF) {
        return [((c - 0xD800) << 10) + (d - 0xDC00) + 0x10000, 2];
      }
    }
    return [c, 1];
  }

  function isRegionalIndicator(cp) {
    return cp >= 0x1F1E6 && cp <= 0x1F1FF;
  }

  /* 앞 글자에 붙는 결합 문자·변형 선택자·이모지 피부색·태그 문자 등 */
  function isExtendCp(cp) {
    return (
      (cp >= 0x0300 && cp <= 0x036F) ||
      (cp >= 0x0483 && cp <= 0x0489) ||
      (cp >= 0x0591 && cp <= 0x05BD) || cp === 0x05BF ||
      (cp >= 0x05C1 && cp <= 0x05C2) || (cp >= 0x05C4 && cp <= 0x05C5) || cp === 0x05C7 ||
      (cp >= 0x0610 && cp <= 0x061A) || (cp >= 0x064B && cp <= 0x065F) || cp === 0x0670 ||
      (cp >= 0x06D6 && cp <= 0x06DC) || (cp >= 0x06DF && cp <= 0x06E4) ||
      cp === 0x0711 || (cp >= 0x0730 && cp <= 0x074A) ||
      (cp >= 0x0900 && cp <= 0x0903) || (cp >= 0x093A && cp <= 0x094F) || (cp >= 0x0951 && cp <= 0x0957) ||
      cp === 0x0E31 || (cp >= 0x0E34 && cp <= 0x0E3A) || (cp >= 0x0E47 && cp <= 0x0E4E) ||
      (cp >= 0x1AB0 && cp <= 0x1AFF) ||
      (cp >= 0x1DC0 && cp <= 0x1DFF) ||
      (cp >= 0x20D0 && cp <= 0x20FF) ||
      (cp >= 0xFE00 && cp <= 0xFE0F) ||
      (cp >= 0xFE20 && cp <= 0xFE2F) ||
      (cp >= 0x1F3FB && cp <= 0x1F3FF) ||
      (cp >= 0xE0020 && cp <= 0xE007F) ||
      (cp >= 0xE0100 && cp <= 0xE01EF)
    );
  }

  /* 눈에 보이는 한 글자(그래프 클러스터)로 나눈다.
     - 결합 문자, 이모지 변형 선택자·피부색·ZWJ 연결, 국기(RI 2개), 키캡(20E3), 한글 자모 조합 처리 */
  function graphemeClusters(text) {
    var s = String(text == null ? '' : text);
    var out = [];
    var n = s.length;
    var i = 0;
    while (i < n) {
      var r = cpAt(s, i);
      var cp = r[0];
      var start = i;
      i += r[1];
      var ri = isRegionalIndicator(cp) ? 1 : 0;
      var state = 0; /* 1=L, 2=V, 3=T (분해된 한글 자모 조합) */
      if (cp >= 0x1100 && cp <= 0x115F) state = 1;
      else if (cp >= 0x1160 && cp <= 0x11A7) state = 2;
      else if (cp >= 0x11A8 && cp <= 0x11FF) state = 3;
      var afterZwj = (cp === 0x200D);

      while (i < n) {
        var r2 = cpAt(s, i);
        var cp2 = r2[0];
        if (afterZwj) { i += r2[1]; afterZwj = (cp2 === 0x200D); ri = 0; state = 0; continue; }
        if (cp2 === 0x200D) { i += r2[1]; afterZwj = true; continue; }
        if (ri === 1 && isRegionalIndicator(cp2)) { i += r2[1]; ri = 2; continue; }
        if (state === 1 && cp2 >= 0x1160 && cp2 <= 0x11A7) { i += r2[1]; state = 2; continue; }
        if (state === 2 && cp2 >= 0x11A8 && cp2 <= 0x11FF) { i += r2[1]; state = 3; continue; }
        if (isExtendCp(cp2)) { i += r2[1]; continue; }
        break;
      }
      out.push({ text: s.slice(start, i), first: cp });
    }
    return out;
  }

  function countGraphemes(text) {
    return graphemeClusters(normalize(text)).length;
  }

  function classifyCluster(cp) {
    if ((cp >= 0xAC00 && cp <= 0xD7A3) || (cp >= 0x1100 && cp <= 0x11FF) ||
        (cp >= 0x3130 && cp <= 0x318F) || (cp >= 0xA960 && cp <= 0xA97F) ||
        (cp >= 0xD7B0 && cp <= 0xD7FF)) return 'hangul';
    if ((cp >= 0x4E00 && cp <= 0x9FFF) || (cp >= 0x3400 && cp <= 0x4DBF) ||
        (cp >= 0x20000 && cp <= 0x2FA1F)) return 'hanja';
    if ((cp >= 0x41 && cp <= 0x5A) || (cp >= 0x61 && cp <= 0x7A)) return 'latin';
    if (cp >= 0x30 && cp <= 0x39) return 'digit';
    if (cp >= 0x1F000 || (cp >= 0x2600 && cp <= 0x27BF) || (cp >= 0x2B00 && cp <= 0x2BFF)) return 'emoji';
    return 'symbol';
  }

  /* ───────────────────────────────── 바이트 ───────────────────────────────── */

  /* EUC-KR(한글 2B) 기준: ASCII 1B, 그 외 2B. 줄바꿈은 1B(옵션 newline2: 2B). */
  function euckrBytes(text, opts) {
    var s = normalize(text);
    var nl2 = !!(opts && opts.newline2);
    var total = 0;
    var i = 0;
    while (i < s.length) {
      var r = cpAt(s, i);
      var cp = r[0];
      if (cp === 0x0A) total += nl2 ? 2 : 1;
      else if (cp <= 0x7F) total += 1;
      else total += 2;
      i += r[1];
    }
    return total;
  }

  /* UTF-8 바이트: 코드포인트별 1/2/3/4바이트. 외톨이 서로게이트는 3B(U+FFFD와 동일). */
  function utf8Bytes(text) {
    var s = normalize(text);
    var total = 0;
    var i = 0;
    while (i < s.length) {
      var r = cpAt(s, i);
      var cp = r[0];
      if (cp <= 0x7F) total += 1;
      else if (cp <= 0x7FF) total += 2;
      else if (cp <= 0xFFFF) total += 3;
      else total += 4;
      i += r[1];
    }
    return total;
  }

  /* ───────────────────────────── 단어·줄·원고지·시간 ───────────────────────────── */

  function countWords(text) {
    var s = normalize(text).trim();
    if (!s) return 0;
    return s.split(/\s+/).length;
  }

  function countLines(text) {
    var s = normalize(text);
    if (s === '') return 0;
    var n = 1;
    for (var i = 0; i < s.length; i++) {
      if (s.charCodeAt(i) === 10) n++;
    }
    return n;
  }

  function manuscriptSheets(charsWithSpaces) {
    var c = Number(charsWithSpaces) || 0;
    return c <= 0 ? 0 : Math.ceil(c / MANUSCRIPT_CHARS);
  }

  function timeFor(chars, perMinute) {
    var c = Math.max(0, Number(chars) || 0);
    var totalSeconds = c === 0 ? 0 : Math.ceil(c / perMinute * 60);
    return {
      totalSeconds: totalSeconds,
      minutes: Math.floor(totalSeconds / 60),
      seconds: totalSeconds % 60
    };
  }

  function timeLabel(t) {
    if (!t || !t.totalSeconds) return '0초';
    if (t.totalSeconds < 60) return t.seconds + '초';
    if (t.seconds === 0) return t.minutes + '분';
    return t.minutes + '분 ' + t.seconds + '초';
  }

  /* ─────────────────────────────── 종합 분석 ─────────────────────────────── */

  function analyze(text) {
    var s = normalize(text);
    var clusters = graphemeClusters(s);
    var charsWithSpaces = clusters.length;
    var charsNoSpaces = 0;
    var bd = { hangul: 0, hanja: 0, latin: 0, digit: 0, symbol: 0, emoji: 0, space: 0, newline: 0 };
    var i, c;
    for (i = 0; i < clusters.length; i++) {
      c = clusters[i];
      if (c.text === '\n') { bd.newline++; continue; }
      if (/^\s+$/.test(c.text)) { bd.space++; continue; }
      charsNoSpaces++;
      bd[classifyCluster(c.first)]++;
    }
    var reading = timeFor(charsWithSpaces, SPEED.reading);
    var speaking = timeFor(charsWithSpaces, SPEED.speaking);
    return {
      charsWithSpaces: charsWithSpaces,
      charsNoSpaces: charsNoSpaces,
      bytesEuckr: euckrBytes(s),
      bytesUtf8: utf8Bytes(s),
      words: countWords(s),
      lines: countLines(s),
      sheets: manuscriptSheets(charsWithSpaces),
      manuscriptExact: charsWithSpaces / MANUSCRIPT_CHARS,
      reading: reading,
      speaking: speaking,
      breakdown: bd,
      hasText: s.length > 0
    };
  }

  /* ───────────────────────────── 텍스트 보조 도구 ───────────────────────────── */

  /* 줄바꿈 제거: 모든 줄바꿈(\n)을 지운다. */
  function removeLineBreaks(text) {
    return normalize(text).replace(/\n+/g, '');
  }

  /* 연속 공백 정리: 탭·전각 공백 → 보통 공백, 연속 공백 → 1칸, 줄 앞뒤 공백 제거,
     빈 줄 2개 이상 → 1개, 문서 앞뒤 빈 줄 제거. */
  function collapseSpaces(text) {
    var s = normalize(text);
    s = s.replace(/[\t\u00A0\u1680\u2000-\u200A\u202F\u205F\u3000]/g, ' ');
    s = s.replace(/ {2,}/g, ' ');
    s = s.split('\n').map(function (line) {
      return line.replace(/^ +| +$/g, '');
    }).join('\n');
    s = s.replace(/\n{3,}/g, '\n\n');
    s = s.replace(/^\n+|\n+$/g, '');
    return s;
  }

  /* 목표 기준 값·단위 */
  function metricValue(stats, metric) {
    if (metric === 'charsNo') return stats.charsNoSpaces;
    if (metric === 'euckr') return stats.bytesEuckr;
    if (metric === 'utf8') return stats.bytesUtf8;
    return stats.charsWithSpaces;
  }

  function metricUnit(metric) {
    return (metric === 'euckr' || metric === 'utf8') ? 'B' : '자';
  }

  function presetById(id) {
    for (var i = 0; i < PRESETS.length; i++) if (PRESETS[i].id === id) return PRESETS[i];
    return null;
  }

  /* ───────────────────────────────── 내보내기 ───────────────────────────────── */

  var API = {
    SPEED: SPEED,
    MANUSCRIPT_CHARS: MANUSCRIPT_CHARS,
    METRICS: METRICS,
    PRESETS: PRESETS,
    normalize: normalize,
    graphemeClusters: graphemeClusters,
    countGraphemes: countGraphemes,
    euckrBytes: euckrBytes,
    utf8Bytes: utf8Bytes,
    countWords: countWords,
    countLines: countLines,
    manuscriptSheets: manuscriptSheets,
    timeFor: timeFor,
    timeLabel: timeLabel,
    analyze: analyze,
    removeLineBreaks: removeLineBreaks,
    collapseSpaces: collapseSpaces,
    metricValue: metricValue,
    metricUnit: metricUnit,
    presetById: presetById
  };

  if (typeof window !== 'undefined') window.TextCalc = API;
  if (typeof module !== 'undefined' && module.exports) module.exports = API;

  /* ══════════════════════════════════ UI ══════════════════════════════════ */

  if (typeof document === 'undefined' || !document.addEventListener) return;

  function initUI() {
    var $ = function (id) { return document.getElementById(id); };
    var input = $('text-input');
    if (!input) return;

    var state = {
      autosave: true,
      target: 1000,
      metric: 'chars',
      source: 'chip',       /* 'chip' | 'custom' | 'preset' | 'none' */
      presetId: null,
      customValue: ''
    };

    var saveTimer = null;
    var copyTimer = null;
    var clearTimer = null;
    var clearArmed = false;

    function fmt(n) {
      return String(Math.round(Number(n) || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    }

    function setText(id, value) {
      var el = $(id);
      if (el) el.textContent = value;
    }

    function setNum(id, value) {
      var el = $(id);
      if (!el) return;
      var s = fmt(value);
      el.textContent = s;
      el.classList.toggle('is-long', s.length > 7);
    }

    function clock() {
      var d = new Date();
      function p(x) { return x < 10 ? '0' + x : '' + x; }
      return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
    }

    function safeGet(key) {
      try { return window.localStorage.getItem(key); } catch (e) { return null; }
    }
    function safeSet(key, value) {
      try { window.localStorage.setItem(key, value); return true; } catch (e) { return false; }
    }
    function safeRemove(key) {
      try { window.localStorage.removeItem(key); } catch (e) {}
    }

    /* ── 설정·입력 복원 ── */
    function loadSettings() {
      var raw = safeGet(STORAGE_SETTINGS);
      if (!raw) return;
      try {
        var s = JSON.parse(raw);
        if (typeof s.autosave === 'boolean') state.autosave = s.autosave;
        if (typeof s.target === 'number' && s.target >= 0) state.target = s.target;
        if (s.metric && METRICS[s.metric]) state.metric = s.metric;
        if (s.source === 'preset' || s.source === 'custom' || s.source === 'chip' || s.source === 'none') state.source = s.source;
        if (typeof s.presetId === 'string') state.presetId = s.presetId;
        if (typeof s.customValue === 'string') state.customValue = s.customValue;
        if (state.source === 'preset' && !presetById(state.presetId)) { state.source = 'chip'; state.presetId = null; }
      } catch (e) {}
    }

    function saveSettings() {
      safeSet(STORAGE_SETTINGS, JSON.stringify({
        autosave: state.autosave,
        target: state.target,
        metric: state.metric,
        source: state.source,
        presetId: state.presetId,
        customValue: state.customValue
      }));
    }

    function persistText() {
      if (!state.autosave) return;
      safeSet(STORAGE_TEXT, input.value);
    }

    function scheduleSave() {
      if (saveTimer) clearTimeout(saveTimer);
      saveTimer = setTimeout(function () {
        saveTimer = null;
        persistText();
        setText('save-status', '자동 저장됨 · ' + clock());
      }, 220);
    }

    function flushSave() {
      if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
      if (state.autosave) persistText();
    }

    /* ── 렌더링 ── */
    function renderGoal(stats) {
      var m = METRICS[state.metric] || METRICS.chars;
      var used = metricValue(stats, state.metric);
      var target = state.target;
      var remainEl = $('goal-remaining');
      var detailEl = $('goal-detail');
      var track = $('goal-track');
      var fill = $('goal-fill');
      var clearBtn = $('goal-clear');
      var box = $('goal-box');
      if (!remainEl || !detailEl || !track || !fill) return;

      if (clearBtn) clearBtn.hidden = !(target > 0);

      if (!(target > 0)) {
        fill.style.width = '0%';
        remainEl.textContent = '목표 없음';
        detailEl.textContent = '500 · 700 · 1,000 · 1,500 중 고르거나 직접 입력하세요.';
        track.classList.remove('is-over', 'is-near');
        track.setAttribute('aria-valuenow', '0');
        track.setAttribute('aria-valuemax', '0');
        if (box) box.classList.remove('is-over');
        return;
      }

      var ratio = used / target;
      var pct = Math.round(ratio * 100);
      fill.style.width = (Math.min(1, ratio) * 100).toFixed(2) + '%';
      track.setAttribute('aria-valuenow', String(used));
      track.setAttribute('aria-valuemax', String(target));
      var over = used > target;
      track.classList.toggle('is-over', over);
      track.classList.toggle('is-near', !over && ratio >= 0.9);
      if (box) box.classList.toggle('is-over', over);

      var remain = target - used;
      if (remain > 0) {
        remainEl.textContent = fmt(remain) + m.unit + ' 남음';
        detailEl.textContent = '목표 ' + fmt(target) + m.unit + ' · ' + m.label + ' 기준 (' + pct + '%)';
      } else if (remain === 0) {
        remainEl.textContent = '딱 맞게 채웠습니다';
        detailEl.textContent = '목표 ' + fmt(target) + m.unit + ' · ' + m.label + ' 기준 (100%)';
      } else {
        remainEl.textContent = fmt(-remain) + m.unit + ' 초과';
        detailEl.textContent = '목표 ' + fmt(target) + m.unit + ' · ' + m.label + ' 기준 (' + pct + '%)';
      }
    }

    function renderControls() {
      var chips = document.querySelectorAll('[data-goal]');
      var i, el;
      for (i = 0; i < chips.length; i++) {
        el = chips[i];
        var v = el.getAttribute('data-goal');
        var on = false;
        if (v === 'custom') on = (state.source === 'custom');
        else on = (state.source === 'chip' && Number(v) === state.target);
        el.classList.toggle('is-active', on);
        el.setAttribute('aria-pressed', on ? 'true' : 'false');
      }
      var wrap = $('goal-custom-wrap');
      if (wrap) wrap.hidden = !(state.source === 'custom');

      var presets = document.querySelectorAll('.preset-btn');
      for (i = 0; i < presets.length; i++) {
        el = presets[i];
        var pid = el.getAttribute('data-preset');
        var p = presetById(pid);
        var pOn = !!(p && state.source === 'preset' && state.presetId === pid);
        el.classList.toggle('is-active', pOn);
        el.setAttribute('aria-pressed', pOn ? 'true' : 'false');
      }
      var note = $('preset-note');
      if (note) {
        var active = state.source === 'preset' ? presetById(state.presetId) : null;
        if (active) { note.textContent = active.note; note.hidden = false; }
        else { note.textContent = ''; note.hidden = true; }
      }
      var metricSel = $('goal-metric');
      if (metricSel && metricSel.value !== state.metric) metricSel.value = state.metric;
    }

    function render() {
      var stats = analyze(input.value);
      setNum('stat-chars', stats.charsWithSpaces);
      setNum('stat-chars-no', stats.charsNoSpaces);
      setNum('stat-euckr', stats.bytesEuckr);
      setNum('stat-utf8', stats.bytesUtf8);
      setNum('stat-words', stats.words);
      setNum('stat-lines', stats.lines);
      setNum('stat-sheets', stats.sheets);
      setText('stat-reading', timeLabel(stats.reading));
      setText('stat-speaking', timeLabel(stats.speaking));
      var b = stats.breakdown;
      setText('bd-hangul', fmt(b.hangul));
      setText('bd-latin', fmt(b.latin));
      setText('bd-digit', fmt(b.digit));
      setText('bd-symbol', fmt(b.symbol));
      setText('bd-emoji', fmt(b.emoji));
      setText('bd-space', fmt(b.space));
      setText('bd-newline', fmt(b.newline));
      renderGoal(stats);
      renderControls();
    }

    function flashNote(msg) {
      var el = $('action-note');
      if (!el) return;
      el.textContent = msg;
      clearTimeout(el._t);
      el._t = setTimeout(function () { el.textContent = ''; }, 2400);
    }

    /* ── 입력 ── */
    input.addEventListener('input', function () {
      render();
      if (state.autosave) scheduleSave();
    });

    /* ── 자동 저장 토글 ── */
    var autosaveEl = $('autosave');
    if (autosaveEl) {
      autosaveEl.addEventListener('change', function () {
        state.autosave = autosaveEl.checked;
        saveSettings();
        var st = $('save-status');
        if (!state.autosave) {
          if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
          safeRemove(STORAGE_TEXT);
          if (st) { st.textContent = '자동 저장 꺼짐 · 새로고침하면 지워집니다'; st.classList.remove('is-saved'); }
        } else {
          persistText();
          if (st) { st.textContent = '자동 저장 켜짐 · 이 브라우저에만 저장'; st.classList.remove('is-saved'); }
        }
      });
    }

    /* ── 목표 글자수 ── */
    var chipsEls = document.querySelectorAll('[data-goal]');
    for (var ci = 0; ci < chipsEls.length; ci++) {
      chipsEls[ci].addEventListener('click', function () {
        var v = this.getAttribute('data-goal');
        var customInput = $('goal-custom');
        if (v === 'custom') {
          state.source = 'custom';
          state.presetId = null;
          var n = customInput ? parseInt(customInput.value, 10) : NaN;
          state.target = (isFinite(n) && n > 0) ? n : 0;
          if (customInput) {
            if (state.customValue && !customInput.value) customInput.value = state.customValue;
            customInput.focus();
          }
        } else {
          state.source = 'chip';
          state.presetId = null;
          state.target = Number(v);
        }
        saveSettings();
        render();
      });
    }

    var customInput = $('goal-custom');
    if (customInput) {
      customInput.addEventListener('input', function () {
        state.source = 'custom';
        state.presetId = null;
        state.customValue = customInput.value;
        var n = parseInt(customInput.value, 10);
        state.target = (isFinite(n) && n > 0) ? n : 0;
        saveSettings();
        render();
      });
    }

    var metricSel = $('goal-metric');
    if (metricSel) {
      metricSel.addEventListener('change', function () {
        state.metric = metricSel.value;
        state.presetId = null;
        if (state.source === 'preset') state.source = 'chip';
        saveSettings();
        render();
      });
    }

    var goalClear = $('goal-clear');
    if (goalClear) {
      goalClear.addEventListener('click', function () {
        state.target = 0;
        state.source = 'none';
        state.presetId = null;
        saveSettings();
        render();
      });
    }

    /* ── 규격 프리셋 ── */
    var presetEls = document.querySelectorAll('.preset-btn');
    for (var pi = 0; pi < presetEls.length; pi++) {
      presetEls[pi].addEventListener('click', function () {
        var p = presetById(this.getAttribute('data-preset'));
        if (!p) return;
        state.source = 'preset';
        state.presetId = p.id;
        state.target = p.target;
        state.metric = p.metric;
        saveSettings();
        render();
        flashNote(p.short + ' 프리셋을 적용했습니다 — ' + p.label);
      });
    }

    /* ── 보조 버튼 ── */
    function afterTextChange(msg) {
      render();
      if (state.autosave) scheduleSave();
      if (msg) flashNote(msg);
    }

    var btnBreaks = $('btn-remove-breaks');
    if (btnBreaks) {
      btnBreaks.addEventListener('click', function () {
        var before = input.value;
        input.value = removeLineBreaks(before);
        if (input.value === before) { flashNote('지울 줄바꿈이 없습니다'); return; }
        afterTextChange('줄바꿈을 모두 지웠습니다');
      });
    }

    var btnSpaces = $('btn-collapse-spaces');
    if (btnSpaces) {
      btnSpaces.addEventListener('click', function () {
        var before = input.value;
        input.value = collapseSpaces(before);
        if (input.value === before) { flashNote('정리할 공백이 없습니다'); return; }
        afterTextChange('연속 공백을 정리했습니다');
      });
    }

    var btnCopy = $('btn-copy');
    function flashCopy(label) {
      if (!btnCopy) return;
      btnCopy.textContent = label;
      clearTimeout(copyTimer);
      copyTimer = setTimeout(function () { btnCopy.textContent = '복사하기'; }, 1600);
    }
    function copyText() {
      var text = input.value;
      if (!text) { flashCopy('복사할 내용 없음'); return; }
      function done() { flashCopy('복사됨 ✓'); flashNote('입력한 글 전체를 복사했습니다'); }
      function fallback() {
        var copied = false;
        try {
          input.focus();
          input.select();
          copied = document.execCommand('copy');
        } catch (e) { copied = false; }
        try { input.setSelectionRange(text.length, text.length); } catch (e) {}
        if (copied) done();
        else { flashCopy('복사 실패'); flashNote('브라우저가 클립보드 복사를 막았습니다 — 직접 선택해 복사해 주세요'); }
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, fallback);
      } else {
        fallback();
      }
    }
    if (btnCopy) btnCopy.addEventListener('click', copyText);

    var btnClear = $('btn-clear');
    function disarmClear() {
      clearArmed = false;
      if (clearTimer) { clearTimeout(clearTimer); clearTimer = null; }
      if (btnClear) {
        btnClear.textContent = '초기화';
        btnClear.classList.remove('is-armed');
      }
    }
    if (btnClear) {
      btnClear.addEventListener('click', function () {
        if (!input.value) { flashNote('이미 비어 있습니다'); return; }
        if (!clearArmed) {
          clearArmed = true;
          btnClear.textContent = '한 번 더 누르면 지워집니다';
          btnClear.classList.add('is-armed');
          clearTimer = setTimeout(disarmClear, 3500);
          return;
        }
        disarmClear();
        input.value = '';
        safeRemove(STORAGE_TEXT);
        if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
        render();
        flashNote('입력한 글과 임시 저장을 지웠습니다');
      });
      input.addEventListener('input', function () {
        if (clearArmed) disarmClear();
      });
    }

    /* ── 저장·복원 실행 ── */
    loadSettings();
    if (autosaveEl) autosaveEl.checked = state.autosave;
    if (state.autosave) {
      var saved = safeGet(STORAGE_TEXT);
      if (saved !== null && saved !== undefined) input.value = saved;
    }
    if (customInput && state.customValue) customInput.value = state.customValue;

    var statusEl = $('save-status');
    if (statusEl) {
      if (state.autosave) statusEl.textContent = '자동 저장 켜짐 · 이 브라우저에만 저장';
      else statusEl.textContent = '자동 저장 꺼짐 · 새로고침하면 지워집니다';
    }

    window.addEventListener('beforeunload', flushSave);
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'hidden') flushSave();
    });

    render();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initUI);
  } else {
    initUI();
  }
})();
