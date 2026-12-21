/* =========================================================================
   辰光 Agent 平台 — 静态原型共享脚本
   图标 / 侧边栏渲染 / 页签 / 模态 / toast / 图表工具
   所有页面：docs/design/ui/*.html 引用 css/style.css + js/main.js
   ========================================================================= */

/* ---------- 图标（线性 1.7 描边，24 基准） ---------- */
const ICONS = {
  logo: '<path d="M12 3l7 4v10l-7 4-7-4V7z"/><path d="M12 8v8M9 10.5l3 2.5 3-2.5"/>',
  home: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
  bot: '<circle cx="12" cy="13" r="5.5"/><path d="M12 7.5V5m-9 2.5h4M21 7.5h-4M12 18.5V21"/><path d="M9.8 12.6h.01M14.2 12.6h.01" stroke-width="2.6"/><path d="M9.8 14.8c.6.6 1.4.9 2.2.9s1.6-.3 2.2-.9" stroke-linecap="round"/>',
  brain: '<path d="M9.5 4.5A2.5 2.5 0 0 0 7 7v.3A3.5 3.5 0 0 0 4.5 10.5c0 1.1.6 2.1 1.5 2.7A3.5 3.5 0 0 0 9.5 18c.4 0 .9-.1 1.3-.2V6.2c-.4-.4-.8-.7-1.3-.7zM14.5 4.5A2.5 2.5 0 0 1 17 7v.3a3.5 3.5 0 0 1 2.5 3.2c0 1.1-.6 2.1-1.5 2.7A3.5 3.5 0 0 1 14.5 18c-.4 0-.9-.1-1.3-.2V6.2c.4-.4.8-.7 1.3-.7z"/>',
  file: '<path d="M13.5 3.5H7a1.5 1.5 0 0 0-1.5 1.5v14A1.5 1.5 0 0 0 7 20.5h10a1.5 1.5 0 0 0 1.5-1.5V8z"/><path d="M13.5 3.5V8H18"/><path d="M9 12h6M9 15.5h6"/>',
  db: '<ellipse cx="12" cy="6" rx="7.5" ry="2.8"/><path d="M4.5 6v6c0 1.5 3.4 2.8 7.5 2.8S19.5 13.5 19.5 12V6"/><path d="M4.5 12v6c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-6"/>',
  wrench: '<path d="M14.5 6.5a4 4 0 0 0 5 5L21 8l-3-3 1-1a5.5 5.5 0 0 1-7 5.5L6 16.5A2.1 2.1 0 0 1 3 14a2.1 2.1 0 0 1 3.5-1.5z"/>',
  chat: '<path d="M4 5.5h16v10.5H9.5L5 20.5v-4.5H4z"/><path d="M8.5 10.75h7" stroke-linecap="round"/>',
  chart: '<path d="M4 20V4.5"/><path d="M4 16.5l4.5-4 3.5 3 5-6 3 3" stroke-linejoin="round"/>',
  gear: '<circle cx="12" cy="12" r="3.2"/><path d="M12 3.5v2M12 18.5v2M20.5 12h-2M5.5 12h-2M18 6l-1.4 1.4M7.4 16.6L6 18M18 18l-1.4-1.4M7.4 7.4L6 6"/>',
  users: '<circle cx="9" cy="8.5" r="3.5"/><path d="M3.5 19.5c.6-3.2 2.8-5 5.5-5s4.9 1.8 5.5 5"/><circle cx="17" cy="9.5" r="2.6"/><path d="M16 14.3c2.4.2 4.2 1.8 4.6 4.7"/>',
  shield: '<path d="M12 3.5l7 2.8v5.2c0 4.4-3 7.4-7 8.5-4-1.1-7-4.1-7-8.5V6.3z"/><path d="M9.2 12l2 2 3.6-3.8" stroke-linecap="round" stroke-linejoin="round"/>',
  key: '<circle cx="8" cy="14.5" r="4"/><path d="M11 11.5L19.5 3M15.5 7l3 3M13 9.5l2 2"/>',
  pulse: '<path d="M3.5 12h3.8l2.2-5.5 3.6 11L16.5 12h4" stroke-linecap="round" stroke-linejoin="round"/>',
  plus: '<path d="M12 5.5v13M5.5 12h13" stroke-linecap="round"/>',
  search: '<circle cx="10.8" cy="10.8" r="6.3"/><path d="M15.5 15.5L20.5 20.5" stroke-linecap="round"/>',
  refresh: '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3" stroke-linecap="round"/><path d="M19.5 4v4h-4" stroke-linecap="round" stroke-linejoin="round"/>',
  more: '<circle cx="12" cy="6" r="1.1"/><circle cx="12" cy="12" r="1.1"/><circle cx="12" cy="18" r="1.1"/>',
  x: '<path d="M6 6l12 12M18 6L6 18" stroke-linecap="round"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5" stroke-linecap="round" stroke-linejoin="round"/>',
  bell: '<path d="M18 9.5a6 6 0 1 0-12 0c0 4.5-2 5.5-2 5.5h16S18 14 18 9.5z"/><path d="M10 18.5a2 2 0 0 0 4 0"/>',
  help: '<circle cx="12" cy="12" r="8.5"/><path d="M9.8 9.5a2.2 2.2 0 1 1 3.7 1.6c-.7.7-1.5 1-1.5 2.2"/><path d="M12 16.8h.01" stroke-width="2.4" stroke-linecap="round"/>',
  download: '<path d="M12 4v10.5m0 0l-3.5-3.5M12 14.5l3.5-3.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M5 17.5v2A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5v-2"/>',
  upload: '<path d="M12 14.5V4m0 0L8.5 7.5M12 4l3.5 3.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M5 17.5v2A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5v-2"/>',
  doc: '<path d="M13.5 3.5H7A1.5 1.5 0 0 0 5.5 5v14A1.5 1.5 0 0 0 7 20.5h10a1.5 1.5 0 0 0 1.5-1.5V8z"/><path d="M13.5 3.5V8H18"/>',
  trash: '<path d="M5.5 7h13M9.5 7V5A1.5 1.5 0 0 1 11 3.5h2A1.5 1.5 0 0 1 14.5 5v2M8 7l.8 12a1.5 1.5 0 0 0 1.5 1.4h3.4a1.5 1.5 0 0 0 1.5-1.4L15 7"/>',
  play: '<path d="M8 5.5v13l10.5-6.5z" stroke-linejoin="round"/>',
  stop: '<rect x="6.5" y="6.5" width="11" height="11" rx="1.5"/>',
  pause: '<path d="M9 5.5v13M15 5.5v13" stroke-linecap="round"/>',
  eye: '<path d="M2.5 12S6 6.5 12 6.5 21.5 12 21.5 12 18 17.5 12 17.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  edit: '<path d="M14.5 5.5l4 4L9 19H5v-4z"/><path d="M12.5 7.5l4 4"/>',
  copy: '<rect x="8.5" y="8.5" width="11" height="11" rx="1.5"/><path d="M5.5 14.5A1.5 1.5 0 0 1 4 13V5.5A1.5 1.5 0 0 1 5.5 4H13a1.5 1.5 0 0 1 1.5 1.5"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3.5 2" stroke-linecap="round"/>',
  out: '<path d="M14.5 8V6A1.5 1.5 0 0 0 13 4.5H6.5A1.5 1.5 0 0 0 5 6v12A1.5 1.5 0 0 0 6.5 19.5H13a1.5 1.5 0 0 0 1.5-1.5v-2"/><path d="M18.5 13.5h-5.5m0 0l2.5-2.5M13 13.5l2.5 2.5" stroke-linecap="round" stroke-linejoin="round"/>',
  filter: '<path d="M4 6h16M7 12h10M10 18h4" stroke-linecap="round"/>',
  list: '<path d="M8.5 6.5h11M8.5 12h11M8.5 17.5h11" stroke-linecap="round"/><path d="M4.5 6.5h.01M4.5 12h.01M4.5 17.5h.01" stroke-width="2.4" stroke-linecap="round"/>',
  spark: '<path d="M3.5 13.5l4-1 3-6.5 3 9 2.5-3.5h4.5" stroke-linecap="round" stroke-linejoin="round"/>',
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4.2"/><circle cx="12" cy="12" r=".8"/>',
  link: '<path d="M9.5 14.5l5-5M8 11l-2.2 2.2a3.5 3.5 0 0 0 5 5L13 16M16 13l2.2-2.2a3.5 3.5 0 0 0-5-5L11 8" stroke-linecap="round"/>',
  layers: '<path d="M12 3.5l8.5 4.5L12 12.5 3.5 8z"/><path d="M3.5 12.5L12 17l8.5-4.5M3.5 17L12 21.5 20.5 17" stroke-linejoin="round"/>',
};

function ic(name, cls = '') {
  const d = ICONS[name] || '';
  return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">${d}</svg>`;
}

/* ---------- 侧边栏渲染（各页面 data-page 定位高亮） ---------- */
function renderSidebar() {
  const page = document.body.dataset.page || 'dashboard';
  const groups = [
    { title: '平台', items: [
      { id: 'dashboard', icon: 'home', label: '工作台', href: 'index.html' },
      { id: 'conversations', icon: 'chat', label: '对话日志', href: 'conversations.html', badge: '6' },
      { id: 'analytics', icon: 'chart', label: '数据统计', href: 'analytics.html' },
    ]},
    { title: '构建', items: [
      { id: 'agents', icon: 'bot', label: 'Agent 管理', href: 'agents.html' },
      { id: 'models', icon: 'brain', label: '模型管理', href: 'models.html' },
      { id: 'prompts', icon: 'file', label: 'Prompt 管理', href: 'prompts.html' },
      { id: 'knowledge', icon: 'db', label: '知识库', href: 'knowledge.html' },
      { id: 'tools', icon: 'wrench', label: '工具管理', href: 'tools.html' },
    ]},
    { title: '系统', items: [
      { id: 'users', icon: 'users', label: '用户管理', href: 'system-users.html' },
      { id: 'roles', icon: 'shield', label: '角色管理', href: 'system-roles.html' },
      { id: 'permissions', icon: 'key', label: '权限管理', href: 'system-permissions.html' },
      { id: 'audit', icon: 'pulse', label: '审计日志', href: 'system-audit.html' },
      { id: 'settings', icon: 'gear', label: '系统配置', href: 'system-settings.html' },
    ]},
  ];

  const host = document.getElementById('sidebar');
  if (!host) return;

  const nav = groups.map(g => `
    <div class="nav-group">
      <div class="nav-group-title">${g.title}</div>
      ${g.items.map(it => `
        <a class="nav-item ${it.id === page ? 'active' : ''}" href="${it.href}">
          ${ic(it.icon)}<span>${it.label}</span>
          ${it.badge ? `<span class="nav-badge">${it.badge}</span>` : ''}
        </a>`).join('')}
    </div>`).join('');

  host.innerHTML = `
    <div class="brand">
      <div class="brand-mark">${ic('logo')}</div>
      <div>
        <div class="brand-name">辰光 Agent</div>
        <div class="brand-sub">Chenguang Platform</div>
      </div>
    </div>
    <nav class="nav" aria-label="主导航">${nav}</nav>
    <div class="side-foot">
      <div class="avatar">管</div>
      <div>
        <div class="u-name">系统管理员</div>
        <div class="u-role">超级管理员 · admin</div>
      </div>
      <a class="logout" href="login.html" title="退出登录" aria-label="退出登录">${ic('out')}</a>
    </div>`;
}

/* ---------- 页签 ---------- */
function bindTabs() {
  document.querySelectorAll('[data-tabs]').forEach(root => {
    const panels = root.querySelectorAll('.tab-panel');
    const keys = root.dataset.tabs ? root.querySelector('[data-tabs]') : null;
    root.querySelectorAll('.tab[data-tab]').forEach(tab => {
      tab.addEventListener('click', () => {
        root.querySelectorAll('.tab[data-tab]').forEach(t => t.classList.toggle('on', t === tab));
        panels.forEach(p => p.classList.toggle('on', p.dataset.panel === tab.dataset.tab));
      });
    });
  });
}

/* ---------- 模态 ---------- */
function openModal(id) {
  const m = document.getElementById(id);
  if (m) m.classList.add('show');
}
function closeModal(id) {
  const m = typeof id === 'string' ? document.getElementById(id) : id;
  if (m) m.classList.remove('show');
}
function bindModals() {
  document.querySelectorAll('.modal-mask').forEach(mask => {
    mask.addEventListener('click', e => { if (e.target === mask) mask.classList.remove('show'); });
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') document.querySelectorAll('.modal-mask.show').forEach(m => m.classList.remove('show'));
  });
}

/* ---------- toast ---------- */
function toast(msg, icon = 'check') {
  const root = document.getElementById('toast-root') || (() => {
    const r = document.createElement('div');
    r.id = 'toast-root';
    document.body.appendChild(r);
    return r;
  })();
  const t = document.createElement('div');
  t.className = 'toast';
  t.innerHTML = `${ic(icon)}<span>${msg}</span>`;
  root.appendChild(t);
  setTimeout(() => t.remove(), 2600);
}

/* ---------- 迷你图表（SVG，内联生成） ---------- */
function sparkline(values, w = 84, h = 26, color = 'var(--primary)') {
  const max = Math.max(...values), min = Math.min(...values);
  const span = max - min || 1;
  const pts = values.map((v, i) => {
    const x = (i / (values.length - 1)) * w;
    const y = h - 3 - ((v - min) / span) * (h - 6);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const area = `0,${h} ${pts.join(' ')} ${w},${h}`;
  return `<svg class="kpi-spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none">
    <polygon points="${area}" fill="${color}" opacity=".12"/>
    <polyline points="${pts.join(' ')}" stroke="${color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`;
}

/* 柱状图（面积/条形），days 为日期数组，a/b 为两组数值 */
function barChart(el, { days, a, b, aLabel, bLabel, unit = '' }) {
  if (!el) return;
  const W = 640, H = 220, padL = 42, padB = 26, padT = 14, padR = 10;
  const max = Math.max(...a, ...(b || [])) * 1.15 || 1;
  const cw = (W - padL - padR) / days.length;
  const bw = Math.min(26, cw * .42);
  const y = v => H - padB - (v / max) * (H - padT - padB);
  let g = '';
  // 网格线
  for (let i = 0; i <= 4; i++) {
    const gv = (max / 4) * i;
    const gy = H - padB - (gv / max) * (H - padT - padB);
    g += `<line x1="${padL}" y1="${gy}" x2="${W - padR}" y2="${gy}" stroke="var(--line)" stroke-width="1"/>
          <text x="${padL - 8}" y="${gy + 4}" text-anchor="end" font-size="10.5" fill="var(--ink-faint)" font-family="inherit">${Math.round(gv)}</text>`;
  }
  days.forEach((d, i) => {
    const cx = padL + cw * i + cw / 2;
    const ax = b ? cx - bw / 2 - 1.5 : cx - bw / 2;
    g += `<rect x="${ax}" y="${y(a[i])}" width="${bw}" height="${(H - padB) - y(a[i])}" rx="2.5" fill="var(--primary)" opacity="${b ? .9 : .85}"/>`;
    if (b) g += `<rect x="${cx + 1.5}" y="${y(b[i])}" width="${bw}" height="${(H - padB) - y(b[i])}" rx="2.5" fill="var(--sky)" opacity=".75"/>`;
    g += `<text x="${cx}" y="${H - 8}" text-anchor="middle" font-size="10.5" fill="var(--ink-faint)" font-family="inherit">${d}</text>`;
  });
  const legend = aLabel || bLabel ? `
    <div class="legend" style="margin-top:10px">
      ${aLabel ? `<span><i class="lg" style="background:var(--primary)"></i>${aLabel}</span>` : ''}
      ${bLabel ? `<span><i class="lg" style="background:var(--sky)"></i>${bLabel}</span>` : ''}
    </div>` : '';
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto">${g}</svg>${legend}`;
}

/* 环形占比 */
function donut(el, items, size = 168) {
  const total = items.reduce((s, i) => s + i.value, 0);
  const r = size / 2 - 14, cx = size / 2, cy = size / 2;
  let off = -90, paths = '';
  items.forEach(it => {
    const ang = it.value / total * 360;
    const a0 = (off * Math.PI) / 180, a1 = ((off + ang - .6) * Math.PI) / 180;
    off += ang;
    const large = ang > 180 ? 1 : 0;
    const p0 = [cx + r * Math.cos(a0), cy + r * Math.sin(a0)];
    const p1 = [cx + r * Math.cos(a1), cy + r * Math.sin(a1)];
    paths += `<path d="M${p0[0].toFixed(1)} ${p0[1].toFixed(1)} A${r} ${r} 0 ${large} 1 ${p1[0].toFixed(1)} ${p1[1].toFixed(1)}" stroke="${it.color}" stroke-width="13" fill="none" stroke-linecap="round"/>`;
  });
  el.innerHTML = `
    <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
      ${paths}
      <text x="${cx}" y="${cy - 4}" text-anchor="middle" font-size="21" font-weight="700" fill="var(--ink-strong)" font-family="inherit">${total.toLocaleString()}</text>
      <text x="${cx}" y="${cy + 16}" text-anchor="middle" font-size="11" fill="var(--ink-faint)" font-family="inherit">${items[0].label + ' 总量'}</text>
    </svg>
    <ul style="display:flex;flex-direction:column;gap:8px;font-size:12.5px;color:var(--ink-muted)">
      ${items.map(it => `<li style="display:flex;align-items:center;gap:8px">
        <i style="width:9px;height:9px;border-radius:2px;background:${it.color};flex-shrink:0"></i>
        <span style="flex:1">${it.label}</span>
        <b style="color:var(--ink);font-variant-numeric:tabular-nums">${it.value.toLocaleString()}</b>
        <span style="color:var(--ink-faint);width:42px;text-align:right">${(it.value / total * 100).toFixed(1)}%</span>
      </li>`).join('')}
    </ul>`;
}

/* 进度条填充（.progress > i[data-p]） */
function fillProgress() {
  document.querySelectorAll('.progress > i[data-p]').forEach(i => {
    i.style.width = i.dataset.p + '%';
  });
}

/* ---------- 初始化 ---------- */
document.addEventListener('DOMContentLoaded', () => {
  renderSidebar();
  bindTabs();
  bindModals();
  fillProgress();
  document.querySelectorAll('[data-toast-btn]').forEach(b =>
    b.addEventListener('click', () => toast(b.dataset.toastBtn || '操作成功', 'check')));
  document.querySelectorAll('[data-open-modal]').forEach(b =>
    b.addEventListener('click', () => openModal(b.dataset.openModal)));
  document.querySelectorAll('[data-close-modal]').forEach(b =>
    b.addEventListener('click', () => closeModal(b.dataset.closeModal || b.closest('.modal-mask').id)));
});
