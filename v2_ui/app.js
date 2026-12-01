/* 桌角 V2 前端
 * 数据来源只有一个：本地 HTTP API（由 app_v2.py 起动，单写者）。
 * 页面状态：loading → ready / empty / failed，三种分开，失败绝不伪装成 0。
 */
(() => {
  'use strict';

  const TOKEN_KEY = 'zhuojiao.token';
  const TOKEN = (() => {
    // token 由主进程写在 URL 片段里：#token=xxx；取到后从地址栏移除，避免留在历史里
    const hash = location.hash || '';
    const match = hash.match(/token=([A-Za-z0-9_\-]+)/);
    if (match) {
      const value = match[1];
      try { sessionStorage.setItem(TOKEN_KEY, value); } catch (e) { /* 忽略 */ }
      history.replaceState(null, '', location.pathname + location.search);
      return value;
    }
    try { return sessionStorage.getItem(TOKEN_KEY) || ''; } catch (e) { return ''; }
  })();

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const app = {
    state: null,
    status: 'loading',           // loading | ready | empty | failed
    page: 'overview',
    failed: '',
    quiet: false,
    timers: {},
    notes: { selected: null, dirty: false, saving: false },
    todos: { filter: 'open', priority: 2, due: null, remindTime: '' },
    dismiss: new Set(),          // 本地关掉的提醒卡
    clockFull: '',
    clockShort: '',
  };

  // ---------------------------------------------------------------- 接口
  async function api(action, body) {
    const method = body === undefined ? 'GET' : 'POST';
    const url = `/api/${action}?token=${encodeURIComponent(TOKEN)}`;
    const options = { method, headers: { 'X-ZhuoJiao-Token': TOKEN }, cache: 'no-store' };
    if (method === 'POST') {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body || {});
    }
    const controller = new AbortController();
    options.signal = controller.signal;
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(url, options);
      let payload = {};
      try { payload = await response.json(); } catch (e) { payload = {}; }
      if (!response.ok && !payload.error) payload.error = '本地服务暂时忙，请稍后查看结果。';
      return payload;
    } catch (error) {
      return { ok: false, error: '这次响应较慢，操作可能仍在保存。请先查看结果，再决定是否重试。' };
    } finally { clearTimeout(timer); }
  }

  // ---------------------------------------------------------------- 状态切换
  function setStatus(status, error) {
    app.status = status;
    app.failed = error || '';
    document.body.dataset.state = status;
    const boot = $('#boot');
    const shell = $('#app');
    if (status === 'loading') {
      boot.hidden = false;
      shell.hidden = true;
      $('#boot-text').textContent = '正在把桌角摆好…';
      $('#boot-retry').hidden = true;
      boot.classList.remove('is-failed');
      return;
    }
    boot.hidden = true;
    shell.hidden = false;
    $('#page-failed').hidden = status !== 'failed';
    if (status === 'failed') {
      $('#failed-copy').textContent = app.failed || '桌角这次没有拿到你的数据。';
      $$('.page').forEach((node) => {
        const on = node.id === 'page-failed';
        node.classList.toggle('active', on);
        node.hidden = !on;
      });
    }
  }

  function bootFailed(message) {
    setStatus('loading'); // 先回到骨架，再标失败
    const boot = $('#boot');
    boot.classList.add('is-failed');
    $('#boot-text').textContent = message || '没能连上本地服务。';
    $('#boot-retry').hidden = false;
  }

  // ---------------------------------------------------------------- 加载 / 刷新
  async function load() {
    setStatus('loading');
    // 骨架已经画出来了：这时就接受点击（05_ARCHITECTURE.md：加载完成前不要接受点击的是「假点击」，
    // 但导航、按钮本身是安全的，切页不依赖数据；数据没回来前只是显示骨架/空态）
    document.body.dataset.interactive = '1';

    // 失败重试：最多三次，逐步放宽
    let data = null;
    for (let attempt = 0; attempt < 3; attempt += 1) {
      try {
        data = await api('state');
      } catch (e) {
        data = null;
      }
      if (data && data.clock) break;
      await new Promise((resolve) => setTimeout(resolve, 400 + attempt * 800));
    }
    if (!data) {
      bootFailed('连不上本地服务，点重试再试一次。');
      return;
    }
    if (data.status === 'failed' || (data.error && !data.clock)) {
      setStatus('failed', data.error || '数据暂时没读出来。');
      return;
    }
    setStatus('ready');
    render(data);
    try {
      const params = new URLSearchParams(location.search);
      const wanted = params.get('page');
      if (wanted) {
        setPage(wanted);
        history.replaceState(null, '', location.pathname);
      }
    } catch (e) { /* 调试参数失败不影响主流程 */ }
    startTimers();
  }

  async function refresh(silent = true) {
    if (app.status === 'failed') return;
    let data;
    try {
      data = await api('state');
    } catch (e) {
      if (!silent) toast('刷新没成功，界面还是上一次的数据。');
      return;
    }
    if (!data || !data.clock) {
      if (!silent) setStatus('failed', (data && data.error) || '数据暂时没读出来。');
      return;
    }
    render(data);
  }

  function startTimers() {
    clearInterval(app.timers.refresh);
    clearInterval(app.timers.clock);
    // 数据：30 秒刷新一次（农场倒计时、提醒、安静状态都跟着走）
    app.timers.refresh = setInterval(() => refresh(true), 30000);
    // 大时间：默认不秒级跳动；开了「显示秒」才每 30 秒重算一次整点显示
    app.timers.clock = setInterval(() => {
      if (app.state && app.state.settings && app.state.settings.show_seconds) {
        tickClock();
      }
    }, 1000);
  }

  // ---------------------------------------------------------------- 渲染总入口
  function render(data) {
    app.state = data;
    applyTheme(data);
    renderOverview(data);
    renderNotes(data);
    renderTodos(data);
    renderFarm(data);
    renderFishing(data);
    renderSettings(data);
    renderPet(data);
    renderReminders(data);
    renderQuiet(data);
    renderClock(data);
  }

  function applyTheme(data) {
    const settings = data.settings || {};
    const theme = settings.theme || 'system';
    let resolved = theme;
    if (theme === 'system') {
      resolved = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    document.body.classList.remove('theme-system', 'theme-light', 'theme-dark', 'theme-warm', 'theme-orange',
      'font-kaiti', 'font-lxgw', 'font-xiaolai', 'font-yahei');
    document.body.classList.add(`theme-${resolved}`, `font-${['kaiti', 'lxgw', 'xiaolai'].includes(settings.font) ? 'kaiti' : 'yahei'}`);
  }

  // ---------------------------------------------------------------- 大时间
  function renderClock(data) {
    const clock = data.clock || {};
    const settings = data.settings || {};
    const el = $('#ov-clock');
    const phase = clock.phase;
    // 只表达一个含义：距离计划下班 / 或者现在所处阶段还剩多久
    let full = clock.clock || '--:--';
    if (settings.show_seconds === false) {
      full = stripSeconds(full);
    }
    app.clockFull = full;
    app.clockRaw = clock.clock || '--:--';
    app.clockTarget = clock.day_remaining || 0;
    el.textContent = full;
    el.dataset.phase = phase || '';
    $('#ov-clock-note').textContent = clock.sub || '';
    $('#ov-phase').textContent = clock.label || clock.title || '';
    $('#ov-remaining').textContent = clock.day_remaining
      ? `距离下班 ${clock.human_day_remaining}`
      : (clock.detail || '');
    $('#ov-progress').hidden = settings.show_progress === false;
    $('#ov-progress-fill').style.width = `${Math.round((clock.progress || 0) * 100)}%`;
    $('#ov-day').textContent = data.day || '';
    $('#ov-quote').textContent = data.quote || '';
  }

  function stripSeconds(text) {
    if (!/^\d{2}:\d{2}:\d{2}$/.test(text)) return text;
    return text.slice(0, 5);
  }

  function tickClock() {
    if (!app.state) return;
    // 本地每秒重算「距离下班」，避免秒级 DOM 抖动：只有整分钟才更新
    const nowMinute = Math.floor(Date.now() / 60000);
    if (app.lastMinute === nowMinute) return;
    app.lastMinute = nowMinute;
    const el = $('#ov-clock');
    if (el && app.clockFull && /^\d{2}:\d{2}`?$/.test(stripSeconds(app.clockFull))) {
      // 只对「倒计时秒数」类文案做本地推进
      const base = app.clockFull;
      const parts = base.split(':');
      if (parts.length === 3) {
        let [h, m, s] = parts.map(Number);
        s -= 1;
        if (s < 0) { s = 59; m -= 1; }
        if (m < 0) { m = 59; h -= 1; }
        if (h >= 0) {
          app.clockFull = `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
          el.textContent = stripSeconds(app.clockFull);
        }
      }
    }
  }

  // ---------------------------------------------------------------- 概览
  const moods = [['low','低落','sad'],['tired','疲惫','tired'],['calm','平静','calm'],['relaxed','轻松','relaxed'],['happy','开心','happy']];
  function moodFace(kind) {
    const mouth = {sad:'M8 18 Q12 14 16 18',tired:'M9 17 H15',calm:'M9 16 H15',relaxed:'M8 15 Q12 19 16 15',happy:'M7 14 Q12 23 17 14 Z'}[kind];
    const eyes = kind === 'tired' ? '<path d="M7 10 H9 M15 10 H17"/>' : '<circle cx="8" cy="10" r=".7"/><circle cx="16" cy="10" r=".7"/>';
    return `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/>${eyes}<path d="${mouth}"/></svg>`;
  }
  function renderMood(data) {
    const now = new Date();
    const day = `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`;
    const saved = (data.settings || {}).daily_mood || {};
    const value = saved.day === day ? saved.value : '';
    const selected = moods.find(m=>m[0]===value);
    $('#mood-toggle').innerHTML = selected ? `${moodFace(selected[2])}<span>此刻 · ${selected[1]}</span>` : `${moodFace('calm')}<span>此刻心情 · 选个表情</span>`;
    $('#mood-options').innerHTML = moods.map(m=>`<button type="button" data-mood="${m[0]}" aria-pressed="${m[0]===value}" title="${m[1]}">${moodFace(m[2])}<span>${m[1]}</span></button>`).join('') + '<button type="button" data-mood="" class="mood-clear">清除</button>';
  }
  function renderOverview(data) {
    renderMood(data);
    const todos = data.todos_open || [];
    const list = $('#ov-task-list');
    if (!todos.length) {
      list.innerHTML = `<div class="empty-note"><strong>这些事可以先放在这里。</strong>还没写的话，就先空着。</div>`;
    } else {
      list.innerHTML = todos.slice(0, 3).map((todo) => `
        <div class="task" data-id="${esc(todo.id)}">
          <button class="task-check" type="button" data-toggle="${esc(todo.id)}" aria-label="完成"></button>
          <span class="task-text">${esc(todo.text)}</span>
          ${todo.due_text ? `<span class="task-due ${todo.due_kind === 'overdue' ? 'late' : ''}">${esc(todo.due_text)}</span>` : ''}
        </div>`).join('');
    }
    const open = (data.todos || []).filter((t) => !t.done).length;
    $('#ov-task-count').textContent = open ? `未完成 ${open} 条` : '还没有待办';
    $('#ov-task-foot').textContent = todos.length ? '写下来，就不用一直记在心里。' : '';

    $('#ov-farm-sub').textContent = '留一小块地方，慢慢种。';
    $('#ov-fish-sub').textContent = '想看水的时候，就去坐坐。';
    $('#ov-farm-badge').hidden = true;
    $('#ov-fish-badge').hidden = true;
  }

  // ---------------------------------------------------------------- 便笺
  function renderNotes(data) {
    const notes = data.notes || [];
    $('#note-count').textContent = `${notes.length} 张`;

    // 没有选中的（或选中的那张被删了）→ 默认落在最新一张，不要出现「有便笺但右边空空」
    if (notes.length && !notes.some((n) => n.id === app.notes.selected)) {
      app.notes.selected = notes[0].id;
      app.notes.dirty = false;
    }

    const list = $('#notes-list');
    if (!notes.length) {
      list.innerHTML = `<div class="empty-note"><strong>还没有便笺。</strong>想到什么，就先放在这里。</div>`;
    } else {
      list.innerHTML = notes.map((note) => {
        const paper = (data.note_colors || []).find((c) => c.id === note.color);
        return `
        <button class="note-item ${note.id === app.notes.selected ? 'active' : ''}"
                type="button" data-note="${esc(note.id)}"
                style="--paper:${paper ? paper.hex : 'transparent'}">
          <strong>${esc(note.title)}</strong>
          <span>${esc(note.preview || '空白便笺')}</span>
          <em>${esc(note.updated_text)}</em>
        </button>`;
      }).join('');
    }
    const current = notes.find((n) => n.id === app.notes.selected) || null;
    const editor = $('#note-editor');
    const empty = $('#editor-empty');
    if (!current) {
      editor.hidden = true;
      empty.hidden = false;
      app.notes.selected = null;
      return;
    }
    editor.hidden = false;
    empty.hidden = true;
    if (!app.notes.dirty) {
      // 正在编辑时不覆盖用户输入
      const title = $('#note-title');
      const body = $('#note-body');
      if (document.activeElement !== title) title.value = current.title === '无标题' ? '' : current.title;
      if (document.activeElement !== body) body.value = current.body || '';
    }
    // 便笺纸整块染色：柔和的粉彩，不用一滴高饱和
    const paper = (data.note_colors || []).find((c) => c.id === current.color);
    editor.style.setProperty('--paper', paper ? paper.hex : 'var(--card)');
    editor.classList.toggle('tinted', Boolean(paper));
    renderNoteColors(data, current.color);
    $('#note-updated').textContent = `编辑于 ${current.updated_text}`;
    $('#note-chars').textContent = `${$('#note-body').value.trim().length} 字`;
  }

  function renderNoteColors(data, active) {
    const holder = $('#note-colors');
    if (!holder) return;
    const colors = data.note_colors || [];
    const signature = colors.map((c) => c.id).join('|');
    if (holder.dataset.signature !== signature) {
      holder.dataset.signature = signature;
      holder.innerHTML = colors.map((c) => `
        <button class="dot" type="button" data-color="${esc(c.id)}"
                style="--swatch:${esc(c.hex)}" title="${esc(c.id)}" aria-label="${esc(c.id)}"></button>
      `).join('');
      $$('#note-colors .dot').forEach((dot) => {
        dot.addEventListener('click', () => applyNoteColor(dot.dataset.color));
      });
    }
    $$('#note-colors .dot').forEach((dot) => dot.classList.toggle('active', dot.dataset.color === active));
  }

  async function applyNoteColor(color) {
    if (!app.notes.selected) return;
    const res = await api('note/save', {
      id: app.notes.selected,
      title: $('#note-title').value,
      body: $('#note-body').value,
      color,
    });
    app.notes.dirty = false;
    if (res.ok && res.state) render(res.state);
    else toast(res.error || '颜色没换成功。');
  }

  async function selectNote(id) {
    await flushNote();
    app.notes.selected = id;
    app.notes.dirty = false;
    renderNotes(app.state || { notes: [] });
  }

  async function flushNote() {
    if (!app.notes.dirty || !app.notes.selected) return;
    const id = app.notes.selected;
    const res = await api('note/save', {
      id,
      title: $('#note-title').value,
      body: $('#note-body').value,
    });
    if (res.ok) {
      app.notes.dirty = false;
      if (res.state) {
        app.state = res.state;
        renderNotes(res.state);
      }
    } else {
      toast(res.error || '这张便笺没保存上，稍后再试。');
    }
  }

  async function quickNote() {
    // 「先放这里」= 就地记一句，不跳页、不分类；存下来就是一张普通便笺
    const panel = $('#quick-capture');
    const input = $('#quick-input');
    if (panel.hidden) {
      panel.hidden = false;
      input.focus();
      return;
    }
    const text = input.value.trim();
    if (!text) {
      panel.hidden = true;
      input.value = '';
      return;
    }
    const res = await api('note/add', { quick: true, body: text, title: '' });
    if (res.ok) {
      input.value = '';
      panel.hidden = true;
      if (res.state) render(res.state);
      toast('放在便笺里了，待会儿再看也行。');
    } else {
      toast(res.error || '没存上，再试一次。');
    }
  }

  // ---------------------------------------------------------------- 待办
  function renderTodos(data) {
    const all = data.todos || [];
    const filter = app.todos.filter;
    const rows = all.filter((todo) => filter === 'all' ? true : filter === 'done' ? todo.done : !todo.done);
    const list = $('#todos-list');
    if (!rows.length) {
      const copy = filter === 'done' ? '还没有完成的待办。' : filter === 'all' ? '还没有待办。' : '这些事可以先放在这里。';
      list.innerHTML = `<div class="empty-note"><strong>${copy}</strong>写下来，就不用一直记在心里。</div>`;
    } else {
      list.innerHTML = rows.map((todo) => `
        <div class="todo-row ${todo.done ? 'done' : ''}">
          <button class="task-check ${todo.done ? 'done' : ''}" type="button" data-toggle-todo="${esc(todo.id)}" aria-label="完成"></button>
          <div class="row-main">
            <strong>${esc(todo.text)}</strong>
            <em>${todoMeta(todo)}</em>
          </div>
          <span class="due ${todo.due_kind === 'overdue' ? 'late' : todo.due ? '' : 'soft'}">${esc(todo.due_text || '—')}</span>
          <button class="row-del" type="button" data-del-todo="${esc(todo.id)}" aria-label="删除">×</button>
        </div>`).join('');
    }
    $('#todo-tab-count').textContent = `${rows.length} 条`;
    $$('#todo-tabs button').forEach((b) => b.classList.toggle('active', b.dataset.filter === filter));
    $$('.todo-meta .chip[data-priority]').forEach((b) => b.classList.toggle('active', Number(b.dataset.priority) === app.todos.priority));
    $('#due-label').textContent = app.todos.due ? dueLabelText(app.todos.due) : '选择日期';
    $('#date-trigger').classList.toggle('on', Boolean(app.todos.due));
    $('#reminder-label').textContent = app.todos.remindTime ? `${app.todos.remindTime} 提醒` : '不提醒';
    $('#reminder-trigger').classList.toggle('on', Boolean(app.todos.remindTime));
  }

  function todoMeta(todo) {
    const parts = [];
    parts.push(todo.priority === 1 ? '高' : todo.priority === 3 ? '低' : '中');
    if (todo.remind_text) parts.push(`提醒 ${todo.remind_text}`);
    else if (todo.due) parts.push(`截止 ${todo.due_text}`);
    else parts.push('没有截止日期');
    return esc(parts.join(' · '));
  }

  function dueLabelText(iso) {
    const today = new Date();
    const target = new Date(`${iso}T00:00:00`);
    const diff = Math.round((target - new Date(today.getFullYear(), today.getMonth(), today.getDate())) / 86400000);
    if (diff === 0) return '今天';
    if (diff === 1) return '明天';
    return `${target.getMonth() + 1}月${target.getDate()}日`;
  }

  async function addTodo() {
    const input = $('#todo-input');
    const text = input.value.trim();
    const error = $('#todo-error');
    error.hidden = true;
    if (!text) {
      error.textContent = '先写一件要做什么。';
      error.hidden = false;
      input.focus();
      return;
    }
    const res = await api('todo/add', {
      text,
      due: app.todos.due || '',
      remind_time: app.todos.remindTime || '',
      priority: app.todos.priority,
    });
    if (!res.ok) {
      error.textContent = res.error || '没添加上，再试一次。';
      error.hidden = false;
      return;
    }
    input.value = '';
    app.todos.due = null;
    app.todos.remindTime = '';
    render(res.state);
    toast(res.message || '写下来了。');
    input.focus();
  }

  // ---------------------------------------------------------------- 日期 / 提醒选择器
  let calendarView = null;
  let calendarPick = null;

  function openDatePopover() {
    const now = new Date();
    calendarView = new Date(now.getFullYear(), now.getMonth(), 1);
    calendarPick = app.todos.due ? new Date(`${app.todos.due}T00:00:00`) : null;
    renderCalendar();
    $('#date-popover').hidden = false;
    $('#reminder-popover').hidden = true;
  }

  function renderCalendar() {
    const view = calendarView;
    const year = view.getFullYear();
    const month = view.getMonth();
    $('#month-label').textContent = `${year} 年 ${month + 1} 月`;
    const grid = $('#date-grid');
    grid.innerHTML = '';
    const first = new Date(year, month, 1).getDay();
    const days = new Date(year, month + 1, 0).getDate();
    const prevDays = new Date(year, month, 0).getDate();
    const todayISO = isoOf(new Date());
    for (let i = first - 1; i >= 0; i -= 1) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'muted';
      b.textContent = String(prevDays - i);
      b.onclick = () => { calendarView = new Date(year, month - 1, 1); renderCalendar(); };
      grid.appendChild(b);
    }
    for (let d = 1; d <= days; d += 1) {
      const iso = `${year}-${String(month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = String(d);
      if (iso === todayISO) b.classList.add('today');
      if (calendarPick && isoOf(calendarPick) === iso) b.classList.add('selected');
      b.onclick = () => { calendarPick = new Date(year, month, d); renderCalendar(); };
      grid.appendChild(b);
    }
    const total = first + days;
    for (let d = 1; d <= (7 - (total % 7)) % 7; d += 1) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'muted';
      b.textContent = String(d);
      b.onclick = () => { calendarView = new Date(year, month + 1, 1); renderCalendar(); };
      grid.appendChild(b);
    }
  }

  function isoOf(date) {
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
  }

  function openReminderPopover() {
    $('#date-popover').hidden = true;
    $('#reminder-popover').hidden = false;
    const value = app.todos.remindTime || $('#reminder-time').value || '15:00';
    $('#reminder-time').value = value;
    $$('#time-chips .chip').forEach((b) => b.classList.toggle('active', b.dataset.time === value));
    updateReminderHint(value);
  }

  function updateReminderHint(value) {
    const hint = $('#reminder-hint');
    const now = new Date();
    const [h, m] = value.split(':').map(Number);
    const target = new Date(now.getFullYear(), now.getMonth(), now.getDate(), h, m, 0);
    hint.textContent = target <= now
      ? '今天这个时间已经过了，会改成明天同一时间提醒。'
      : '到点后会出现在右下角，最多同时显示 2 条。';
  }

  // ---------------------------------------------------------------- 农场
  function renderFarm(data) {
    const farm = data.farm;
    if (!farm) return;
    $('#farm-coins').textContent = farm.coins;
    $('#farm-level').textContent = `Lv.${farm.level}`;
    $('#farm-exp').textContent = `${farm.exp_in} / ${farm.exp_need}`;
    $('#farm-ready').textContent = `${farm.ready} 份`;
    $('#farm-plots').textContent = `${farm.plot_count} 块`;

    const select = $('#plant-crop');
    const previous = select.value;
    const seeds = (farm.seeds || []).filter((s) => s.count > 0 || (s.id === farm.free_seed));
    const options = seeds.map((s) => `<option value="${esc(s.id)}">${esc(s.name)} ×${s.id === farm.free_seed ? '新手赠品' : s.count}</option>`);
    select.innerHTML = options.length ? options.join('') : `<option value="">没有种子</option>`;
    if (previous && seeds.some((s) => s.id === previous)) select.value = previous;
    $('#farm-plant-all').disabled = !seeds.length;
    $('#farm-plant-all').textContent = seeds.length ? '种下' : '去小卖部买种子';

    const field = $('#farm-field');
    field.innerHTML = (farm.plots || []).map((plot) => {
      const label = plot.state === 'empty' ? `空地 ${plot.index + 1}` : `田地 ${plot.index + 1} · ${esc(plot.crop_name)}`;
      const meta = plot.state === 'ready'
        ? `<span>${esc(plot.ready_text)}</span>`
        : plot.state === 'growing'
          ? `<span>${esc(plot.grow_text)}${plot.watered ? ' · 已浇水' : ''}</span>`
          : '<span>可以种下</span>';
      const action = plot.state === 'ready'
        ? '<span class="plot-act">收下</span>'
        : plot.state === 'growing'
          ? (plot.watered ? '' : '<span class="plot-act">浇水</span>')
          : '<span class="plot-act">种下</span>';

      // 底层：真实地块插画（空地 / 播种地）
      const bed = plot.plot_bg_url
        ? `<img class="plot-bed-img" src="${esc(plot.plot_bg_url)}" alt="" loading="lazy">`
        : '<span class="plot-soil"></span>';
      // 上层：作物插画（只有真正长出东西才叠）
      const cropArt = plot.art_url
        ? `<img class="plot-art" src="${esc(plot.art_url)}" alt="${esc(plot.crop_name)}" loading="lazy">`
        : '';
      return `
        <div class="plot ${plot.state}" data-plot="${plot.index}">
          <span class="plot-label">${label}</span>
          <div class="plot-bed">
            ${bed}
            ${cropArt}
          </div>
          <div class="plot-bar"><b style="width:${Math.round((plot.frac || 0) * 100)}%"></b></div>
          <div class="plot-meta">${meta}${action}</div>
        </div>`;
    }).join('');

    const buyPlot = $('#farm-buy-plot');
    buyPlot.hidden = farm.plot_count >= 12;
    $('#farm-note').textContent = farm.ready > 0
      ? `有 ${farm.ready} 份可以收了，不着急也行。`
      : farm.growing > 0
        ? '作物在慢慢长，关掉桌角也会继续长。'
        : '不必一次种满。留一块空地，也是一种节奏。';
  }

  async function farmAction(action, body) {
    const res = await api(action, body || {});
    if (res.ok) {
      if (res.state) render(res.state);
      toast(res.message || '');
    } else {
      toast(res.error || '这一步没成功。');
    }
    return res;
  }

  // ---------------------------------------------------------------- 鱼塘
  function renderFishing(data) {
    const fish = data.fish;
    if (!fish) return;
    $('#fish-remaining').textContent = `今天还能钓 ${fish.remaining} / ${fish.limit} 条`;
    $('#fish-bait').textContent = `鱼饵 ${fish.bait}`;
    $('#fish-tank-count').textContent = `鱼缸 ${(fish.tank || []).length} / ${fish.tank_slots}`;
    $('#fish-buy-bait').textContent = `买 1 个鱼饵 · ${fish.bait_price} 金币`;
    $('#fish-buy-bait').disabled = (data.farm || {}).coins < fish.bait_price;
    $('#fish-cast').disabled = fish.remaining <= 0;
    $('#fish-free-copy').textContent = fish.bait > 0
      ? `有 ${fish.bait} 个鱼饵，稀有的鱼更容易上钩。普通垂钓一直免费。`
      : '普通垂钓免费。有鱼饵时，稀有的鱼会更容易上钩。';

    // ---- 池塘场景：水面 + 边缘水草 + 真实鱼图 + 岸边螃蟹 ----
    // 只有玩家真正拥有的鱼才出现在水里（不用背景鱼冒充可钓的鱼）
    const pond = $('#pond-water');
    const owned = fish.pond_fish || [];
    // Keep existing animation nodes across unrelated state refreshes.
    let swim = pond.querySelector('.pond-swim');
    if (!swim) { swim = document.createElement('div'); swim.className = 'pond-swim'; pond.replaceChildren(swim); }
    const keys = new Set();
    owned.slice(0, 8).forEach((item, index) => {
      const key = `${item.id}:${index}`;
      keys.add(key);
      let node = Array.from(swim.children).find(n => n.dataset.fishKey === key);
      if (!node) {
        node = document.createElement('div'); node.className = 'pond-swimmer'; node.dataset.fishKey = key;
        const duration = [38, 49, 43, 57, 46, 62, 53, 41][index];
        node.style.cssText = `top:${8 + index * 12}%;--swim-duration:${duration}s;--swim-delay:${-duration * ((.13 + index * .137) % 1)}s`;
        const sprite = document.createElement('img'); sprite.className = 'pond-fish-img';
        sprite.src = item.url; sprite.alt = item.name; sprite.draggable = false;
        node.append(sprite); swim.append(node);
      }
    });
    Array.from(swim.children).forEach(n => { if (!keys.has(n.dataset.fishKey)) n.remove(); });
    let empty = pond.querySelector('.pond-empty');
    if (!owned.length && !empty) {
      empty = document.createElement('p'); empty.className = 'pond-empty';
      empty.textContent = '抛一竿试试，或者只是在这里坐一会儿。'; pond.append(empty);
    } else if (owned.length && empty) empty.remove();

    $('#fish-tank-title').textContent = `${(fish.tank || []).length} / ${fish.tank_slots}`;
    const slots = [];
    for (let i = 0; i < fish.tank_slots; i += 1) {
      const entry = (fish.tank || [])[i];
      slots.push(entry
        ? `<button class="tank-slot filled" type="button" data-tank-remove="${entry.index}" title="取回鱼篓">
             ${entry.thumb_url
               ? `<img class="tank-fish-img" src="${esc(entry.thumb_url)}" alt="${esc(entry.name)}">`
               : `<span class="tank-fish" style="background:${entry.color}"></span>`}
             <span>${esc(entry.name)}</span>
           </button>`
        : `<div class="tank-slot">空着</div>`);
    }
    $('#fish-tank').innerHTML = slots.join('');

    const basket = fish.inventory || [];
    $('#fish-basket-count').textContent = basket.length ? `${basket.reduce((sum, f) => sum + f.count, 0)} 条` : '空';
    $('#fish-basket').innerHTML = basket.length
      ? basket.map((f) => `
          <div class="basket-row">
            ${f.thumb_url
              ? `<img class="basket-thumb" src="${esc(f.thumb_url)}" alt="">`
              : `<span class="swatch" style="background:${f.color}"></span>`}
            <span class="name">${esc(f.name)} ×${f.count} <em style="font-style:normal;color:var(--muted)">${esc(f.rarity_text)}</em></span>
            <span class="price">${f.price * f.count} 金币</span>
            <button type="button" data-sell="${esc(f.id)}">卖</button>
            <button type="button" data-release="${esc(f.id)}">放生</button>
            <button type="button" data-tank-add="${esc(f.id)}">放鱼缸</button>
          </div>`).join('')
      : `<div class="empty-note">鱼篓是空的。抛一竿，或者只是在这里坐一会儿。</div>`;
    $('#fish-sell-all').disabled = !basket.length;
  }

  function pondResult(text) {
    const node = $('#pond-result');
    node.textContent = text;
    node.classList.add('show');
    clearTimeout(app.timers.pond);
    app.timers.pond = setTimeout(() => node.classList.remove('show'), 4200);
  }

  // ---------------------------------------------------------------- 设置
  function renderSettings(data) {
    const settings = data.settings || {};
    const map = {
      't-morning-start': settings.morning_start,
      't-morning-end': settings.morning_end,
      't-lunch-start': settings.lunch_start,
      't-lunch-end': settings.lunch_end,
      't-afternoon-start': settings.afternoon_start,
      't-afternoon-end': settings.afternoon_end,
    };
    Object.entries(map).forEach(([id, value]) => {
      const input = document.getElementById(id);
      if (input && document.activeElement !== input && value) input.value = value;
    });
    const workdays = settings.workdays || [];
    $$('#workdays .day').forEach((b) => b.classList.toggle('active', workdays.includes(Number(b.dataset.day))));
    $$('#theme-pills .pill').forEach((b) => b.classList.toggle('active', b.dataset.theme === settings.theme));
    $$('#font-pills .pill').forEach((b) => b.classList.toggle('active', b.dataset.font === (['kaiti', 'lxgw', 'xiaolai'].includes(settings.font) ? 'kaiti' : 'yahei')));
    $$('[data-setting]').forEach((sw) => {
      sw.classList.toggle('on', Boolean(settings[sw.dataset.setting]));
      sw.setAttribute('aria-pressed', String(Boolean(settings[sw.dataset.setting])));
    });
    $('#act-top').classList.toggle('on', Boolean(settings.always_on_top));
    renderNudge(data);
    $('#about-version').textContent = `v${data.version || ''} · 本地运行 · 数据格式 v${data.schema || ''}`;
    $('#about-path').textContent = (data.data && data.data.path) || '';
    if (data.data && data.data.migrated_from) {
      $('#online-foot').textContent += '（数据已从旧版自动迁移）';
    }
  }

  // ---------------------------------------------------------------- 桌宠
  // 团子是独立桌面窗口：主界面里不放它本体，只放一个「置顶/不遮挡」的开关。
  function renderPet(data) {
    const pet = data.pet || {};
    const stay = data.settings ? data.settings.pet_stay_on_top !== false : true;
    const row = $$('[data-setting="pet_stay_on_top"]')[0];
    if (row) {
      row.classList.toggle('on', stay);
      row.setAttribute('aria-pressed', String(stay));
    }
    const label = $('#pet-stay-row');
    if (label) {
      label.title = pet.visible
        ? (stay ? '团子在最前面（关掉它就不会挡住主界面）' : '团子没有置顶')
        : '团子现在没显示，打开下面「更多」可以叫它出来';
    }
  }

  // ---------------------------------------------------------------- 安静
  function renderQuiet(data) {
    const quiet = data.quiet || {};
    app.quiet = Boolean(quiet.active);
    const chip = $('#quiet-chip');
    chip.classList.toggle('active', app.quiet);
    $('#quiet-chip-text').textContent = app.quiet ? (quiet.text || '安静中') : '安静一会儿';
    const inline = $('#ov-quiet');
    inline.hidden = !app.quiet;
    inline.textContent = quiet.text || '安静中';
    document.body.classList.toggle('quiet', app.quiet);
  }

  // ---------------------------------------------------------------- 提醒卡
  // 规则（10_UI_DIRECTION.md）：持久，直到完成/稍后/关闭；最多 2 条；
  // 睡眠/断线后恢复时，多条只合并成一张「有 N 件事到点了」，不逐条爆。
  function renderReminders(data) {
    const container = $('#reminder-toasts');
    const quiet = data.quiet || {};
    const reminders = data.reminders || {};
    const maxCards = reminders.max_cards || 2;
    let due = reminders.due || [];
    if (quiet.active) due = [];
    due = due.filter((r) => !app.dismiss.has(r.id));

    const signature = [
      quiet.active ? 'quiet' : 'loud',
      due.map((r) => `${r.id}:${r.remind_at}`).join('|'),
      (reminders.pending || []).length,
    ].join('#');
    if (signature === app.reminderSignature) return;
    app.reminderSignature = signature;

    if (quiet.active) {
      const held = reminders.quiet_held || 0;
      container.innerHTML = held
        ? `<article class="reminder-card quiet-hold">
             <span class="toast-kicker">安静中</span>
             <h3>有 ${held} 件事到点了</h3>
             <p>先放在这里，恢复提醒后一起看。</p>
             <div class="toast-actions"><button class="text-link" type="button" data-open-quiet="1">恢复提醒</button></div>
           </article>`
        : '';
      return;
    }

    let cards = due.slice(0, maxCards).map((r) => `
      <article class="reminder-card" data-reminder="${esc(r.id)}">
        <button class="toast-close" type="button" data-toast-close="${esc(r.id)}" aria-label="关闭">×</button>
        <span class="toast-kicker">${esc(r.remind_text)} · 待办提醒</span>
        <h3>${esc(r.text)}</h3>
        <p>${esc(r.sub)}</p>
        <div class="toast-actions">
          <button class="text-link" type="button" data-toast-snooze="${esc(r.id)}">稍后 10 分钟</button>
          <button class="btn btn-primary small" type="button" data-toast-done="${esc(r.id)}">完成</button>
        </div>
      </article>`);

    // 超过 2 条（比如电脑睡了一觉起来）：合并成一张，而不是刷一屏
    const extra = due.length - maxCards;
    if (extra > 0) {
      const names = due.slice(maxCards, maxCards + 3).map((r) => r.text).join('、');
      cards.push(`
        <article class="reminder-card">
          <button class="toast-close" type="button" data-toast-close-all="1" aria-label="关闭">×</button>
          <span class="toast-kicker">还有 ${extra} 条</span>
          <h3>另外 ${extra} 件事也到点了</h3>
          <p>${esc(names)}${due.length > maxCards + 3 ? '，等等' : ''}</p>
          <div class="toast-actions"><button class="text-link" type="button" data-goto-todos="1">去待办看一眼</button></div>
        </article>`);
    }
    container.innerHTML = cards.join('');
  }

  // ---------------------------------------------------------------- 页面切换
  const PAGES = ['overview', 'notes', 'todos', 'farm', 'fishing', 'nudge', 'settings'];

  function setPage(page) {
    if (!PAGES.includes(page)) page = 'overview';
    if (app.page === 'notes' && page !== 'notes') flushNote();
    app.page = page;
    $$('.page').forEach((node) => {
      const on = node.id === `page-${page}`;
      node.classList.toggle('active', on);
      node.hidden = !on;   // hidden 属性和 class 双保险：非当前页不画、不接事件
    });
    $$('.nav-item').forEach((node) => node.classList.toggle('active', node.dataset.page === page));
    if (app.state) app.state.settings && renderTodos(app.state);
    closePopovers();
  }

  function closePopovers() {
    $('#date-popover').hidden = true;
    $('#reminder-popover').hidden = true;
    $('#more-menu').hidden = true;
    closeSheet();
  }

  // ---------------------------------------------------------------- 轻提示 / 撤销
  let toastTimer = null;
  let undoPayload = null;

  function toast(message, undo) {
    const bar = $('#toastbar');
    if (!message) { bar.hidden = true; return; }
    $('#toastbar-text').textContent = message;
    undoPayload = undo || null;
    $('#toastbar-undo').hidden = !undoPayload;
    bar.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { bar.hidden = true; undoPayload = null; }, undo ? 6000 : 2600);
  }

  // ---------------------------------------------------------------- 弹层
  function openSheet(title, html) {
    $('#sheet-title').textContent = title;
    $('#sheet-body').innerHTML = html;
    $('#sheet-modal').hidden = false;
  }

  function closeSheet() {
    $('#sheet-modal').hidden = true;
  }

  function shopSheet() {
    const farm = app.state?.farm || { seeds: [], coins: 0 };
    const offer = farm.mystery_offer || { price: 0, bought: false };
    const rows = (farm.seeds || []).filter(s => !['mystery', 'weed'].includes(s.id)).map(seed => `
      <div class="sheet-row">
        <div class="info"><strong>${esc(seed.name)}</strong><em>${seed.unlocked ? esc(seed.tagline || '') : `农场 ${seed.unlock} 级解锁`}</em></div>
        <span class="price">${seed.seed_cost} 金币 / 个</span>
        <button type="button" data-buy-seed="${esc(seed.id)}" data-count="1" ${(!seed.unlocked || farm.coins < seed.seed_cost) ? 'disabled' : ''}>买 1</button>
        <button type="button" data-buy-seed="${esc(seed.id)}" data-count="5" ${(!seed.unlocked || farm.coins < seed.seed_cost * 5) ? 'disabled' : ''}>买 5</button>
      </div>`).join('');
    const treats = (app.state?.pet?.treats || []).map(item => `
      <div class="sheet-row">
        <div class="info"><strong>${esc(item.name)}</strong><em>${esc(item.desc)} · 已有 ${item.count} 份</em></div>
        <span class="price">${item.price} 金币</span>
        <button type="button" data-buy-treat="${esc(item.id)}" ${farm.coins < item.price ? 'disabled' : ''}>买 1 份</button>
      </div>`).join('');
    openSheet('小卖部', `<p class="sheet-section">现在有 ${farm.coins} 金币</p>
      <h3 class="sheet-section">团子的零食</h3><p class="sheet-hint">想分享时再买，不喂也会好好照顾自己。</p>${treats}
      <h3 class="sheet-section">神秘种子</h3>
      <div class="sheet-row"><div class="info"><strong>神秘种子</strong><em>每天可买一颗，留着以后种也可以。</em></div>
        <span class="price">${offer.price} 金币</span><button type="button" data-buy-seed="mystery" data-count="1" ${offer.bought || farm.coins < offer.price ? 'disabled' : ''}>${offer.bought ? '今天已买' : '买一颗'}</button></div>
      <h3 class="sheet-section">普通种子</h3>${rows}`);
  }

  function storeSheet() {
    const farm = app.state?.farm || { inventory: [], seeds: [] };
    const treats = (app.state?.pet?.treats || []).filter(item => item.count > 0);
    const snackRows = treats.map(item => `<div class="sheet-row">
      <div class="info"><strong>${esc(item.name)} ×${item.count}</strong><em>给团子分享一份</em></div>
      <button type="button" data-feed-treat="${esc(item.id)}">喂一份</button></div>`).join('');
    const seedRows = (farm.seeds || []).filter(item => item.count > 0).map(item =>
      `<div class="sheet-row"><div class="info"><strong>${esc(item.name)} ×${item.count}</strong><em>在农场选择空地播种</em></div></div>`).join('');
    const rows = (farm.inventory || []).map(item => `<div class="sheet-row">
      <div class="info"><strong>${esc(item.name)} ×${item.count}</strong><em>${item.sell} 金币 / 个</em></div>
      <button type="button" data-sell-crop="${esc(item.id)}" data-count="1">卖 1</button>
      <button type="button" data-sell-crop="${esc(item.id)}">全卖</button></div>`).join('');
    openSheet('仓库', `<h3 class="sheet-section">团子的零食</h3>
      ${snackRows || '<p class="empty-note">还没有零食。可以去小卖部挑一份，也可以只陪团子待着。</p>'}
      <h3 class="sheet-section">种子</h3>${farm.gift_today ? '<p class="sheet-hint">团子今天送来了一颗神秘种子，已放进仓库。</p>' : ''}
      ${seedRows || '<p class="empty-note">暂时没有存着的种子。</p>'}
      <h3 class="sheet-section">收获的作物</h3>${rows || '<p class="empty-note">收获后会放在这里。</p>'}`);
  }

  function quietSheet() {
    const quiet = (app.state && app.state.quiet) || {};
    const modes = [
      { key: '30m', label: '30 分钟', minutes: 30 },
      { key: '60m', label: '1 小时', minutes: 60 },
      { key: 'until', label: '直到我恢复' },
      { key: 'resume', label: '恢复提醒' },
    ];
    openSheet('安静一会儿', `
      <p class="sheet-section">安静期间：桌宠不说话，右下角提醒卡先收起（不会丢，恢复后会补上）。</p>
      <div class="quiet-options">
        ${modes.map((m) => `<button type="button" data-quiet="${m.key}" data-minutes="${m.minutes || 0}" class="${quiet.active && ((m.key === 'until' && quiet.mode === 'until') || (m.key === 'resume' && !quiet.active)) ? 'active' : ''}">${m.label}</button>`).join('')}
      </div>
      <p class="sheet-section">当前状态：${quiet.active ? esc(quiet.text || '安静中') : '正常提醒'}</p>
      <p class="sheet-section">在线陪伴是独立开关，不受这里影响。</p>
    `);
  }

  // ---------------------------------------------------------------- 工具
  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  // ---------------------------------------------------------------- 事件绑定
  function bind() {
    // 导航与所有 data-page
    // 自检工具用的钩子：只切页，不改任何数据
  window.__zjSetPage = (p) => setPage(p);

  document.addEventListener('click', (event) => {
      const nav = event.target.closest('[data-page]');
      if (nav) {
        setPage(nav.dataset.page);
        return;
      }
      const toggle = event.target.closest('[data-toggle]');
      if (toggle) {
        toggleTodo(toggle.dataset.toggle);
        return;
      }
      const toggleTodoBtn = event.target.closest('[data-toggle-todo]');
      if (toggleTodoBtn) {
        toggleTodo(toggleTodoBtn.dataset.toggleTodo);
        return;
      }
      const delTodo = event.target.closest('[data-del-todo]');
      if (delTodo) {
        deleteTodo(delTodo.dataset.delTodo);
        return;
      }
      const note = event.target.closest('[data-note]');
      if (note) {
        selectNote(note.dataset.note);
        return;
      }
      const plot = event.target.closest('[data-plot]');
      if (plot) {
        plotAction(Number(plot.dataset.plot));
        return;
      }
      const snooze = event.target.closest('[data-toast-snooze]');
      if (snooze) {
        app.dismiss.add(snooze.dataset.toastSnooze);
        api('todo/snooze', { id: snooze.dataset.toastSnooze, minutes: 10 }).then((res) => {
          if (res.state) render(res.state);
          toast(res.ok ? '好，10 分钟后再提一次。' : (res.error || '没设置上。'));
        });
        return;
      }
      const toastDone = event.target.closest('[data-toast-done]');
      if (toastDone) {
        app.dismiss.add(toastDone.dataset.toastDone);
        api('todo/toggle', { id: toastDone.dataset.toastDone }).then((res) => {
          if (res.state) render(res.state);
          toast(res.message || '完成了。');
        });
        return;
      }
      const toastClose = event.target.closest('[data-toast-close]');
      if (toastClose) {
        app.dismiss.add(toastClose.dataset.toastClose);
        api('todo/dismiss', { id: toastClose.dataset.toastClose }).then((res) => {
          if (res.state) render(res.state);
        });
        return;
      }
      // 鱼塘
      const sell = event.target.closest('[data-sell]');
      if (sell) { fishingAction('fish/sell', { fish_id: sell.dataset.sell }); return; }
      const release = event.target.closest('[data-release]');
      if (release) { fishingAction('fish/release', { fish_id: release.dataset.release }); return; }
      const tankAdd = event.target.closest('[data-tank-add]');
      if (tankAdd) { fishingAction('fish/tank_add', { fish_id: tankAdd.dataset.tankAdd }); return; }
      const tankRemove = event.target.closest('[data-tank-remove]');
      if (tankRemove) { fishingAction('fish/tank_remove', { index: Number(tankRemove.dataset.tankRemove) }); return; }
      const buyTreat = event.target.closest('[data-buy-treat]');
      if (buyTreat) {
        buyTreat.disabled = true;
        farmAction('pet/buy_treat', { id: buyTreat.dataset.buyTreat })
          .finally(() => { if (!$('#sheet-modal').hidden) shopSheet(); });
        return;
      }
      const feedTreat = event.target.closest('[data-feed-treat]');
      if (feedTreat) {
        feedTreat.disabled = true;
        farmAction('pet/feed', { type: 'treat', id: feedTreat.dataset.feedTreat })
          .finally(() => { if (!$('#sheet-modal').hidden) storeSheet(); });
        return;
      }
      // 小卖部 / 仓库
      const buySeed = event.target.closest('[data-buy-seed]');
      if (buySeed) {
        farmAction('farm/buy_seed', { crop_id: buySeed.dataset.buySeed, count: Number(buySeed.dataset.count || 1) })
          .then(() => { if (!$('#sheet-modal').hidden) shopSheet(); });
        return;
      }
      const sellCrop = event.target.closest('[data-sell-crop]');
      if (sellCrop) {
        farmAction('farm/sell', { crop_id: sellCrop.dataset.sellCrop, count: sellCrop.dataset.count ? Number(sellCrop.dataset.count) : null })
          .then(() => { if (!$('#sheet-modal').hidden) storeSheet(); });
        return;
      }
      const quietBtn = event.target.closest('[data-quiet]');
      if (quietBtn) {
        setQuiet(quietBtn.dataset.quiet, Number(quietBtn.dataset.minutes || 0));
        return;
      }
      const openQuiet = event.target.closest('[data-open-quiet]');
      if (openQuiet) {
        setQuiet('resume', 0);
        return;
      }
      const closeAll = event.target.closest('[data-toast-close-all]');
      if (closeAll) {
        // 全部关掉：逐条标记已提醒，但待办本身不动
        const due = ((app.state && app.state.reminders && app.state.reminders.due) || []);
        due.forEach((r) => {
          app.dismiss.add(r.id);
          api('todo/dismiss', { id: r.id }).catch(() => {});
        });
        app.reminderSignature = null;
        if (app.state) renderReminders(app.state);
        return;
      }
      const goto = event.target.closest('[data-goto-todos]');
      if (goto) {
        setPage('todos');
        return;
      }
      const more = event.target.closest('[data-more]');
      if (more) {
        handleMore(more.dataset.more);
        return;
      }
      // 点空白关掉浮层（但不要影响正常点击）
      if (!event.target.closest('#date-popover') && !event.target.closest('#date-trigger')) {
        if (!$('#date-popover').hidden && !event.target.closest('.date-popover')) $('#date-popover').hidden = true;
      }
      if (!event.target.closest('#reminder-popover') && !event.target.closest('#reminder-trigger')) {
        if (!$('#reminder-popover').hidden && !event.target.closest('.reminder-popover')) $('#reminder-popover').hidden = true;
      }
      if (!$('#more-menu').hidden && !event.target.closest('#more-menu') && event.target.id !== 'act-more') {
        $('#more-menu').hidden = true;
      }
    });

    $('#act-more').addEventListener('click', () => {
      updateWindowActions();
      $('#more-menu').hidden = !$('#more-menu').hidden;
    });

    $('#act-hide').addEventListener('click', async () => {
      const res = await hostCall('hide');
      if (res.ok) toast(res.message || '桌角收起来了，再点一次启动就能回来。');
      else toast('这个窗口暂时不支持收起。');
    });

    $('#act-top').addEventListener('click', async () => {
      // 窗口置顶是「宿主能力 + 设置」两件事一起生效
      if (!host.ready) { toast('当前窗口环境不支持置顶。'); return; }
      const settings = (app.state && app.state.settings) || {};
      const on = !settings.always_on_top;
      const apiRes = await api('settings/set', { key: 'always_on_top', value: on });
      if (!apiRes.ok) { toast(apiRes.error || '没设置上。'); return; }
      await hostCall('topmost', on);
      if (apiRes.state) render(apiRes.state);
      toast(on ? '已经置顶。' : '取消了置顶。');
    });

    $('#boot-retry').addEventListener('click', load);
    $('#failed-retry').addEventListener('click', load);
    $('#failed-open-data').addEventListener('click', () => api('data/open', {}));

    $('#ov-write').addEventListener('click', () => { setPage('notes'); $('#note-body').focus(); });
    $('#ov-quick').addEventListener('click', quickNote);
    $('#quick-save').addEventListener('click', quickNote);
    $('#quick-input').addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        $('#quick-capture').hidden = true;
        return;
      }
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        quickNote();
      }
    });
    $('#quick-input').addEventListener('input', () => {
      const length = $('#quick-input').value.trim().length;
      $('#quick-hint').textContent = length
        ? `${length} 字 · Ctrl+Enter 存下`
        : 'Esc 收起 · Ctrl+Enter 存下';
    });
    $('#note-new').addEventListener('click', noteNew);
    $('#note-new-2').addEventListener('click', noteNew);

    $('#note-body').addEventListener('input', () => {
      app.notes.dirty = true;
      $('#note-chars').textContent = `${$('#note-body').value.trim().length} 字`;
      clearTimeout(app.timers.note);
      app.timers.note = setTimeout(flushNote, 1200);
    });
    $('#note-title').addEventListener('input', () => {
      app.notes.dirty = true;
      clearTimeout(app.timers.note);
      app.timers.note = setTimeout(flushNote, 1200);
    });
    $('#note-body').addEventListener('blur', flushNote);
    $('#note-title').addEventListener('blur', flushNote);
    // 颜色圆点由 renderNoteColors() 动态生成并各自绑定，这里不再重复绑定
    $('#note-delete').addEventListener('click', async () => {
      if (!app.notes.selected) return;
      const res = await api('note/delete', { id: app.notes.selected });
      if (res.ok) {
        app.notes.selected = null;
        app.notes.dirty = false;
        render(res.state);
        toast(res.message, res.undo);
      } else {
        toast(res.error || '没删掉。');
      }
    });

    $('#todo-input').addEventListener('keydown', (event) => {
      if (event.key === 'Enter') { event.preventDefault(); addTodo(); }
    });
    $('#add-todo').addEventListener('click', addTodo);
    $$('.todo-meta .chip[data-priority]').forEach((b) => {
      b.addEventListener('click', () => { app.todos.priority = Number(b.dataset.priority); renderTodos(app.state || {}); });
    });
    $('#due-today').addEventListener('click', () => { app.todos.due = isoOf(new Date()); renderTodos(app.state || {}); });
    $('#due-tomorrow').addEventListener('click', () => {
      const d = new Date();
      d.setDate(d.getDate() + 1);
      app.todos.due = isoOf(d);
      renderTodos(app.state || {});
    });
    $('#date-trigger').addEventListener('click', (event) => {
      event.stopPropagation();
      if (!$('#date-popover').hidden) { $('#date-popover').hidden = true; return; }
      openDatePopover();
    });
    $('#prev-month').addEventListener('click', () => { calendarView.setMonth(calendarView.getMonth() - 1); renderCalendar(); });
    $('#next-month').addEventListener('click', () => { calendarView.setMonth(calendarView.getMonth() + 1); renderCalendar(); });
    $('#date-clear').addEventListener('click', () => { app.todos.due = null; $('#date-popover').hidden = true; renderTodos(app.state || {}); });
    $('#date-confirm').addEventListener('click', () => {
      app.todos.due = calendarPick ? isoOf(calendarPick) : null;
      $('#date-popover').hidden = true;
      renderTodos(app.state || {});
    });
    $('#reminder-trigger').addEventListener('click', (event) => {
      event.stopPropagation();
      if (!$('#reminder-popover').hidden) { $('#reminder-popover').hidden = true; return; }
      openReminderPopover();
    });
    $$('#time-chips .chip').forEach((b) => b.addEventListener('click', () => {
      $('#reminder-time').value = b.dataset.time;
      $$('#time-chips .chip').forEach((x) => x.classList.toggle('active', x === b));
      updateReminderHint(b.dataset.time);
    }));
    $('#reminder-time').addEventListener('input', () => {
      if ($('#reminder-time').value) updateReminderHint($('#reminder-time').value);
      $$('#time-chips .chip').forEach((x) => x.classList.remove('active'));
    });
    $('#reminder-confirm').addEventListener('click', () => {
      app.todos.remindTime = $('#reminder-time').value || '15:00';
      $('#reminder-popover').hidden = true;
      renderTodos(app.state || {});
    });
    $('#reminder-off').addEventListener('click', () => {
      app.todos.remindTime = '';
      $('#reminder-popover').hidden = true;
      renderTodos(app.state || {});
    });
    $$('#todo-tabs button').forEach((b) => b.addEventListener('click', () => {
      app.todos.filter = b.dataset.filter;
      renderTodos(app.state || {});
    }));

    // 农场
    $('#farm-plant-all').addEventListener('click', () => {
      const crop = $('#plant-crop').value;
      if (!crop) { shopSheet(); return; }
      farmAction('farm/plant_all', { crop_id: crop });
    });
    $('#farm-water-all').addEventListener('click', () => farmAction('farm/water_all'));
    $('#farm-harvest-all').addEventListener('click', () => farmAction('farm/harvest'));
    $('#open-shop').addEventListener('click', shopSheet);
    $('#open-store').addEventListener('click', storeSheet);
    $('#farm-buy-plot').addEventListener('click', () => farmAction('farm/buy_plot'));

    // 鱼塘
    $('#fish-cast').addEventListener('click', async () => {
      const res = await fishingAction('fish/cast');
      if (res && res.message) pondResult(res.message);
    });
    $('#fish-buy-bait').addEventListener('click', () => fishingAction('fish/buy_bait', { count: 1 }));
    $('#fish-sell-all').addEventListener('click', () => fishingAction('fish/sell_all'));

    // 设置
    Object.keys({
      't-morning-start': 1, 't-morning-end': 1, 't-lunch-start': 1,
      't-lunch-end': 1, 't-afternoon-start': 1, 't-afternoon-end': 1,
    }).forEach((id) => {
      const key = id.replace(/^t-/, '').replace(/-([a-z])/g, (m, c) => c.toUpperCase());
      document.getElementById(id).addEventListener('change', async () => {
        const value = document.getElementById(id).value;
        if (!value) return;
        const res = await api('settings/set', { key, value });
        if (res.ok && res.state) { render(res.state); toast('已保存。'); }
        else toast(res.error || '没保存上。');
      });
    });
    $$('#workdays .day').forEach((b) => b.addEventListener('click', async () => {
      const active = !b.classList.contains('active');
      const res = await api('settings/workday', { day: Number(b.dataset.day), active });
      if (res.ok && res.state) render(res.state);
      else toast(res.error || '没保存上。');
    }));
    $$('#theme-pills .pill').forEach((b) => b.addEventListener('click', async () => {
      const res = await api('settings/set', { key: 'theme', value: b.dataset.theme });
      if (res.ok && res.state) render(res.state);
      else toast(res.error || '没保存上。');
    }));
    $$('#font-pills .pill').forEach((b) => b.addEventListener('click', async () => {
      const res = await api('settings/set', { key: 'font', value: b.dataset.font });
      if (res.ok && res.state) render(res.state);
      else toast(res.error || '没保存上。');
    }));
    $$('[data-setting]').forEach((sw) => sw.addEventListener('click', async () => {
      const key = sw.dataset.setting;
      const on = !sw.classList.contains('on');
      const res = await api('settings/set', { key, value: on });
      if (res.ok && res.state) render(res.state);
      else toast(res.error || '没保存上。');
      if (key === 'always_on_top' && res.ok) await hostCall('topmost', on);
    }));
    $('#about-data').addEventListener('click', () => api('data/open', {}));

    // 安静入口
    $('#quiet-chip').addEventListener('click', quietSheet);
    $('#ov-quiet').addEventListener('click', quietSheet);

    // 小结：「收工，明天见」= 收起主窗口，不退出程序（退出在「更多」里）
    $('#summary-stay').addEventListener('click', () => { $('#summary-modal').hidden = true; });
    $('#summary-away').addEventListener('click', async () => {
      $('#summary-modal').hidden = true;
      const res = await hostCall('hide');
      if (res.ok) toast('收工。桌角收起来了，明天见。');
      else toast('今天先到这里。');
    });

    // 轻提示的撤销
    $('#toastbar-undo').addEventListener('click', async () => {
      if (!undoPayload) return;
      const res = await api('undo', { undo: undoPayload });
      if (res.ok) {
        if (res.state) render(res.state);
        toast(res.message || '已撤销。');
      } else {
        toast(res.error || '撤销没成功。');
      }
    });

    async function updatePetStatus() {
      const res = await api('pet/status');
      $('#pet-runtime-status').textContent = !res.ok ? '桌宠状态暂不可用' :
        !res.wanted ? '团子已收起' : res.drawn ? '团子窗口已绘制' :
        res.running ? '团子正在启动…' : '团子未启动 · 点上方找回';
    }
    $('#pet-recover-direct').addEventListener('click', async () => {
      const button = $('#pet-recover-direct'); button.disabled = true;
      try {
        const res = await hostCall('pet_recover');
        if (res.state) render(res.state);
        toast(res.ok ? '正在把团子放回屏幕右下角。' : '未能找回，请查看数据文件夹中的 pet-startup.log。');
        setTimeout(updatePetStatus, 1500);
      } finally { button.disabled = false; }
    });
    setInterval(updatePetStatus, 5000);
    setTimeout(updatePetStatus, 1500);
    $('#mood-toggle').addEventListener('click', () => {
      const options = $('#mood-options'); options.hidden = !options.hidden;
      $('#mood-toggle').setAttribute('aria-expanded', String(!options.hidden));
    });
    $('#mood-options').addEventListener('click', async event => {
      const button = event.target.closest('[data-mood]'); if (!button) return;
      const res = await api('mood/set', {value: button.dataset.mood});
      if (res.ok) {
        if (res.state) render(res.state);
        $('#mood-options').hidden = true;
        $('#mood-toggle').setAttribute('aria-expanded', 'false');
      } else toast(res.error || '没能保存，稍后再试。');
    });
    $('#sheet-close').addEventListener('click', closeSheet);
    $('#sheet-modal').addEventListener('click', (event) => { if (event.target.id === 'sheet-modal') closeSheet(); });
    $('#summary-modal').addEventListener('click', (event) => {
      if (event.target.id === 'summary-modal') $('#summary-modal').hidden = true;
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        closePopovers();
        $('#summary-modal').hidden = true;
      }
    });

    window.addEventListener('beforeunload', () => {
      if (app.notes.dirty) {
        const payload = JSON.stringify({
          id: app.notes.selected,
          title: $('#note-title').value,
          body: $('#note-body').value,
        });
        navigator.sendBeacon(`/api/note/save?token=${encodeURIComponent(TOKEN)}`, new Blob([payload], { type: 'application/json' }));
      }
    });
  }

  // ---------------------------------------------------------------- 动作
  async function toggleTodo(id) {
    const res = await api('todo/toggle', { id });
    if (res.ok) {
      if (res.state) render(res.state);
      toast(res.message, res.undo);
    } else {
      toast(res.error || '没跟上，再点一次试试。');
    }
  }

  async function deleteTodo(id) {
    const res = await api('todo/delete', { id });
    if (res.ok) {
      if (res.state) render(res.state);
      toast(res.message, res.undo);
    } else {
      toast(res.error || '没删掉。');
    }
  }

  async function noteNew() {
    const res = await api('note/add', {});
    if (res.ok) {
      app.notes.selected = res.selected;
      app.notes.dirty = false;
      setPage('notes');
      render(res.state);
      $('#note-body').focus();
    } else {
      toast(res.error || '没能新建便笺。');
    }
  }

  async function plotAction(index) {
    const farm = (app.state && app.state.farm) || { plots: [] };
    const plot = (farm.plots || [])[index];
    if (!plot) return;
    if (plot.state === 'ready') return farmAction('farm/harvest', { index });
    if (plot.state === 'growing') {
      if (plot.watered) { toast('这块已经浇过水了。'); return; }
      return farmAction('farm/water', { index });
    }
    const crop = $('#plant-crop').value;
    if (!crop) { shopSheet(); return; }
    return farmAction('farm/plant', { index, crop_id: crop });
  }

  async function fishingAction(action, body) {
    const res = await api(action, body || {});
    if (res.ok) {
      if (res.state) render(res.state);
      if (res.message) toast(res.message);
    } else {
      toast(res.error || '这一步没成功。');
      if (action === 'fish/cast' && res.error) pondResult(res.error);
    }
    return res;
  }

  async function setQuiet(mode, minutes) {
    const res = await api('quiet', { mode, minutes });
    if (res.ok) {
      if (res.state) render(res.state);
      toast(res.message || '');
      closeSheet();
    } else {
      toast(res.error || '没设置上。');
    }
  }

  async function togglePet() {
    const visible = app.state && app.state.pet && app.state.pet.visible;
    const res = await api(visible ? 'pet/hide' : 'pet/show', {});
    if (res.ok) {
      if (res.state) render(res.state);
      toast(res.message || '');
    } else {
      toast(res.error || '团子没出来。');
    }
  }

  async function handleMore(action) {
    $('#more-menu').hidden = true;
    if (action === 'summary') openSummary();
    if (action === 'quiet') quietSheet();
    if (action === 'pet') await togglePet();
    if (action === 'pet-recover') {
      const res = await hostCall('pet_recover');
      if (res.state) render(res.state);
      toast(res.ok ? '正在找回团子。' : '暂时没能找回团子，请重新启动桌角。');
    }
    if (action === 'open-data') api('data/open', {});
    if (action === 'hide') {
      const res = await hostCall('hide');
      if (res.ok) toast('桌角收起来了，再点一次启动就能回来。');
      else toast('这个窗口暂时不支持收起。');
    }
    if (action === 'quit') {
      // 不用原生 confirm（WebView2 里会卡住）：先变成两步确认
      if (app.confirmQuit) {
        app.confirmQuit = false;
        await hostCall('quit');
      } else {
        app.confirmQuit = true;
        toast('再点一次「退出桌角」就真的退出（提醒和桌宠会一起停）。');
        setTimeout(() => { app.confirmQuit = false; }, 5000);
      }
    }
  }

  function openSummary() {
    if (!app.state) return;
    const summary = app.state.summary || {};
    $('#summary-kicker').textContent = `TODAY · ${(app.state.day || '').split(' · ')[0]}`;
    $('#summary-done').textContent = summary.done || 0;
    $('#summary-harvest').textContent = summary.harvest || 0;
    $('#summary-pats').textContent = summary.pats || 0;
    $('#summary-quote').textContent = summary.note || '今天先到这里，也可以。';
    $('#summary-modal').hidden = false;
    api('summary/opened', {});
  }

  // ---------------------------------------------------------------- 在线陪伴
  // 独立一页：状态说人话，不夸大（开关状态不等于办公软件的真实在线状态）
  function renderNudge(data) {
    const on = Boolean((data.settings || {}).keepalive_v2);
    const quiet = Boolean((data.quiet || {}).active);
    const dot = $('#nudge-dot');
    const state = $('#nudge-state');
    const detail = $('#nudge-detail');
    if (!dot || !state) return;
    dot.classList.toggle('on', on);
    state.textContent = on ? '已开启' : '已关闭';
    const parts = [];
    if (on) {
      parts.push('功能已开启，空闲时生效');
    } else {
      parts.push('当前不执行鼠标移动');
    }
    if (quiet) parts.push(' · 安静模式不影响这一项');
    detail.textContent = parts.join('');
  }

  // ---------------------------------------------------------------- 宿主桥
  // pywebview 的能力都收在 host.js 的 ZhuoJiaoHost 里；这里只负责「有没有」和「能不能点」。
  const host = { ready: false };

  function detectHost() {
    if (host.ready) return;
    const bridge = window.ZhuoJiaoHost;
    if (!bridge || !bridge.available()) return;
    host.ready = true;
    document.body.dataset.host = 'webview2';
    updateWindowActions();
  }

  async function hostCall(name, ...args) {
    const bridge = window.ZhuoJiaoHost;
    if (!bridge) return { ok: false, reason: 'no-host' };
    return bridge.call(name, ...args);
  }

  // 没有宿主能力时按钮明确禁用并给出说明，不做「点了没反应」的死按钮
  function updateWindowActions() {
    const top = $('#act-top');
    const hide = $('#act-hide');
    if (top) {
      top.disabled = !host.ready;
      top.title = host.ready ? '置顶' : '当前窗口不支持置顶';
    }
    if (hide) {
      hide.disabled = !host.ready;
      hide.title = host.ready ? '隐藏' : '当前窗口不支持隐藏';
    }
  }

  window.addEventListener('pywebviewready', detectHost);
  setTimeout(detectHost, 300);
  setTimeout(detectHost, 1200);

  window.addEventListener('error', (event) => {
    (window.__zhuojiaoErrors = window.__zhuojiaoErrors || []).push(String(event.message || event));
  });
  window.addEventListener('unhandledrejection', (event) => {
    (window.__zhuojiaoErrors = window.__zhuojiaoErrors || []).push('promise: ' + String(event.reason));
  });

  // ---------------------------------------------------------------- 启动
  bind();
  load();
})();
