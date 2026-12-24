(() => {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html !== undefined) n.innerHTML = html;
    return n;
  };
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ---------- icons ----------
  const ICON_PATHS = {
    home: '<path d="M4 11l8-6.5 8 6.5"/><path d="M6 10v9h12v-9"/>',
    vault: '<rect x="3.5" y="5" width="17" height="14" rx="3"/><circle cx="12" cy="12" r="2.4"/><path d="M12 9.6V7.5M12 14.4v2.1"/>',
    calendar: '<rect x="3.5" y="5" width="17" height="15" rx="3"/><path d="M3.5 10h17M8 3.5v3M16 3.5v3"/>',
    bin: '<path d="M5 7h14M9 7V4.5h6V7M7 7l1 12.5h8L17 7"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 00.3 1.9l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.9-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.9.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.9 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.9l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.9.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.9-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.9V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0013 0M12 17.5V21M8.5 21h7"/>',
    spark: '<path d="M12 3l1.9 5.6L19.5 10l-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.4L12 3z"/>',
    back: '<path d="M15 5l-7 7 7 7"/>',
    left: '<path d="M14.5 6l-6 6 6 6"/>',
    right: '<path d="M9.5 6l6 6-6 6"/>',
    down: '<path d="M6 9.5l6 6 6-6"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    circle: '<circle cx="12" cy="12" r="7"/>',
    edit: '<path d="M4 20h4l11-11-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>',
    trash: '<path d="M4.5 7h15M9.5 7V4.5h5V7M7 7l1 13h8l1-13"/>',
    close: '<path d="M6 6l12 12M18 6L6 18"/>',
    logout: '<path d="M10 4H5v16h5M14 8l4 4-4 4M18 12H9"/>',
    restore: '<path d="M4 10a8 8 0 1114 5"/><path d="M4 5v5h5"/>',
    bell: '<path d="M6 16V11a6 6 0 1112 0v5l1.5 2h-15L6 16z"/><path d="M10 21a2 2 0 004 0"/>',
    note: '<path d="M5 4h10l4 4v12H5z"/><path d="M9 12h6M9 16h4"/>',
    folder: '<path d="M3.5 6.5h6l2 2h9v10h-17z"/>',
    clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4.5l3 2"/>',
    bolt: '<path d="M13 3L5 13.5h6L10 21l8-10.5h-6L13 3z"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    todo: '<rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M8 12l2.7 2.7L16 9.4"/>',
    palette: '<circle cx="12" cy="12" r="8.5"/><circle cx="9" cy="10" r="1.2"/><circle cx="14" cy="9" r="1.2"/><circle cx="15.5" cy="14" r="1.2"/>',
    layers: '<path d="M12 4l8 4-8 4-8-4 8-4z"/><path d="M4 12l8 4 8-4M4 16l8 4 8-4"/>',
    user: '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20a7 7 0 0114 0"/>',
    google: '<path d="M21.6 12.2c0-.7-.1-1.4-.2-2H12v3.9h5.4a4.6 4.6 0 01-2 3v2.5h3.2c1.9-1.8 3-4.3 3-7.4z" fill="#4285F4"/><path d="M12 22c2.7 0 5-.9 6.6-2.4l-3.2-2.5c-.9.6-2 1-3.4 1-2.6 0-4.8-1.8-5.6-4.1H3.1v2.6A10 10 0 0012 22z" fill="#34A853"/><path d="M6.4 14a6 6 0 010-3.8V7.6H3.1a10 10 0 000 8.9L6.4 14z" fill="#FBBC05"/><path d="M12 5.9c1.5 0 2.8.5 3.8 1.5l2.9-2.9A10 10 0 003.1 7.6L6.4 10a6 6 0 015.6-4.1z" fill="#EA4335"/>',
  };
  function icon(name, size = 16, stroke = 1.7) {
    const content = ICON_PATHS[name] || '';
    if (name === 'google') return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true">${content}</svg>`;
    return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${stroke}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${content}</svg>`;
  }

  // ---------- constants ----------
  const NAV = [
    ['home', 'Home', 'home'],
    ['vault', 'Vault', 'vault'],
    ['bin', 'Bin', 'bin'],
  ];
  const TITLES = { home: 'Home', vault: 'Vault', calendar: 'Calendar', bin: 'Bin', settings: 'Settings' };
  const ACCENTS = [
    { value: 'emerald', label: 'Emerald', swatch: '#22e3a6' },
    { value: 'cyan', label: 'Cyan', swatch: '#22d3ee' },
    { value: 'blue', label: 'Blue', swatch: '#4f8cff' },
    { value: 'violet', label: 'Violet', swatch: '#a78bfa' },
    { value: 'magenta', label: 'Magenta', swatch: '#f472d0' },
    { value: 'pink', label: 'Pink', swatch: '#ff6fa5' },
    { value: 'orange', label: 'Orange', swatch: '#ff9a4d' },
    { value: 'amber', label: 'Amber', swatch: '#ffc857' },
    { value: 'lime', label: 'Lime', swatch: '#b6f24a' },
    { value: 'red', label: 'Red', swatch: '#ff6b6b' },
  ];
  const BG_LABELS = {
    aurora: 'Aurora', mesh: 'Mesh', ocean: 'Ocean', sunset: 'Sunset', neon: 'Neon',
    cosmos: 'Cosmos', forest: 'Forest', ember: 'Ember', candy: 'Candy', grid: 'Grid',
    stripes: 'Stripes', tide: 'Tide', glow: 'Glow', plain: 'Plain', custom: 'Custom image',
  };

  const state = {
    data: null,
    view: 'home',
    search: '',
    vault: { kind: 'all', status: 'open', folder: 'all', category: 'all', priority: 'all', sort: 'smart' },
    calMonth: new Date(),
    calSelected: new Date(),
    assistantOpen: false,
    liveHidden: false,
  };

  function defaultAppearance() {
    return { mode: 'dark', accent: 'emerald', bg: 'aurora', customBg: '', radius: 'medium' };
  }

  function appearance() {
    return { ...defaultAppearance(), ...(state.data?.settings?.appearance || {}) };
  }

  function applyAppearance(a) {
    const root = document.documentElement;
    const mode = a.mode === 'light' || a.mode === 'dark' ? a.mode : (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
    root.dataset.theme = mode;
    root.dataset.accent = ACCENTS.some((x) => x.value === a.accent) ? a.accent : 'emerald';
    root.dataset.bg = BG_LABELS[a.bg] ? a.bg : 'aurora';
    root.dataset.radius = a.radius || 'medium';
    if (a.customBg) root.style.setProperty('--custom-bg', `url("${a.customBg.replace(/"/g, '%22')}")`);
    else root.style.removeProperty('--custom-bg');
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', mode === 'light' ? '#f4f1ea' : '#08090b');
    try { localStorage.setItem('clera.appearance', JSON.stringify(a)); } catch {}
  }

  // ---------- api ----------
  async function api(path, opts = {}) {
    const res = await fetch(path, {
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      ...opts,
    });
    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try { const d = await res.json(); if (d && d.error) msg = d.error; } catch {}
      const err = new Error(msg);
      err.status = res.status;
      throw err;
    }
    return res.json();
  }

  // ---------- utils ----------
  let toastTimer;
  function toast(msg) {
    let t = $('.toast');
    if (!t) { t = el('div', 'toast'); document.body.appendChild(t); }
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), 2600);
  }

  const pad = (n) => String(n).padStart(2, '0');
  function fmtDay(iso) {
    if (!iso) return '';
    const d = new Date(iso), now = new Date();
    if (isNaN(d)) return '';
    const same = (a, b) => a.toDateString() === b.toDateString();
    if (same(d, now)) return 'Today';
    const tm = new Date(now); tm.setDate(now.getDate() + 1);
    if (same(d, tm)) return 'Tomorrow';
    const ym = new Date(now); ym.setDate(now.getDate() - 1);
    if (same(d, ym)) return 'Yesterday';
    return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
  }
  function fmtTime(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    return isNaN(d) ? '' : d.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });
  }
  function fmtDateTime(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    return isNaN(d) ? '' : `${fmtDay(iso)}, ${fmtTime(iso)}`;
  }
  function isToday(iso) { return !!iso && new Date(iso).toDateString() === new Date().toDateString(); }
  function relative(iso) {
    const d = new Date(iso), diff = d - Date.now(), abs = Math.abs(diff), m = Math.round(abs / 60000);
    if (m < 1) return 'now';
    if (m < 60) return diff > 0 ? `in ${m}m` : `${m}m ago`;
    const h = Math.round(m / 60);
    if (h < 24) return diff > 0 ? `in ${h}h` : `${h}h ago`;
    const dd = Math.round(h / 24);
    return diff > 0 ? `in ${dd}d` : `${dd}d ago`;
  }
  function itemWhen(it) { return it.dueAt || it.calendarAt || it.reminderAt || null; }
  function isOverdue(it) { return it.kind === 'todo' && !it.completed && it.dueAt && new Date(it.dueAt) < new Date(); }

  // ---------- boot / auth ----------
  async function boot() {
    try {
      const saved = localStorage.getItem('clera.appearance');
      if (saved) { try { applyAppearance({ ...defaultAppearance(), ...JSON.parse(saved) }); } catch {} }
      state.data = await api('/api/bootstrap');
      applyAppearance(appearance());
      renderShell();
      startReminderLoop();
      const params = new URLSearchParams(location.search);
      const g = params.get('google');
      if (g) {
        toast(g === 'connected' ? 'Google Calendar connected' : 'Google Calendar connection failed');
        history.replaceState(null, '', location.pathname);
      }
    } catch (err) {
      if (err.status === 401) renderSignIn();
      else {
        document.getElementById('root').innerHTML = `<div class="boot"><span>${esc(err.message)}</span><button class="btn primary" id="bootRetry">Retry</button></div>`;
        const retry = $('#bootRetry');
        if (retry) retry.onclick = () => location.reload();
      }
    }
  }

  function renderSignIn() {
    document.getElementById('root').innerHTML = `
      <div class="signin">
        <div class="signin-card surface">
          <div class="brand-mark"><span></span></div>
          <h1>Clera</h1>
          <p>Your private space for notes, todos, reminders and calendar.</p>
          <a class="btn primary google" href="/api/auth/google">${icon('google', 18)}<span>Continue with Google</span></a>
          <span class="signin-foot">Each account has its own private workspace.</span>
        </div>
      </div>`;
  }

  async function logout() {
    try { await api('/api/auth/logout', { method: 'POST' }); } catch {}
    state.data = null;
    $$('.live,.assistant,.toast,.modal-backdrop,.popover').forEach((n) => n.remove());
    renderSignIn();
  }

  async function refresh() {
    try {
      state.data = await api('/api/bootstrap');
      applyAppearance(appearance());
      renderShell();
    } catch (err) {
      if (err.status === 401) renderSignIn();
      else toast(err.message);
    }
  }

  function countsNow() {
    const d = state.data, items = d.items;
    return {
      vault: items.filter((i) => i.kind === 'todo' && !i.completed).length,
      calendar: items.filter((i) => i.calendarAt && !i.completed && new Date(i.calendarAt) >= new Date()).length,
      bin: d.bin.length,
    };
  }

  // ---------- reminders ----------
  let reminderTimer = null;
  function startReminderLoop() {
    if (reminderTimer) clearInterval(reminderTimer);
    const check = () => {
      if (!state.data) return;
      let fired = [];
      try { fired = JSON.parse(localStorage.getItem('clera.reminded') || '[]'); } catch {}
      const now = Date.now();
      const due = state.data.items.filter((i) => !i.completed && i.reminderAt && !fired.includes(i.id) && new Date(i.reminderAt).getTime() <= now && new Date(i.reminderAt).getTime() > now - 24 * 3600 * 1000);
      if (!due.length) return;
      for (const item of due) {
        fired.push(item.id);
        if ('Notification' in window && Notification.permission === 'granted') new Notification('Clera reminder', { body: item.title, tag: item.id });
        toast(`Reminder: ${item.title}`);
      }
      try { localStorage.setItem('clera.reminded', JSON.stringify(fired.slice(-300))); } catch {}
    };
    check();
    reminderTimer = setInterval(check, 20000);
  }

  // ---------- shell ----------
  function renderShell() {
    const d = state.data;
    const root = document.getElementById('root');
    root.innerHTML = `
      <div class="shell">
        <aside class="sidebar surface">
          <div class="brand">
            <div class="brand-mark"><span></span></div>
            <div><div class="brand-name">Clera</div><div class="brand-sub">Personal space</div></div>
          </div>
          <nav class="nav" id="nav"></nav>
          <div class="sidebar-footer">
            <button class="nav-item" id="settingsBtn" data-view="settings"><span class="ico">${icon('settings', 16)}</span><span>Settings</span></button>
            <div class="user-row">
              ${d.user.picture ? `<img class="avatar" src="${esc(d.user.picture)}" referrerpolicy="no-referrer" alt=""/>` : `<span class="avatar fallback">${esc((d.user.name || d.user.email || '?').slice(0, 1).toUpperCase())}</span>`}
              <div class="user-info"><span class="user-name">${esc(d.user.name || 'Account')}</span><span class="user-email">${esc(d.user.email)}</span></div>
            </div>
          </div>
        </aside>
        <main class="main">
          <header class="topbar surface" id="topbar">
            <button class="mic-bar" id="micBtn" title="Voice capture">${icon('mic', 18)}<span>Tap to talk</span></button>
            <button class="mic-stop" id="stopBtn" title="Stop" style="display:none">${icon('stop', 13)}<span>Stop</span></button>
          </header>
          <div class="content" id="content"></div>
          <nav class="mobile-nav surface" id="mobileNav"></nav>
        </main>
      </div>`;

    const counts = countsNow();
    const nav = $('#nav');
    for (const [id, label, ic] of NAV) {
      const b = el('button', `nav-item ${state.view === id ? 'active' : ''}`,
        `<span class="ico">${icon(ic, 16)}</span><span>${label}</span>${counts[id] ? `<span class="nav-count">${counts[id]}</span>` : ''}`);
      b.dataset.view = id;
      b.onclick = () => navigate(id);
      nav.appendChild(b);
    }
    const mnav = $('#mobileNav');
    for (const [id, label, ic] of NAV) {
      const b = el('button', state.view === id ? 'active' : '', `<span class="ico">${icon(ic, 18)}</span><span>${label}</span>`);
      b.dataset.view = id;
      b.onclick = () => navigate(id);
      mnav.appendChild(b);
    }
    {
      const b = el('button', state.view === 'settings' ? 'active' : '', `<span class="ico">${icon('settings', 18)}</span><span>Settings</span>`);
      b.dataset.view = 'settings';
      b.onclick = () => navigate('settings');
      mnav.appendChild(b);
    }
    $('#settingsBtn').onclick = () => navigate('settings');
    $('#micBtn').onclick = toggleVoice;
    $('#stopBtn').onclick = stopVoice;
    renderView();
  }

  function updateNavState() {
    const counts = countsNow();
    $$('#nav .nav-item[data-view]').forEach((b) => {
      b.classList.toggle('active', b.dataset.view === state.view);
      const n = counts[b.dataset.view] || 0;
      const c = b.querySelector('.nav-count');
      if (c) { c.textContent = n; c.style.display = n ? '' : 'none'; }
      else if (n > 0) b.appendChild(Object.assign(el('span', 'nav-count'), { textContent: n }));
    });
    $('#settingsBtn')?.classList.toggle('active', state.view === 'settings');
    $$('#mobileNav button').forEach((b) => b.classList.toggle('active', b.dataset.view === state.view));
  }

  function navigate(view) {
    if (view === 'calendar') view = 'home';
    if (!TITLES[view] || !['home', 'vault', 'bin', 'settings'].includes(view)) view = 'home';
    state.view = view;
    closeDropdowns();
    updateNavState();
    renderView();
    const content = $('#content');
    if (content) content.scrollTop = 0;
  }

  function renderView() {
    if (!state.data) return;
    const content = $('#content');
    if (!content) return;
    content.innerHTML = '';
    const views = { home: viewHome, vault: viewVault, bin: viewBin, settings: viewSettings };
    (views[state.view] || viewHome)(content);
  }

  // ---------- custom controls ----------
  function closeDropdowns() {
    $$('.dropdown.open').forEach((x) => x.classList.remove('open'));
    $$('.dropdown.open .dropdown-btn').forEach((b) => b.setAttribute('aria-expanded', 'false'));
    $$('.dropdown-menu').forEach((m) => m.remove());
  }

  function dropdownEl(options, value, onChange, opts = {}) {
    const wrap = el('div', 'dropdown');
    let current = options.find((o) => o.value === value) || options[0];
    let menu = null, items = [], activeIdx = 0;

    const label = el('span', 'dd-label');
    const chev = el('span', 'dd-chev', icon('down', 12));
    const btn = el('button', `dropdown-btn ${opts.small ? 'small' : ''}`);
    btn.type = 'button';
    btn.setAttribute('aria-haspopup', 'listbox');
    btn.setAttribute('aria-expanded', 'false');
    btn.append(label, chev);
    wrap.appendChild(btn);

    function setLabel() { label.textContent = (current || {}).label || 'Select'; }
    setLabel();

    function close() {
      wrap.classList.remove('open');
      btn.setAttribute('aria-expanded', 'false');
      if (menu) { menu.remove(); menu = null; items = []; }
    }

    function positionMenu() {
      if (!menu) return;
      const rect = btn.getBoundingClientRect();
      const mw = Math.min(260, Math.max(rect.width, 180));
      menu.style.width = `${mw}px`;
      const left = Math.min(Math.max(8, rect.left), window.innerWidth - mw - 8);
      const maxH = Math.min(320, window.innerHeight - 24);
      menu.style.maxHeight = `${maxH}px`;
      const mh = menu.scrollHeight;
      const below = window.innerHeight - rect.bottom - 10;
      const openUp = below < mh && rect.top > below;
      menu.style.left = `${left}px`;
      menu.style.top = openUp ? `${Math.max(8, rect.top - Math.min(mh, maxH) - 6)}px` : `${rect.bottom + 6}px`;
    }

    function highlight(i) {
      if (!items.length) return;
      activeIdx = (i + items.length) % items.length;
      items.forEach((it, idx) => it.classList.toggle('kb-focus', idx === activeIdx));
      items[activeIdx].scrollIntoView({ block: 'nearest' });
    }

    function choose(o) {
      if (!o) return;
      current = o;
      setLabel();
      close();
      onChange(o.value);
    }

    function open() {
      closeDropdowns();
      wrap.classList.add('open');
      btn.setAttribute('aria-expanded', 'true');
      menu = el('div', 'dropdown-menu');
      menu.setAttribute('role', 'listbox');
      items = options.map((o) => {
        const it = el('button', `dropdown-item ${o.value === current.value ? 'selected' : ''}`);
        it.type = 'button';
        it.setAttribute('role', 'option');
        it.setAttribute('aria-selected', o.value === current.value ? 'true' : 'false');
        it.innerHTML = `<span>${o.swatch ? `<i class="swatch" style="background:${esc(o.swatch)}"></i>` : ''}${esc(o.label)}</span>${o.value === current.value ? icon('check', 12, 2.2) : ''}`;
        it.onclick = (e) => { e.stopPropagation(); choose(o); };
        menu.appendChild(it);
        return it;
      });
      document.body.appendChild(menu);
      positionMenu();
      highlight(Math.max(0, options.findIndex((o) => o.value === current.value)));
    }

    btn.onclick = (ev) => {
      ev.stopPropagation();
      if (wrap.classList.contains('open')) { close(); return; }
      open();
    };
    btn.onkeydown = (ev) => {
      const isOpen = wrap.classList.contains('open');
      if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        ev.preventDefault();
        if (!isOpen) { open(); return; }
        highlight(activeIdx + (ev.key === 'ArrowDown' ? 1 : -1));
      } else if (ev.key === 'Enter' || ev.key === ' ') {
        if (isOpen) { ev.preventDefault(); choose(options[activeIdx]); }
      } else if (ev.key === 'Escape' && isOpen) {
        ev.preventDefault();
        close();
      } else if (ev.key === 'Tab') {
        close();
      }
    };
    return wrap;
  }

  function segmented(options, value, onChange) {
    const wrap = el('div', 'segmented');
    for (const o of options) {
      const b = el('button', o.value === value ? 'active' : '', o.icon ? `${icon(o.icon, 13)}<span>${esc(o.label)}</span>` : esc(o.label));
      b.type = 'button';
      b.onclick = () => { $$('button', wrap).forEach((x) => x.classList.toggle('active', x === b)); onChange(o.value); };
      wrap.appendChild(b);
    }
    return wrap;
  }

  function confirmDialog({ title, text, confirm = 'Confirm', danger = false }) {
    return new Promise((resolve) => {
      const backdrop = el('div', 'modal-backdrop');
      const modal = el('div', 'modal small surface');
      modal.innerHTML = `
        <div class="panel-head"><div><h3>${esc(title)}</h3></div><button class="icon-btn" data-x>${icon('close', 15)}</button></div>
        <p class="note">${esc(text)}</p>
        <div class="actions"><button class="btn ghost" data-x>Cancel</button><button class="btn ${danger ? 'danger' : 'primary'}" data-ok>${esc(confirm)}</button></div>`;
      backdrop.appendChild(modal);
      document.body.appendChild(backdrop);
      const done = (v) => { backdrop.remove(); resolve(v); };
      $$('[data-x]', modal).forEach((b) => b.onclick = () => done(false));
      $('[data-ok]', modal).onclick = () => done(true);
      backdrop.onmousedown = (e) => { if (e.target === backdrop) done(false); };
      $('[data-ok]', modal).focus();
    });
  }

  // Custom date + time picker. Returns ISO or null.
  function openDateTimePicker(anchor, currentIso, onPick) {
    $$('.popover').forEach((p) => p.remove());
    const initial = currentIso ? new Date(currentIso) : new Date();
    let viewMonth = new Date(initial.getFullYear(), initial.getMonth(), 1);
    let picked = currentIso ? new Date(currentIso) : null;
    let hour = picked ? picked.getHours() : 9;
    let minute = picked ? picked.getMinutes() : 0;

    const pop = el('div', 'popover surface dt-picker');
    document.body.appendChild(pop);
    const rect = anchor.getBoundingClientRect();
    pop.style.left = `${Math.min(rect.left, window.innerWidth - 292)}px`;
    pop.style.top = `${Math.min(rect.bottom + 6, window.innerHeight - 380)}px`;

    function draw() {
      const y = viewMonth.getFullYear(), m = viewMonth.getMonth();
      const first = new Date(y, m, 1);
      const start = new Date(y, m, 1 - first.getDay());
      const days = Array.from({ length: 42 }, (_, i) => { const dd = new Date(start); dd.setDate(start.getDate() + i); return dd; });
      const selKey = picked ? picked.toDateString() : '';
      const todayKey = new Date().toDateString();
      pop.innerHTML = `
        <div class="dt-head">
          <button type="button" class="icon-btn" data-nav="-1">${icon('left', 14)}</button>
          <strong>${viewMonth.toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })}</strong>
          <button type="button" class="icon-btn" data-nav="1">${icon('right', 14)}</button>
        </div>
        <div class="dt-week">${['S', 'M', 'T', 'W', 'T', 'F', 'S'].map((d) => `<span>${d}</span>`).join('')}</div>
        <div class="dt-grid">${days.map((dd) => {
          const key = dd.toDateString();
          return `<button type="button" class="dt-day ${dd.getMonth() !== m ? 'muted' : ''} ${key === selKey ? 'selected' : ''} ${key === todayKey ? 'today' : ''}" data-day="${key}">${dd.getDate()}</button>`;
        }).join('')}</div>
        <div class="dt-time">
          <span class="dt-label">Time</span>
          <input type="number" min="0" max="23" value="${pad(hour)}" id="dtH" aria-label="Hour"/>
          <span>:</span>
          <input type="number" min="0" max="59" value="${pad(minute)}" id="dtM" aria-label="Minute"/>
        </div>
        <div class="dt-actions">
          <button type="button" class="btn ghost small" data-clear>Clear</button>
          <button type="button" class="btn primary small" data-done>Done</button>
        </div>`;
      $$('[data-nav]', pop).forEach((b) => b.onclick = () => { viewMonth = new Date(y, m + Number(b.dataset.nav), 1); draw(); });
      $$('.dt-day', pop).forEach((b) => b.onclick = () => {
        const dd = new Date(b.dataset.day);
        picked = new Date(dd.getFullYear(), dd.getMonth(), dd.getDate(), hour, minute);
        draw();
      });
      $('#dtH', pop).onchange = (e) => { hour = Math.max(0, Math.min(23, Number(e.target.value) || 0)); if (picked) picked.setHours(hour); };
      $('#dtM', pop).onchange = (e) => { minute = Math.max(0, Math.min(59, Number(e.target.value) || 0)); if (picked) picked.setMinutes(minute); };
      $('[data-clear]', pop).onclick = () => { pop.remove(); onPick(null); };
      $('[data-done]', pop).onclick = () => {
        if (!picked) picked = new Date(viewMonth.getFullYear(), viewMonth.getMonth(), new Date().getDate(), hour, minute);
        picked.setHours(hour, minute, 0, 0);
        pop.remove();
        onPick(picked.toISOString());
      };
    }
    draw();
    setTimeout(() => {
      const off = (e) => { if (!pop.contains(e.target) && e.target !== anchor) { pop.remove(); document.removeEventListener('mousedown', off); } };
      document.addEventListener('mousedown', off);
    }, 0);
  }

  document.addEventListener('pointerdown', (e) => {
    if (!e.target.closest('.dropdown') && !e.target.closest('.dropdown-menu')) closeDropdowns();
    if (!e.target.closest('.popover') && !e.target.closest('.dt-btn')) $$('.popover').forEach((p) => p.remove());
  }, true);
  window.addEventListener('scroll', (e) => {
    if (e.target && e.target.closest && e.target.closest('.dropdown-menu')) return;
    closeDropdowns();
  }, true);
  window.addEventListener('resize', () => closeDropdowns());
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeDropdowns();
      $$('.popover').forEach((p) => p.remove());
      $$('.modal-backdrop').forEach((m) => m.remove());
    }
    if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;
    if (e.key === '/') { e.preventDefault(); navigate('vault'); setTimeout(() => $('#vaultSearch')?.focus(), 0); }
    if (e.key.toLowerCase() === 'n') { e.preventDefault(); openItemModal('create'); }
  });

  // ---------- shared ui bits ----------
  function emptyEl(iconName, title, text) {
    return el('div', 'empty', `<div class="empty-ico">${icon(iconName, 18)}</div><strong>${esc(title)}</strong><span>${esc(text)}</span>`);
  }

  function panelHead(title, eyebrow, action) {
    return `<div class="panel-head"><div>${eyebrow ? `<div class="eyebrow">${esc(eyebrow)}</div>` : ''}<h3>${esc(title)}</h3></div>${action || ''}</div>`;
  }

  function tagHtml(item) {
    const out = [];
    if (item.dueAt) out.push(`<span class="tag ${isOverdue(item) ? 'amber' : 'soft'}">${icon('clock', 10)} ${esc(fmtDateTime(item.dueAt))}</span>`);
    if (item.reminderAt && !item.dueAt) out.push(`<span class="tag soft">${icon('bell', 10)} ${esc(fmtDateTime(item.reminderAt))}</span>`);
    if (item.category) out.push(`<span class="tag soft"><i class="swatch" style="background:${esc(item.category.color)}"></i>${esc(item.category.name)}</span>`);
    if (item.priority) out.push(`<span class="tag ${item.priority.name.toLowerCase() === 'high' ? 'amber' : 'soft'}">${esc(item.priority.name)}</span>`);
    if (item.folder) out.push(`<span class="tag soft">${icon('folder', 10)} ${esc(item.folder.name)}</span>`);
    for (const t of (item.tags || []).slice(0, 4)) out.push(`<span class="tag soft">#${esc(t)}</span>`);
    return out.length ? `<div class="tags">${out.join('')}</div>` : '';
  }

  function itemRow(item, opts = {}) {
    const row = el('div', `row ${item.completed ? 'done' : ''}`);
    const check = item.kind === 'todo'
      ? `<button class="check ${item.completed ? 'checked' : ''}" title="Toggle complete">${item.completed ? icon('check', 13, 2.2) : icon('circle', 14)}</button>`
      : `<span class="kind-ico">${icon('note', 13)}</span>`;
    const meta = [];
    if (item.dueAt) meta.push(`<span class="${isOverdue(item) ? 'overdue' : ''}">${esc(fmtDateTime(item.dueAt))}</span>`);
    else if (item.calendarAt) meta.push(`<span>${esc(fmtDateTime(item.calendarAt))}</span>`);
    if (item.reminderAt && item.reminderAt !== item.dueAt) meta.push(`<span>${icon('bell', 10)} ${esc(fmtDateTime(item.reminderAt))}</span>`);
    if (item.category) meta.push(`<span>${esc(item.category.name)}</span>`);
    if (item.folder) meta.push(`<span>${esc(item.folder.name)}</span>`);
    for (const t of (item.tags || []).slice(0, 3)) meta.push(`<span>#${esc(t)}</span>`);
    row.innerHTML = `${check}
      <div class="row-main">
        <span class="row-title">${esc(item.title)}</span>
        ${item.content && item.content !== item.title ? `<span class="row-sub">${esc(item.content.slice(0, 140))}</span>` : ''}
        ${meta.length ? `<span class="row-meta">${meta.join('')}</span>` : ''}
      </div>
      ${item.priority ? `<span class="tag ${item.priority.name.toLowerCase() === 'high' ? 'amber' : 'soft'} row-prio">${esc(item.priority.name)}</span>` : ''}
      <div class="row-actions"><button class="icon-btn edit" title="Edit">${icon('edit', 14)}</button><button class="icon-btn del" title="Delete">${icon('trash', 14)}</button></div>`;
    const cb = $('.check', row);
    if (cb) cb.onclick = () => completeItem(item, !item.completed);
    $('.edit', row).onclick = () => openItemModal('edit', item);
    $('.del', row).onclick = () => deleteItem(item);
    return row;
  }

  // ---------- home ----------
  function viewHome(root) {
    const d = state.data, items = d.items;
    const openTodos = items.filter((i) => i.kind === 'todo' && !i.completed);
    const today = items.filter((i) => !i.completed && (isToday(itemWhen(i)) || isToday(i.reminderAt)));
    const overdue = openTodos.filter(isOverdue);
    const completedToday = items.filter((i) => i.completed && isToday(i.completedAt)).length;

    const view = el('div', 'view');
    view.innerHTML = `
      <div class="stats">
        <div class="stat surface"><span class="stat-value">${openTodos.length}</span><span class="stat-label">Open todos</span></div>
        <div class="stat surface"><span class="stat-value">${today.length}</span><span class="stat-label">Today</span></div>
        <div class="stat surface"><span class="stat-value ${overdue.length ? 'amber-text' : ''}">${overdue.length}</span><span class="stat-label">Overdue</span></div>
        <div class="stat surface"><span class="stat-value">${completedToday}</span><span class="stat-label">Done today</span></div>
      </div>
      <div class="cal-layout" id="homeCal"></div>`;
    root.appendChild(view);
    drawCalendar($('#homeCal', view), items);
  }

  // ---------- calendar (rendered inside home) ----------
  function buildMonth(monthDate) {
    const y = monthDate.getFullYear(), m = monthDate.getMonth();
    const first = new Date(y, m, 1);
    const start = new Date(y, m, 1 - first.getDay());
    return Array.from({ length: 42 }, (_, i) => { const dd = new Date(start); dd.setDate(start.getDate() + i); return dd; });
  }

  function drawCalendar(layout, items) {
    const d = state.data;
    const calItems = items.filter((i) => i.calendarAt);
    const month = state.calMonth, selected = state.calSelected;
    layout.innerHTML = '';

    const left = el('section', 'panel surface calendar-panel');
    left.innerHTML = `
      <div class="cal-head">
        <div><div class="eyebrow">Schedule</div><h3>${month.toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })}</h3></div>
        <div class="cal-nav">
          <button class="icon-btn" id="prevM" title="Previous month">${icon('left', 15)}</button>
          <button class="btn ghost small" id="todayM">Today</button>
          <button class="icon-btn" id="nextM" title="Next month">${icon('right', 15)}</button>
        </div>
      </div>
      <div class="weekdays">${['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((x) => `<span>${x}</span>`).join('')}</div>
      <div class="month" id="monthGrid"></div>`;
    layout.appendChild(left);
    const grid = $('#monthGrid', left);
    const byKey = {};
    for (const it of calItems) {
      const dd = new Date(it.calendarAt);
      const k = `${dd.getFullYear()}-${dd.getMonth()}-${dd.getDate()}`;
      (byKey[k] = byKey[k] || []).push(it);
    }
    for (const dd of buildMonth(month)) {
      const k = `${dd.getFullYear()}-${dd.getMonth()}-${dd.getDate()}`;
      const evs = byKey[k] || [];
      const b = el('button', `day ${dd.getMonth() !== month.getMonth() ? 'muted' : ''} ${dd.toDateString() === selected.toDateString() ? 'selected' : ''} ${dd.toDateString() === new Date().toDateString() ? 'today' : ''}`,
        `<span class="day-num">${dd.getDate()}</span>${evs.length ? `<span class="dots">${evs.slice(0, 3).map(() => '<i></i>').join('')}</span>` : ''}`);
      b.onclick = () => { state.calSelected = dd; renderView(); };
      grid.appendChild(b);
    }
    $('#prevM', left).onclick = () => { state.calMonth = new Date(month.getFullYear(), month.getMonth() - 1, 1); renderView(); };
    $('#nextM', left).onclick = () => { state.calMonth = new Date(month.getFullYear(), month.getMonth() + 1, 1); renderView(); };
    $('#todayM', left).onclick = () => { state.calMonth = new Date(); state.calSelected = new Date(); renderView(); };

    const right = el('section', 'panel surface');
    const dayItems = calItems.filter((i) => new Date(i.calendarAt).toDateString() === selected.toDateString())
      .sort((a, b) => new Date(a.calendarAt) - new Date(b.calendarAt));
    const g = d.google || {};
    right.innerHTML = `
      ${panelHead(selected.toLocaleDateString('en-IN', { day: 'numeric', month: 'long' }), selected.toLocaleDateString('en-IN', { weekday: 'long' }), '<a class="btn ghost small" href="/api/export.ics" download><span>Export .ics</span></a>')}
      <div class="gstatus">
        ${g.connected
          ? `<span class="dot on"></span><span>Google Calendar connected${g.email ? ` (${esc(g.email)})` : ''}</span><button class="link-btn" id="gDisconnect">Disconnect</button>`
          : g.configured
            ? `<span class="dot"></span><span>Google Calendar not connected</span><button class="link-btn" id="gConnect">Connect</button>`
            : `<span class="dot"></span><span>Local calendar</span>`}
      </div>
      <div class="list" id="dayList"></div>`;
    layout.appendChild(right);
    const dl = $('#dayList', right);
    if (dayItems.length) {
      dayItems.forEach((it) => {
        const r = el('div', 'row');
        r.innerHTML = `
          <span class="evtime">${esc(fmtTime(it.calendarAt))}</span>
          <div class="row-main"><span class="row-title">${esc(it.title)}</span><span class="row-meta"><span>${it.kind === 'todo' ? 'Todo' : 'Note'}</span>${it.category ? `<span>${esc(it.category.name)}</span>` : ''}${it.completed ? '<span>Done</span>' : ''}</span></div>
          <div class="row-actions"><button class="icon-btn edit" title="Edit">${icon('edit', 14)}</button></div>`;
        $('.edit', r).onclick = () => openItemModal('edit', it);
        dl.appendChild(r);
      });
    } else dl.appendChild(emptyEl('calendar', 'Nothing on this day', 'Give any item a date or time to place it here.'));
    const gc = $('#gConnect', right);
    if (gc) gc.onclick = () => { location.href = '/api/google/auth'; };
    const gd = $('#gDisconnect', right);
    if (gd) gd.onclick = async () => {
      const ok = await confirmDialog({ title: 'Disconnect Google Calendar?', text: 'Future items will stay local only.', confirm: 'Disconnect', danger: true });
      if (!ok) return;
      try { await api('/api/google/disconnect', { method: 'POST' }); toast('Google Calendar disconnected'); await refresh(); } catch (e) { toast(e.message); }
    };
  }

  // ---------- vault ----------
  function viewVault(root) {
    const d = state.data, f = state.vault;
    const view = el('div', 'view');
    root.appendChild(view);

    const filter = el('div', 'filters surface');
    const searchWrap = el('div', 'search-field');
    searchWrap.innerHTML = `${icon('search', 15)}<input id="vaultSearch" type="search" placeholder="Search vault" value="${esc(state.search)}"/>`;
    filter.appendChild(searchWrap);
    const newBtn = el('button', 'btn primary small', `${icon('plus', 13)}<span>New</span>`);
    newBtn.onclick = () => openItemModal('create');
    filter.appendChild(newBtn);

    const kindSeg = segmented([
      { value: 'all', label: 'All' },
      { value: 'todo', label: 'Todos' },
      { value: 'note', label: 'Notes' },
    ], f.kind, (v) => { f.kind = v; draw(); });
    filter.appendChild(kindSeg);

    filter.appendChild(dropdownEl([
      { value: 'open', label: 'Open' },
      { value: 'done', label: 'Done' },
      { value: 'all', label: 'Everything' },
    ], f.status, (v) => { f.status = v; draw(); }));

    filter.appendChild(dropdownEl([{ value: 'all', label: 'All folders' }, ...d.folders.map((x) => ({ value: x.id, label: x.name, swatch: x.color }))], f.folder, (v) => { f.folder = v; draw(); }));
    filter.appendChild(dropdownEl([{ value: 'all', label: 'All categories' }, ...d.categories.map((x) => ({ value: x.id, label: x.name, swatch: x.color }))], f.category, (v) => { f.category = v; draw(); }));
    filter.appendChild(dropdownEl([{ value: 'all', label: 'All priorities' }, ...d.priorities.map((x) => ({ value: x.id, label: x.name, swatch: x.color }))], f.priority, (v) => { f.priority = v; draw(); }));
    filter.appendChild(dropdownEl([
      { value: 'smart', label: 'Smart order' },
      { value: 'due', label: 'By due date' },
      { value: 'created', label: 'Newest first' },
      { value: 'title', label: 'By title' },
    ], f.sort, (v) => { f.sort = v; draw(); }));
    view.appendChild(filter);

    const summary = el('div', 'vault-summary');
    view.appendChild(summary);
    const listWrap = el('div');
    view.appendChild(listWrap);

    const searchInput = $('#vaultSearch', filter);
    searchInput.oninput = () => { state.search = searchInput.value; draw(); };

    function draw() {
      listWrap.innerHTML = '';
      const q = state.search.trim().toLowerCase();
      let items = d.items.filter((i) => {
        if (f.kind !== 'all' && i.kind !== f.kind) return false;
        if (f.status === 'open' && i.completed) return false;
        if (f.status === 'done' && !i.completed) return false;
        if (f.folder !== 'all' && i.folderId !== f.folder) return false;
        if (f.category !== 'all' && i.categoryId !== f.category) return false;
        if (f.priority !== 'all' && i.priorityId !== f.priority) return false;
        if (q) {
          const hay = [i.title, i.content, i.category?.name, i.folder?.name, i.priority?.name, ...(i.tags || [])].join(' ').toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
      if (f.sort === 'due') items.sort((a, b) => new Date(itemWhen(a) || 9e15) - new Date(itemWhen(b) || 9e15));
      else if (f.sort === 'created') items.sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
      else if (f.sort === 'title') items.sort((a, b) => a.title.localeCompare(b.title));
      else items.sort((a, b) => {
        if (a.completed !== b.completed) return a.completed ? 1 : -1;
        const ad = itemWhen(a), bd = itemWhen(b);
        if (ad && bd) return new Date(ad) - new Date(bd);
        if (ad) return -1;
        if (bd) return 1;
        return new Date(b.createdAt) - new Date(a.createdAt);
      });

      summary.textContent = `${items.length} item${items.length === 1 ? '' : 's'}`;
      if (!items.length) {
        listWrap.appendChild(emptyEl('vault', 'Nothing matches', q ? 'Try a different search or filter.' : 'Create an item to fill your vault.'));
        return;
      }
      const openItems = items.filter((i) => !i.completed);
      const doneItems = items.filter((i) => i.completed);
      if (openItems.length) {
        const p = el('section', 'panel surface');
        const list = el('div', 'list');
        openItems.forEach((i) => list.appendChild(itemRow(i)));
        p.appendChild(list);
        listWrap.appendChild(p);
      }
      if (doneItems.length) {
        const sec = el('section', 'panel surface');
        const head = el('button', 'section-toggle', `<span>Completed (${doneItems.length})</span><span class="chev">${icon('down', 13)}</span>`);
        const list = el('div', 'list');
        doneItems.forEach((i) => list.appendChild(itemRow(i)));
        head.onclick = () => { const open = head.classList.toggle('open'); list.style.display = open ? 'flex' : 'none'; };
        sec.appendChild(head);
        sec.appendChild(list);
        listWrap.appendChild(sec);
      }
    }
    draw();
  }

  // ---------- bin ----------
  function viewBin(root) {
    const d = state.data;
    const bin = d.bin;
    const selected = new Set();
    const view = el('div', 'view');
    root.appendChild(view);
    const bar = el('div', 'filters surface');
    const selAll = el('button', 'btn ghost small');
    const delSel = el('button', 'btn ghost small danger');
    const empty = el('button', 'btn ghost small danger', `${icon('trash', 14)}<span>Empty bin</span>`);
    bar.appendChild(selAll);
    bar.appendChild(el('div', 'spacer'));
    bar.appendChild(delSel);
    bar.appendChild(empty);
    view.appendChild(bar);
    const listWrap = el('div');
    view.appendChild(listWrap);

    function updateButtons() {
      delSel.innerHTML = `${icon('trash', 14)}<span>Delete selected${selected.size ? ` (${selected.size})` : ''}</span>`;
      delSel.disabled = !selected.size;
      selAll.innerHTML = `${icon('check', 14)}<span>${bin.length && selected.size === bin.length ? 'Clear selection' : 'Select all'}</span>`;
      selAll.disabled = !bin.length;
      empty.disabled = !bin.length;
    }
    function draw() {
      listWrap.innerHTML = '';
      if (!bin.length) { listWrap.appendChild(emptyEl('bin', 'Bin is empty', 'Deleted items appear here before permanent removal.')); return; }
      const p = el('section', 'panel surface');
      const list = el('div', 'list');
      bin.forEach((it) => {
        const checked = selected.has(it.id);
        const r = el('div', `row ${checked ? 'selected' : ''}`);
        r.innerHTML = `
          <button class="checkbox ${checked ? 'checked' : ''}">${checked ? icon('check', 11, 2.4) : ''}</button>
          <div class="row-main"><span class="row-title">${esc(it.title)}</span><span class="row-meta"><span>${it.kind === 'todo' ? 'Todo' : 'Note'}</span><span>deleted ${it.deletedAt ? esc(relative(it.deletedAt)) : ''}</span></span></div>
          <div class="row-actions"><button class="icon-btn restore" title="Restore">${icon('restore', 14)}</button><button class="icon-btn danger purge" title="Delete permanently">${icon('trash', 14)}</button></div>`;
        $('.checkbox', r).onclick = () => { if (selected.has(it.id)) selected.delete(it.id); else selected.add(it.id); draw(); updateButtons(); };
        $('.restore', r).onclick = async () => { try { await api(`/api/items/${it.id}/restore`, { method: 'POST' }); toast('Restored'); await refresh(); } catch (e) { toast(e.message); } };
        $('.purge', r).onclick = async () => {
          const ok = await confirmDialog({ title: 'Delete permanently?', text: `"${it.title}" cannot be recovered.`, confirm: 'Delete', danger: true });
          if (!ok) return;
          try { await api('/api/bin/purge', { method: 'POST', body: JSON.stringify({ ids: [it.id] }) }); toast('Deleted permanently'); await refresh(); } catch (e) { toast(e.message); }
        };
        list.appendChild(r);
      });
      p.appendChild(list);
      listWrap.appendChild(p);
    }
    selAll.onclick = () => { if (selected.size === bin.length) selected.clear(); else bin.forEach((i) => selected.add(i.id)); draw(); updateButtons(); };
    delSel.onclick = async () => {
      if (!selected.size) return;
      const n = selected.size;
      const ok = await confirmDialog({ title: 'Delete permanently?', text: `${n} item${n === 1 ? '' : 's'} cannot be recovered.`, confirm: 'Delete', danger: true });
      if (!ok) return;
      try { await api('/api/bin/purge', { method: 'POST', body: JSON.stringify({ ids: [...selected] }) }); toast(`Deleted ${n} item${n === 1 ? '' : 's'}`); await refresh(); } catch (e) { toast(e.message); }
    };
    empty.onclick = async () => {
      const ok = await confirmDialog({ title: 'Empty bin?', text: 'All items in the bin will be deleted permanently.', confirm: 'Empty bin', danger: true });
      if (!ok) return;
      try { await api('/api/bin/empty', { method: 'POST' }); toast('Bin emptied'); await refresh(); } catch (e) { toast(e.message); }
    };
    draw();
    updateButtons();
  }

  // ---------- settings ----------
  function viewSettings(root) {
    const d = state.data;
    const view = el('div', 'view');
    root.appendChild(view);
    let cur = { ...appearance() };
    let saveTimer = null;
    let pendingPatch = {};

    function persist(patch) {
      Object.assign(pendingPatch, patch);
      clearTimeout(saveTimer);
      saveTimer = setTimeout(async () => {
        const body = pendingPatch;
        pendingPatch = {};
        try {
          const res = await api('/api/settings', { method: 'PATCH', body: JSON.stringify({ appearance: body }) });
          if (state.data) {
            state.data.settings = { ...(state.data.settings || {}), ...res, appearance: { ...(state.data.settings?.appearance || {}), ...(res?.appearance || {}) } };
          }
        } catch (e) { toast(e.message); }
      }, 100);
    }
    function saveAppearance(patch) {
      cur = { ...cur, ...patch };
      applyAppearance(cur);
      persist(patch);
    }

    // Appearance
    const appSec = el('section', 'panel surface settings-panel');
    appSec.innerHTML = `
      <div class="panel-head"><div><div class="eyebrow">Appearance</div><h3>Look and feel</h3></div></div>
      <div class="setting-block">
        <div class="setting-label">Theme</div>
        <div class="theme-cards" id="themeCards"></div>
      </div>
      <div class="setting-block">
        <div class="setting-label">Accent</div>
        <div class="accent-grid" id="accentGrid"></div>
      </div>
      <div class="setting-block">
        <div class="setting-label">Corners</div>
        <div id="cornerSeg"></div>
      </div>
      <div class="setting-block">
        <div class="setting-label">Background</div>
        <div class="bg-grid" id="bgGrid"></div>
        <div id="bgCustom"></div>
      </div>`;
    view.appendChild(appSec);

    const themeHost = $('#themeCards', appSec);
    [['dark', 'Dark'], ['light', 'Light']].forEach(([val, label]) => {
      const b = el('button', `theme-card ${cur.mode === val ? 'active' : ''}`, `<span class="theme-thumb ${val}"></span><span>${label}</span>`);
      b.type = 'button';
      b.onclick = () => {
        $$('.theme-card', themeHost).forEach((x) => x.classList.toggle('active', x === b));
        saveAppearance({ mode: val });
      };
      themeHost.appendChild(b);
    });

    const accentHost = $('#accentGrid', appSec);
    ACCENTS.forEach((a) => {
      const b = el('button', `accent-btn ${cur.accent === a.value ? 'active' : ''}`, `<i class="accent-dot" style="background:${a.swatch}"></i><span>${esc(a.label)}</span>`);
      b.type = 'button';
      b.title = a.label;
      b.onclick = () => {
        $$('.accent-btn', accentHost).forEach((x) => x.classList.toggle('active', x === b));
        saveAppearance({ accent: a.value });
      };
      accentHost.appendChild(b);
    });

    $('#cornerSeg', appSec).appendChild(segmented([
      { value: 'sharp', label: 'Sharp' },
      { value: 'medium', label: 'Soft' },
      { value: 'round', label: 'Round' },
    ], cur.radius, (v) => saveAppearance({ radius: v })));

    const bgHost = $('#bgGrid', appSec);
    const bgCustom = $('#bgCustom', appSec);
    const bgKeys = Object.keys(BG_LABELS);
    bgKeys.forEach((key) => {
      const b = el('button', `bg-tile ${cur.bg === key ? 'active' : ''}`, `<span class="bg-thumb bg-thumb-${key}"></span><span class="bg-name">${esc(BG_LABELS[key])}</span>`);
      b.type = 'button';
      b.onclick = () => {
        $$('.bg-tile', bgHost).forEach((x) => x.classList.toggle('active', x === b));
        saveAppearance({ bg: key });
        drawCustomBg();
      };
      bgHost.appendChild(b);
    });

    function drawCustomBg() {
      bgCustom.innerHTML = '';
      if (cur.bg !== 'custom') return;
      const box = el('div', 'custom-bg');
      box.innerHTML = `
        <div class="custom-bg-preview" style="${cur.customBg ? `background-image:url('${esc(cur.customBg)}')` : ''}"></div>
        <div class="custom-bg-controls">
          <input id="bgUrl" placeholder="Paste image URL" value="${cur.customBg && !cur.customBg.startsWith('data:') ? esc(cur.customBg) : ''}"/>
          <label class="btn ghost small"><span>Upload image</span><input id="bgFile" type="file" accept="image/*" hidden/></label>
          ${cur.customBg ? `<button class="btn ghost small danger" id="bgClear">Remove</button>` : ''}
        </div>`;
      bgCustom.appendChild(box);
      $('#bgUrl', box).onchange = (e) => { saveAppearance({ customBg: e.target.value.trim() }); drawCustomBg(); };
      $('#bgClear', box)?.addEventListener('click', () => { saveAppearance({ customBg: '' }); drawCustomBg(); });
      $('#bgFile', box).onchange = (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        if (file.size > 4 * 1024 * 1024) { toast('Image must be under 4 MB'); return; }
        const reader = new FileReader();
        reader.onload = () => {
          const img = new Image();
          img.onload = () => {
            const max = 1920;
            let w = img.width, h = img.height;
            if (w > max || h > max) {
              const s = max / Math.max(w, h);
              w = Math.round(w * s); h = Math.round(h * s);
            }
            const canvas = document.createElement('canvas');
            canvas.width = w; canvas.height = h;
            canvas.getContext('2d').drawImage(img, 0, 0, w, h);
            let data = String(reader.result);
            try { data = canvas.toDataURL('image/jpeg', 0.82); } catch {}
            saveAppearance({ customBg: data });
            drawCustomBg();
          };
          img.onerror = () => { saveAppearance({ customBg: String(reader.result) }); drawCustomBg(); };
          img.src = String(reader.result);
        };
        reader.readAsDataURL(file);
      };
    }
    drawCustomBg();

    // Collections (part of settings)
    const orgSec = el('section', 'panel surface settings-panel');
    orgSec.innerHTML = `${panelHead('Collections', 'Organize', '<span class="note-inline">Folders, categories, priorities</span>')}<div class="org-grid" id="orgGrid"></div>`;
    view.appendChild(orgSec);
    const og = $('#orgGrid', orgSec);
    const groups = [
      ['folders', 'Folders', 'folder', 'folderId'],
      ['categories', 'Categories', 'category', 'categoryId'],
      ['priorities', 'Priorities', 'priority', 'priorityId'],
    ];

    function localEntityRename(kind, id, name) {
      const singular = kind.slice(0, -1);
      [...d.items, ...d.bin].forEach((it) => {
        if (it[singular] && it[singular].id === id) it[singular] = { ...it[singular], name };
      });
    }
    function localEntityDelete(kind, id) {
      const singular = kind.slice(0, -1);
      const prop = `${singular}Id`;
      [...d.items, ...d.bin].forEach((it) => {
        if (it[prop] === id) { it[prop] = null; it[singular] = null; }
      });
    }

    function drawOrg() {
      og.innerHTML = '';
      for (const [kind, title, singular, prop] of groups) {
        const list = d[kind] || [];
        const g = el('div', 'entity-group');
        g.innerHTML = `
          <div class="entity-title">${title}</div>
          <div class="entity-list">
            ${list.map((e) => `
              <span class="chip" data-id="${esc(e.id)}">
                <i class="swatch" style="background:${esc(e.color)}"></i>
                <span class="chip-name">${esc(e.name)}</span>
                <button class="chip-btn rename" title="Rename">${icon('edit', 10)}</button>
                <button class="chip-btn remove" title="Delete">${icon('close', 10)}</button>
              </span>`).join('') || '<span class="note-inline">None yet</span>'}
          </div>
          <form class="entity-add"><input placeholder="New ${esc(singular)}" autocomplete="off"/><button type="submit" class="btn primary small">${icon('plus', 13)}<span>Add</span></button></form>`;
        $$('.chip', g).forEach((chip) => {
          const id = chip.dataset.id;
          $('.remove', chip).onclick = async () => {
            const ok = await confirmDialog({ title: `Delete ${singular}?`, text: 'Items keep their data but lose this label.', confirm: 'Delete', danger: true });
            if (!ok) return;
            try {
              await api(`/api/entities/${kind}/${id}`, { method: 'DELETE' });
              d[kind] = d[kind].filter((e) => e.id !== id);
              localEntityDelete(kind, id);
              toast('Deleted');
              drawOrg();
            } catch (e) { toast(e.message); }
          };
          $('.rename', chip).onclick = () => {
            const nameEl = $('.chip-name', chip);
            const input = el('input', 'chip-input');
            input.value = nameEl.textContent;
            nameEl.replaceWith(input);
            input.focus();
            input.select();
            const commit = async () => {
              if (!input.isConnected) return;
              const v = input.value.trim();
              if (!v || v === nameEl.textContent) { input.replaceWith(nameEl); return; }
              try {
                const updated = await api(`/api/entities/${kind}/${id}`, { method: 'PATCH', body: JSON.stringify({ name: v }) });
                d[kind] = d[kind].map((e) => (e.id === id ? { ...e, ...updated } : e));
                localEntityRename(kind, id, v);
                drawOrg();
              } catch (e) { toast(e.message); input.replaceWith(nameEl); }
            };
            input.onblur = commit;
            input.onkeydown = (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); input.blur(); } if (ev.key === 'Escape') { input.onblur = null; input.replaceWith(nameEl); } };
          };
        });
        const form = g.querySelector('form');
        form.onsubmit = async (ev) => {
          ev.preventDefault();
          const input = form.querySelector('input');
          const name = input.value.trim();
          if (!name) return;
          input.value = '';
          try {
            const created = await api(`/api/entities/${kind}`, { method: 'POST', body: JSON.stringify({ name }) });
            d[kind].push(created);
            drawOrg();
            const inputs = $$('.entity-add input', og);
            const idx = groups.findIndex((x) => x[0] === kind);
            inputs[idx]?.focus();
          } catch (e) { toast(e.message); input.value = name; }
        };
        og.appendChild(g);
      }
    }
    drawOrg();

    // Account
    const accSec = el('section', 'panel surface settings-panel');
    accSec.innerHTML = `
      ${panelHead('Account', 'Profile')}
      <div class="account-row">
        ${d.user.picture ? `<img class="avatar lg" src="${esc(d.user.picture)}" referrerpolicy="no-referrer" alt=""/>` : `<span class="avatar lg fallback">${esc((d.user.name || d.user.email || '?').slice(0, 1).toUpperCase())}</span>`}
        <div class="user-info"><span class="user-name">${esc(d.user.name || 'Account')}</span><span class="user-email">${esc(d.user.email)}</span></div>
        <button class="btn ghost danger" id="logoutBtn">${icon('logout', 14)}<span>Sign out</span></button>
      </div>`;
    view.appendChild(accSec);
    $('#logoutBtn', accSec).onclick = async () => {
      const ok = await confirmDialog({ title: 'Sign out?', text: 'You will be returned to the sign-in screen.', confirm: 'Sign out' });
      if (ok) logout();
    };
  }

  // ---------- item actions ----------
  async function completeItem(item, completed) {
    try { await api(`/api/items/${item.id}`, { method: 'PATCH', body: JSON.stringify({ completed }) }); await refresh(); } catch (e) { toast(e.message); }
  }
  async function deleteItem(item) {
    const ok = await confirmDialog({ title: 'Move to bin?', text: `"${item.title}" will be moved to the bin.`, confirm: 'Move to bin', danger: true });
    if (!ok) return;
    try { await api(`/api/items/${item.id}`, { method: 'DELETE' }); toast(`Moved "${item.title}" to bin`); await refresh(); } catch (e) { toast(e.message); }
  }

  function openItemModal(mode, item, initialKind) {
    const d = state.data;
    const kind = item?.kind || initialKind || 'todo';
    const backdrop = el('div', 'modal-backdrop');
    const modal = el('div', 'modal surface');
    modal.innerHTML = `
      <div class="panel-head">
        <div><div class="eyebrow">${mode === 'edit' ? 'Edit' : 'Create'}</div><h3 id="mHeading">${kind === 'todo' ? 'Todo' : 'Note'}</h3></div>
        <button class="icon-btn" id="closeM" title="Close">${icon('close', 15)}</button>
      </div>
      <div id="mKindSeg"></div>
      <label class="field"><span class="field-label">Title</span><input id="mTitle" value="${esc(item?.title || '')}" placeholder="${kind === 'todo' ? 'What needs to be done?' : 'Note title'}"/></label>
      <label class="field"><span class="field-label">Details</span><textarea id="mContent" rows="4" placeholder="Optional details">${esc(item?.content || '')}</textarea></label>
      <label class="field"><span class="field-label">Tags</span><input id="mTags" value="${esc((item?.tags || []).join(', '))}" placeholder="work, urgent, follow-up"/></label>
      <div class="row2">
        <label class="field"><span class="field-label">Priority</span><div id="mPriority"></div></label>
        <label class="field"><span class="field-label">Category</span><div id="mCategory"></div></label>
      </div>
      <label class="field"><span class="field-label">Folder</span><div id="mFolder"></div></label>
      <div class="row2">
        <div class="field"><span class="field-label">Due</span><button type="button" class="dt-btn" id="mDue"></button></div>
        <div class="field"><span class="field-label">Reminder</span><button type="button" class="dt-btn" id="mRemind"></button></div>
      </div>
      ${item?.rawText ? `<div class="raw-section"><span class="field-label">Raw transcript</span><p>${esc(item.rawText)}</p></div>` : ''}
      <div class="actions">
        <button class="btn ghost" id="cancelM">Cancel</button>
        <button class="btn primary" id="saveM">${mode === 'edit' ? 'Save changes' : 'Create'}</button>
      </div>`;
    backdrop.appendChild(modal);
    document.body.appendChild(backdrop);

    let curKind = kind;
    let priorityId = item?.priorityId || '';
    let categoryId = item?.categoryId || '';
    let folderId = item?.folderId || '';
    let dueIso = item?.dueAt || null;
    let remindIso = item?.reminderAt || null;

    const close = () => backdrop.remove();
    $('#closeM', modal).onclick = close;
    $('#cancelM', modal).onclick = close;
    backdrop.onmousedown = (e) => { if (e.target === backdrop) close(); };

    const kindHost = $('#mKindSeg', modal);
    const drawKind = () => {
      kindHost.innerHTML = '';
      kindHost.appendChild(segmented([
        { value: 'todo', label: 'Todo', icon: 'todo' },
        { value: 'note', label: 'Note', icon: 'note' },
      ], curKind, (v) => { curKind = v; $('#mHeading', modal).textContent = curKind === 'todo' ? 'Todo' : 'Note'; }));
    };
    drawKind();

    const mount = (hostId, options, getValue, setValue) => {
      const host = $('#' + hostId, modal);
      const draw = () => {
        host.innerHTML = '';
        host.appendChild(dropdownEl(options, getValue(), (v) => { setValue(v); draw(); }));
      };
      draw();
    };
    mount('mPriority', [{ value: '', label: 'None' }, ...d.priorities.map((p) => ({ value: p.id, label: p.name, swatch: p.color }))], () => priorityId, (v) => { priorityId = v; });
    mount('mCategory', [{ value: '', label: 'None' }, ...d.categories.map((c) => ({ value: c.id, label: c.name, swatch: c.color }))], () => categoryId, (v) => { categoryId = v; });
    mount('mFolder', [{ value: '', label: 'None' }, ...d.folders.map((f) => ({ value: f.id, label: f.name, swatch: f.color }))], () => folderId, (v) => { folderId = v; });

    const drawDue = () => { const b = $('#mDue', modal); b.textContent = dueIso ? fmtDateTime(dueIso) : 'No due date'; b.classList.toggle('set', !!dueIso); };
    const drawRem = () => { const b = $('#mRemind', modal); b.textContent = remindIso ? fmtDateTime(remindIso) : 'No reminder'; b.classList.toggle('set', !!remindIso); };
    $('#mDue', modal).onclick = (e) => { e.stopPropagation(); openDateTimePicker(e.currentTarget, dueIso, (v) => { dueIso = v; drawDue(); }); };
    $('#mRemind', modal).onclick = (e) => { e.stopPropagation(); openDateTimePicker(e.currentTarget, remindIso, (v) => { remindIso = v; drawRem(); }); };
    drawDue();
    drawRem();

    $('#saveM', modal).onclick = async () => {
      const title = $('#mTitle', modal).value.trim();
      if (!title) { $('#mTitle', modal).focus(); return; }
      const payload = {
        kind: curKind,
        title,
        content: $('#mContent', modal).value.trim(),
        tags: $('#mTags', modal).value.split(/[,\n]/).map((t) => t.trim().toLowerCase()).filter(Boolean),
        priorityId: priorityId || null,
        categoryId: categoryId || null,
        folderId: folderId || null,
        dueAt: dueIso,
        reminderAt: remindIso,
        calendarAt: dueIso || remindIso,
      };
      try {
        if (mode === 'edit' && item) await api(`/api/items/${item.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
        else await api('/api/items', { method: 'POST', body: JSON.stringify(payload) });
        close();
        await refresh();
      } catch (e) { toast(e.message); }
    };
    $('#mTitle', modal).focus();
  }

  // ---------- assistant ----------
  let assistantHistory = [];
  function toggleAssistant() {
    const ex = $('.assistant');
    if (ex) { ex.remove(); state.assistantOpen = false; return; }
    state.assistantOpen = true;
    const box = el('div', 'assistant surface');
    box.innerHTML = `
      <div class="panel-head">
        <div><div class="eyebrow">Assistant</div><h3>Talk or type</h3></div>
        <button class="icon-btn" id="aClose">${icon('close', 15)}</button>
      </div>
      <div id="aReply"></div>
      <form class="assistant-form">
        <input id="aInput" placeholder='Try "Add todo call mom tomorrow at 5"' autocomplete="off"/>
        <button class="btn primary" type="submit" title="Send">${icon('bolt', 15)}</button>
      </form>
      <div class="prompts">
        ${['Create category Finance', 'Add todo pay bills tomorrow at 10 am', 'Note: project ideas', 'Show reminders'].map((p) => `<button type="button" data-p="${esc(p)}">${esc(p)}</button>`).join('')}
      </div>`;
    document.body.appendChild(box);
    $('#aClose', box).onclick = () => { box.remove(); state.assistantOpen = false; };
    $$('.prompts button', box).forEach((b) => { b.onclick = () => { $('#aInput', box).value = b.dataset.p; submitAssistant(b.dataset.p, box); }; });
    $('form', box).onsubmit = (e) => { e.preventDefault(); submitAssistant($('#aInput', box).value, box); };
    $('#aInput', box).focus();
  }
  async function submitAssistant(text, box) {
    const t = (text || '').trim();
    if (!t) return;
    const reply = $('#aReply', box);
    reply.innerHTML = `<div class="assistant-reply">Thinking...</div>`;
    try {
      const res = await api('/api/assistant', { method: 'POST', body: JSON.stringify({ text: t, history: assistantHistory }) });
      reply.innerHTML = `<div class="assistant-reply">${esc(res.reply || 'Done.')}</div>`;
      if (res.llmMessages) assistantHistory = res.llmMessages;
      if (res.navigate?.view) navigate(res.navigate.view);
      await refresh();
    } catch (e) { reply.innerHTML = `<div class="assistant-reply">${esc(e.message)}</div>`; }
  }

  // ---------- voice ----------
  const TARGET_RATE = 16000, CHUNK_MS = 1600, OVERLAP_MS = 200, SILENCE_MS = 3200, VOICE_RMS = 0.012;
  const v = {
    listening: false, sessionId: null, stream: null, ctx: null, processor: null, source: null, gain: null,
    silenceTimer: null, lastVoice: 0, unflushed: [], unflushedCount: 0, overlap: new Int16Array(0),
    chunkVoice: false, queue: Promise.resolve(), transcript: '', pending: '', messages: [], events: [],
    msgShown: 0, navShown: 0,
  };

  function toInt16(f32) {
    const o = new Int16Array(f32.length);
    for (let i = 0; i < f32.length; i++) {
      const s = Math.max(-1, Math.min(1, f32[i]));
      o[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return o;
  }
  function downsample(input, inRate, outRate) {
    if (inRate === outRate) return toInt16(input);
    const ratio = inRate / outRate, len = Math.floor(input.length / ratio), out = new Float32Array(len);
    for (let i = 0; i < len; i++) {
      const idx = i * ratio, i0 = Math.floor(idx), i1 = Math.min(i0 + 1, input.length - 1), f = idx - i0;
      out[i] = input[i0] * (1 - f) + input[i1] * f;
    }
    return toInt16(out);
  }
  function concat(parts) {
    let n = 0;
    for (const p of parts) n += p.length;
    const o = new Int16Array(n);
    let off = 0;
    for (const p of parts) { o.set(p, off); off += p.length; }
    return o;
  }
  function wavB64(samples, rate = TARGET_RATE) {
    const buf = new ArrayBuffer(44 + samples.length * 2), dv = new DataView(buf);
    const ws = (o, s) => { for (let i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i)); };
    ws(0, 'RIFF'); dv.setUint32(4, 36 + samples.length * 2, true); ws(8, 'WAVE'); ws(12, 'fmt ');
    dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true); dv.setUint32(24, rate, true);
    dv.setUint32(28, rate * 2, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); ws(36, 'data');
    dv.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++) dv.setInt16(44 + i * 2, samples[i], true);
    const bytes = new Uint8Array(buf);
    let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }
  function rms(s) {
    if (!s.length) return 0;
    let sum = 0, n = 0;
    const st = Math.max(1, Math.floor(s.length / 8000));
    for (let i = 0; i < s.length; i += st) { const x = s[i] / 32768; sum += x * x; n++; }
    return Math.sqrt(sum / Math.max(1, n));
  }
  function normWord(w) { return w.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ''); }
  function dedupe(existing, addition) {
    const ew = existing.trim().split(/\s+/).filter(Boolean);
    const aw = addition.trim().split(/\s+/).filter(Boolean);
    if (!ew.length || !aw.length) return addition.trim();
    const ne = ew.map(normWord), na = aw.map(normWord);
    for (let n = Math.min(10, ne.length, na.length); n >= 2; n--) {
      let ok = true;
      for (let i = 0; i < n; i++) {
        if (!ne[ne.length - n + i] || ne[ne.length - n + i] !== na[i]) { ok = false; break; }
      }
      if (ok) return aw.slice(n).join(' ');
    }
    return aw.join(' ');
  }

  function renderLive(force) {
    const box = $('.live');
    if (state.liveHidden && !force) return;
    if (!v.listening && !v.transcript) { if (box) box.remove(); return; }
    if (!box) document.body.appendChild(el('div', 'live surface'));
    const target = $('.live');
    target.innerHTML = `
      <div class="live-head">
        <span class="dot ${v.listening ? 'on' : ''}"></span>
        <span class="live-status">${v.listening ? 'Listening' : 'Session'}</span>
        ${v.listening ? `<div class="eq">${Array.from({ length: 12 }).map(() => '<span></span>').join('')}</div>` : ''}
        <button class="icon-btn" id="liveClose" title="Hide">${icon('close', 13)}</button>
      </div>
      <div class="live-body">
        ${v.transcript ? `<p class="live-transcript">${esc(v.transcript)}</p>` : ''}
        ${v.pending ? `<p class="live-pending">${esc(v.pending)}</p>` : ''}
        ${!v.transcript && !v.pending ? `<p class="note">Speak naturally. Say "save this as project xyz note" to capture what you said so far.</p>` : ''}
      </div>
      ${v.messages.length ? `<div class="live-feed">${v.messages.slice(-3).map((m) => `<div class="live-feed-line">${icon('spark', 12)}<span>${esc(m.text)}</span></div>`).join('')}</div>` : ''}`;
    $('#liveClose', target).onclick = () => { state.liveHidden = true; target.remove(); };
  }

  function applySnapshot(snap) {
    if (!snap) return;
    v.transcript = snap.transcript || '';
    v.pending = snap.pending || '';
    v.messages = snap.messages || [];
    v.events = snap.events || [];
    renderLive(true);
    if (v.messages.length > v.msgShown) {
      toast(v.messages[v.messages.length - 1].text);
      v.msgShown = v.messages.length;
    }
    if (v.events.length > v.navShown) {
      const nav = [...v.events.slice(v.navShown)].reverse().find((e) => e.type === 'navigate' && e.view);
      if (nav) navigate(nav.view);
      v.navShown = v.events.length;
      refresh();
    }
  }

  function sendChunk(samples) {
    const b64 = wavB64(samples), sid = v.sessionId;
    if (!sid) return;
    v.queue = v.queue.then(async () => {
      try {
        const { text } = await api('/api/transcribe', { method: 'POST', body: JSON.stringify({ audio: b64 }) });
        const clean = (text || '').trim();
        if (!clean) return;
        const fresh = dedupe(v.transcript, clean);
        if (!fresh.trim()) return;
        const snap = await api(`/api/voice/session/${sid}/text`, { method: 'POST', body: JSON.stringify({ text: fresh }) });
        applySnapshot(snap);
      } catch (e) { toast(e.message); }
    }).catch(() => {});
  }

  function enqueue(samples, hasVoice) {
    if (!samples.length) return;
    v.unflushed.push(samples);
    v.unflushedCount += samples.length;
    if (hasVoice) v.chunkVoice = true;
    const chunkSamples = Math.round((CHUNK_MS / 1000) * TARGET_RATE);
    while (v.unflushedCount >= chunkSamples) {
      const parts = [];
      let need = chunkSamples, taken = 0;
      while (taken < need && v.unflushed.length) {
        const head = v.unflushed[0];
        const take = Math.min(head.length, need - taken);
        parts.push(head.subarray(0, take));
        taken += take;
        if (take === head.length) v.unflushed.shift();
        else v.unflushed[0] = head.subarray(take);
      }
      v.unflushedCount -= taken;
      const fresh = concat(parts);
      const overlap = v.overlap;
      const combined = overlap.length ? concat([overlap, fresh]) : fresh;
      const keepSamples = Math.round((OVERLAP_MS / 1000) * TARGET_RATE);
      v.overlap = fresh.slice(Math.max(0, fresh.length - keepSamples));
      const voice = v.chunkVoice || rms(fresh) > VOICE_RMS;
      v.chunkVoice = false;
      if (voice && rms(fresh) > 0.004) sendChunk(combined);
    }
  }

  function setMicUI() {
    const mic = $('#micBtn'), stop = $('#stopBtn');
    if (mic) {
      mic.classList.toggle('listening', v.listening);
      const label = $('span', mic);
      if (label) label.textContent = v.listening ? 'Listening...' : 'Tap to talk';
    }
    if (stop) stop.style.display = v.listening ? 'inline-flex' : 'none';
  }

  async function startVoice() {
    if (v.listening) return;
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      toast('Microphone needs HTTPS or localhost. Use Ask to type instead.');
      if (!state.assistantOpen) toggleAssistant();
      return;
    }
    try {
      const sess = await api('/api/voice/session', { method: 'POST' });
      v.sessionId = sess.sessionId;
      v.transcript = ''; v.pending = ''; v.messages = []; v.events = [];
      v.msgShown = 0; v.navShown = 0; state.liveHidden = false;
      v.unflushed = []; v.unflushedCount = 0; v.overlap = new Int16Array(0); v.chunkVoice = false;
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      v.stream = stream;
      const Ctx = window.AudioContext || window.webkitAudioContext;
      const ctx = new Ctx();
      v.ctx = ctx;
      if (ctx.state === 'suspended') await ctx.resume();
      const source = ctx.createMediaStreamSource(stream);
      v.source = source;
      const processor = ctx.createScriptProcessor(4096, 1, 1);
      v.processor = processor;
      const gain = ctx.createGain();
      gain.gain.value = 0;
      v.gain = gain;
      processor.onaudioprocess = (event) => {
        if (!v.listening) return;
        const input = event.inputBuffer.getChannelData(0);
        const samples = downsample(input, ctx.sampleRate, TARGET_RATE);
        let sum = 0;
        for (let i = 0; i < input.length; i += 4) sum += input[i] * input[i];
        const rr = Math.sqrt(sum / Math.max(1, Math.ceil(input.length / 4)));
        if (rr > VOICE_RMS) { v.lastVoice = Date.now(); v.chunkVoice = true; }
        enqueue(samples, rr > VOICE_RMS);
      };
      source.connect(processor);
      processor.connect(gain);
      gain.connect(ctx.destination);
      v.listening = true;
      v.lastVoice = Date.now();
      setMicUI();
      renderLive(true);
      clearInterval(v.silenceTimer);
      v.silenceTimer = setInterval(() => {
        if (v.listening && Date.now() - v.lastVoice >= SILENCE_MS) stopVoice();
      }, 250);
    } catch (e) {
      v.listening = false;
      setMicUI();
      toast(e.name === 'NotAllowedError' ? 'Microphone permission denied.' : (e.message || 'Could not start microphone'));
      await stopVoice();
    }
  }

  async function stopVoice() {
    if (!v.listening && !v.sessionId) return;
    v.listening = false;
    clearInterval(v.silenceTimer);
    setMicUI();
    try { v.processor?.disconnect(); v.source?.disconnect(); v.gain?.disconnect(); } catch {}
    v.processor = null; v.source = null; v.gain = null;
    try { if (v.ctx && v.ctx.state !== 'closed') await v.ctx.close(); } catch {}
    v.ctx = null;
    try { v.stream?.getTracks().forEach((t) => t.stop()); } catch {}
    v.stream = null;
    const remaining = concat(v.unflushed);
    v.unflushed = []; v.unflushedCount = 0;
    if (remaining.length > TARGET_RATE * 0.5 && rms(remaining) > 0.004) {
      const combined = v.overlap.length ? concat([v.overlap, remaining]) : remaining;
      sendChunk(combined);
    }
    v.overlap = new Int16Array(0); v.chunkVoice = false;
    const sid = v.sessionId;
    v.sessionId = null;
    await v.queue.catch(() => {});
    if (sid) {
      try {
        const snap = await api(`/api/voice/session/${sid}/finish`, { method: 'POST' });
        applySnapshot(snap);
        await refresh();
      } catch (e) { toast(e.message); }
    }
    setTimeout(() => {
      if (!v.listening) {
        const box = $('.live');
        if (box) box.remove();
        v.transcript = ''; v.pending = '';
      }
    }, 1600);
  }

  function toggleVoice() { if (v.listening) stopVoice(); else startVoice(); }

  boot();
})();
