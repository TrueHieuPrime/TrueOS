// Edu Store - Store JS (DESIGN_PLAN.md sec4)
// Icons: SVG stroke 1.5px, currentColor, 16/20/24 px - no emoji.

'use strict';

var ICONS = {};
ICONS.math = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19L12 5l8 14H4z"/><path d="M9 14h6"/></svg>';
ICONS.calc = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2"/><path d="M8 6h8M8 10h2M12 10h2M16 10h0M8 14h2M12 14h2M16 14h0M8 18h6"/></svg>';
ICONS.science = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/></svg>';
ICONS.code = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>';
ICONS.lang = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>';
ICONS.office = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';

/* ---- State ---- */
var STORE = {
  apps: [],
  selectedIds: [],
  selectedSet: new Set(),
  installedMap: {},
  history: [],
  currentView: 'catalog',
  currentSubject: 'Tất cả',
  typeFilterId: 'all',
  isStatic: false,
};

/* ---- Helpers ---- */
function esc(s) {
  if (!s) return '';
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function badgeClass(r) {
  if (!r) return 'badge';
  /* rating values: "Rất mượt", "Mượt", "Khá mượt" — match on first char */
  var c = r.charAt(0);
  if (c === 'R') return 'badge badge-success';
  if (c === 'M') return 'badge badge-success';
  if (c === 'K') return 'badge badge-warning';
  return 'badge badge-accent';
}

function ratingBadge(rating) {
  return '<span class="' + badgeClass(rating) + '">' + esc(rating) + '</span>';
}

function typeLabel(t) {
  return t === 'wine_exe' ? 'Windows .exe' : 'Linux APT';
}

function formatMB(n) {
  return String(Number(n) || 0) + ' MB';
}

/* ================================================================
   Init
   ================================================================ */

function init() {
  fetch('/api/catalog')
    .then(function (r) {
      if (!r.ok) throw new Error('API error');
      return r.json();
    })
    .then(function (data) {
      STORE.apps = data.apps || [];
      STORE.selectedIds = data.selected_ids || [];
      STORE.selectedSet = new Set(STORE.selectedIds);
      STORE.installedMap = data.installed || {};
      STORE.history = data.history || [];
      afterLoad();
    })
    .catch(function () {
      fetch('../data/catalog.json')
        .then(function (r) { return r.json(); })
        .then(function (data) {
          STORE.apps = data.apps || [];
          STORE.isStatic = true;
          afterLoad();
        })
        .catch(function (e) { console.error('Failed to load catalog', e); });
    });
}

function afterLoad() {
  renderSidebar();
  renderView();
}

/* ================================================================
   Sidebar
   ================================================================ */

function renderSidebar() {
  var subjects = ['Tất cả'];
  var seen = {};
  STORE.apps.forEach(function (a) {
    if (a.subject && !seen[a.subject]) {
      seen[a.subject] = true;
      subjects.push(a.subject);
    }
  });

  var nav = document.getElementById('subjectNav');
  nav.innerHTML = '';
  subjects.forEach(function (subj) {
    var count = subj === 'Tất cả'
      ? STORE.apps.length
      : STORE.apps.filter(function (a) { return a.subject === subj; }).length;
    var btn = document.createElement('button');
    btn.className = 'nav-btn';
    btn.dataset.subject = subj;
    btn.innerHTML = '<span>' + esc(subj) + '</span><span class="count-pill">' + count + '</span>';
    if (STORE.currentView === 'catalog' && STORE.currentSubject === subj) {
      btn.setAttribute('aria-current', 'page');
    }
    btn.onclick = (function (s) { return function () { switchView('catalog', s); }; })(subj);
    nav.appendChild(btn);
  });

  document.getElementById('selectedCount').textContent = STORE.selectedIds.length;
  document.getElementById('installedCount').textContent = Object.keys(STORE.installedMap).length;
}

/* ================================================================
   View switching
   ================================================================ */

function switchView(view, subject) {
  STORE.currentView = view;
  if (subject !== undefined) STORE.currentSubject = subject;
  document.querySelectorAll('.nav-btn').forEach(function (b) { b.removeAttribute('aria-current'); });
  if (view === 'catalog') {
    var navBtns = document.getElementById('subjectNav').querySelectorAll('.nav-btn');
    navBtns.forEach(function (btn) {
      if (btn.dataset.subject === STORE.currentSubject) {
        btn.setAttribute('aria-current', 'page');
      }
    });
  } else {
    var tabId = view === 'selected' ? 'navSelected' : 'navInstalled';
    document.getElementById(tabId).setAttribute('aria-current', 'page');
  }
  renderView();
}

/* ================================================================
   Type filter chips
   ================================================================ */

function setTypeFilter(val) {
  STORE.typeFilterId = val;
  document.querySelectorAll('#typeFilter .chip').forEach(function (b) {
    b.setAttribute('aria-pressed', b.dataset.value === val ? 'true' : 'false');
  });
  renderView();
}

/* ================================================================
   Filtered apps
   ================================================================ */

function getFiltered() {
  var q = (document.getElementById('searchInput').value || '').trim().toLowerCase();
  var fmt = STORE.typeFilterId;

  return STORE.apps.filter(function (app) {
    if (STORE.currentView === 'catalog' && STORE.currentSubject !== 'Tất cả' && app.subject !== STORE.currentSubject) return false;
    if (STORE.currentView === 'selected' && !STORE.selectedSet.has(app.id)) return false;
    if (STORE.currentView === 'installed' && !STORE.installedMap[app.id]) return false;
    if (fmt !== 'all' && app.install_type !== fmt) return false;
    if (q) {
      var hay = (app.name + ' ' + (app.subject || '') + '' + (app.summary || '') + ' ' + (app.package_or_exe || '')).toLowerCase();
      if (hay.indexOf(q) === -1) return false;
    }
    return true;
  });
}

/* ================================================================
   Render main view (hero + toolbar + grid + cartbar)
   ================================================================ */

function renderView() {
  var apps = getFiltered();
  var hero = document.getElementById('hero');
  var titleEl = document.getElementById('viewTitle');
  var subEl = document.getElementById('viewSubtitle');
  var headEl = document.getElementById('viewHead');
  var area = document.getElementById('contentArea');
  var cartbar = document.getElementById('cartbar');

  /* ---- Hero & view-head ---- */
  if (STORE.currentView === 'selected') {
    hero.style.display = 'none';
    headEl.style.display = 'flex';
    var sel = STORE.apps.filter(function (a) { return STORE.selectedSet.has(a.id); });
    var totalDisk = sel.reduce(function (s, a) { return s + (a.size_mb || 0); }, 0);
    var maxRam = sel.reduce(function (m, a) { return Math.max(m, a.est_ram_mb || 0); }, 0);
    document.getElementById('viewHeadTitle').textContent = 'Danh sách đã chọn (' + sel.length + ')';
    document.getElementById('viewHeadSub').textContent = formatMB(totalDisk) + ' Ổ cứng | RAM đỉnh ~' + maxRam + ' MB (An toàn 4GB)';
    var ha = document.getElementById('viewHeadActions');
    ha.innerHTML = ''
      + '<button class="btn btn-primary" onclick="installAllSelected()">Cài đặt toàn bộ</button>'
      + '<button class="btn" onclick="downloadLabScript()">Xuất script phòng máy (.sh)</button>'
      + '<button class="btn" onclick="updateSelected(\'clear\',\'\')">Xóa danh sách</button>';
  } else if (STORE.currentView === 'installed') {
    hero.style.display = 'none';
    headEl.style.display = 'flex';
    document.getElementById('viewHeadTitle').textContent = 'Ứng dụng đã cài đặt (' + Object.keys(STORE.installedMap).length + ')';
    document.getElementById('viewHeadSub').textContent = 'Các phần mềm đã cấu hình sẵn sàng (prefix cô lập + shortcut .desktop).';
    document.getElementById('viewHeadActions').innerHTML = '';
  } else {
    hero.style.display = 'flex';
    headEl.style.display = 'none';
    titleEl.textContent = STORE.currentSubject === 'Tất cả'
      ? 'Kho Phần Mềm Học Tập TrueOS'
      : 'Chuyên mục: ' + STORE.currentSubject;
    subEl.textContent = 'Hiển thị ' + apps.length + ' phần mềm kiểm tra tương thích Intel i3-7100 - 4GB RAM - 1TB HDD.';
  }

  /* ---- Cart bar ---- */
  if (STORE.selectedIds.length > 0) {
    var s = STORE.apps.filter(function (a) { return STORE.selectedSet.has(a.id); });
    var d = s.reduce(function (acc, a) { return acc + (a.size_mb || 0); }, 0);
    var r = s.reduce(function (m, a) { return Math.max(m, a.est_ram_mb || 0); }, 0);
    document.getElementById('cartCount').textContent = STORE.selectedIds.length + ' ứng dụng đã chọn';
    document.getElementById('cartDisk').textContent = formatMB(d) + ' Ổ cứng';
    document.getElementById('cartRam').textContent = String(r);
    cartbar.style.display = 'flex';
  } else {
    cartbar.style.display = 'none';
  }

  /* ---- Grid / empty ---- */
  if (apps.length === 0) {
    area.innerHTML = '<div class="panel-box">Không có ứng dụng nào khớp với tìm kiếm.</div>';
    return;
  }

  var grid = document.createElement('div');
  grid.className = 'cards-grid';
  apps.forEach(function (app) {
    var isSel = STORE.selectedSet.has(app.id);
    var isInst = Boolean(STORE.installedMap[app.id]);
    var typeL = typeLabel(app.install_type);
    var card = document.createElement('div');
    card.className = 'app-card' + (isSel ? ' is-selected' : '');
    card.innerHTML = ''
      + '<div class="card-head">'
      +   '<div class="app-icon" data-icon-key="' + esc(app.icon_key || 'office') + '">' + (ICONS[app.icon_key] || ICONS.office) + '</div>'
      +   '<div class="card-heading">'
      +     '<h3 class="app-title">' + esc(app.name) + '</h3>'
      +     '<div class="app-meta">' + esc(app.subject) + ' v' + esc(app.version) + ' Khối ' + esc(app.grades) + '</div>'
      +   '</div>'
      + '</div>'
      + '<p class="app-summary">' + esc(app.summary) + '</p>'
      + '<div class="pill-row">'
      +   '<span class="badge badge-accent">' + typeL + '</span>'
      +   '<span class="badge">' + formatMB(app.size_mb) + ' Ổ cứng</span>'
      +   '<span class="badge">~' + formatMB(app.est_ram_mb) + ' RAM</span>'
      +   ratingBadge(app.i3_4gb_rating)
      +   (isInst ? '<span class="badge badge-success">Đã cài</span>' : '')
      + '</div>'
      + '<div class="card-actions">'
      +   '<button class="btn btn-primary" onclick="openDetail(\'' + escapeQuoted(app.id) + '\')">Xem chi tiết</button>'
      +   '<button class="btn' + (isSel ? ' btn-ghost' : '') + '" onclick="updateSelected(\'toggle\',\'' + escapeQuoted(app.id) + '\')">' + (isSel ? 'Đã chọn' : '+ Chọn') + '</button>'
      + '</div>';
    grid.appendChild(card);
  });
  area.innerHTML = '';
  area.appendChild(grid);
}

function renderMain() { renderView(); }

function escapeQuoted(s) {
  if (!s) return '';
  return String(s).replace(/'/g, "\\'").replace(/"/g, '&quot;');
}

/* ================================================================
   Drawer detail (§4.2): right 400px slide-in
   ================================================================ */

function openDetail(appId) {
  var app = STORE.apps.filter(function (a) { return a.id === appId; })[0];
  if (!app) return;

  /* Fetch fresh detail if API available */
  if (!STORE.isStatic) {
    fetch('/api/app/' + encodeURIComponent(appId))
      .then(function (r) { return r.ok ? r.json() : app; })
      .then(function (a) { renderDetail(a); })
      .catch(function () { renderDetail(app); });
  } else {
    renderDetail(app);
  }
}

function renderDetail(app) {
  var isInst = Boolean(STORE.installedMap[app.id]);
  var isSel = STORE.selectedSet.has(app.id);

  var dIcon = document.getElementById('dIcon');
  dIcon.innerHTML = ICONS[app.icon_key] || ICONS.office;
  dIcon.setAttribute('data-icon-key', app.icon_key || 'office');
  document.getElementById('dTitle').textContent = app.name;
  document.getElementById('dMeta').textContent = (app.subject || '') + ' | Phiên bản ' + (app.version || '') + ' | ' + (app.package_or_exe || '');

  var body = document.getElementById('dBody');
  body.innerHTML = ''
    + '<p>' + esc(app.description || '') + '</p>'
    + '<div class="pill-row">'
    +   ratingBadge(app.i3_4gb_rating || '')
    +   '<span class="badge badge-accent">' + typeLabel(app.install_type) + '</span>'
    +   '<span class="badge">' + formatMB(app.size_mb) + ' Ổ cứng</span>'
    +   '<span class="badge">~' + formatMB(app.est_ram_mb) + ' RAM</span>'
    +   (isInst ? '<span class="badge badge-success">Đã cài đặt</span>' : '')
    + '</div>'
    + '<h3>Tính năng chính</h3>'
    + '<ul>' + (app.features || []).map(function(f) { return '<li>' + esc(f) + '</li>'; }).join('') + '</ul>'
    + '<h3>Cách cài đặt & sử dụng</h3>'
    + '<ol>' + (app.install_guide || []).map(function (g) { return '<li>' + esc(g) + '</li>'; }).join('') + '</ol>';

  var footer = document.getElementById('dFooter');
  footer.innerHTML = ''
    + '<button class="btn btn-primary" onclick="installFromDetail(\'' + escapeQuoted(app.id) + '\')">'
    + (isInst ? 'Cài lại / Kiểm tra' : 'Tải & Cài ngay') + '</button>'
    + '<button class="btn" onclick="toggleSelFromDetail(\'' + escapeQuoted(app.id) + '\')">'
    + (isSel ? 'Bỏ khỏi danh sách' : '+ Thêm vào danh sách') + '</button>'
    + '<pre class="log-box" id="dResultBox" style="display:none"></pre>';

  document.getElementById('drawerScrim').className = 'drawer-scrim open';
  document.getElementById('drawerDetail').className = 'drawer open';

  /* Store active ID for callbacks */
  STORE._detailId = app.id;
}

function closeDetail() {
  document.getElementById('drawerScrim').className = 'drawer-scrim';
  document.getElementById('drawerDetail').className = 'drawer';
  STORE._detailId = null;
}

function toggleSelFromDetail(id) {
  updateSelected('toggle', id);
  /* Reload detail to reflect button labels */
  openDetail(id);
}

function installFromDetail(id) {
  var box = document.getElementById('dResultBox');
  box.style.display = 'block';
  box.textContent = 'Đang xử lý cài đặt an toàn (Zero-Terminal)...';
  installApp(id, box);
}

/* ================================================================
   Selection API
   ================================================================ */

function updateSelected(action, id) {
  if (STORE.isStatic) {
    if (action === 'clear') {
      STORE.selectedIds = [];
      STORE.selectedSet = new Set();
    } else if (action === 'toggle') {
      if (STORE.selectedSet.has(id)) {
        STORE.selectedSet.delete(id);
        STORE.selectedIds = STORE.selectedIds.filter(function (x) { return x !== id; });
      } else {
        STORE.selectedSet.add(id);
        STORE.selectedIds.push(id);
      }
    } else if (action === 'add') {
      if (!STORE.selectedSet.has(id)) {
        STORE.selectedSet.add(id);
        STORE.selectedIds.push(id);
      }
    }
    renderSidebar();
    renderView();
    return Promise.resolve(STORE.selectedIds.slice());
  }

  var body = JSON.stringify({ action: action, id: id });
  return fetch('/api/selected', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-TrueOS-Client': 'store' },
    body: body
  })
    .then(function (r) {
      return r.json().then(function (data) {
        if (!r.ok || data.ok === false) {
          throw new Error(data.error || ('HTTP ' + r.status));
        }
        return data;
      });
    })
    .then(function (data) {
      STORE.selectedIds = data.selected_ids || [];
      STORE.selectedSet = new Set(STORE.selectedIds);
      renderSidebar();
      renderView();
      return STORE.selectedIds.slice();
    })
    .catch(function (e) {
      if (typeof showToast === 'function') showToast('Không cập nhật được lựa chọn: ' + String(e.message || e));
      return STORE.selectedIds.slice();
    });
}

/* ================================================================
   Install API
   ================================================================ */

function installApp(appId, logBox) {
  if (STORE.isStatic) {
    var app = STORE.apps.filter(function (a) { return a.id === appId; })[0];
    if (app) {
      logBox.textContent = 'Chế độ tĩnh: Gợi ý lệnh -> '
        + (app.install_type === 'wine_exe'
            ? 'edu-exe-runner ' + app.package_or_exe + ' --low-ram'
            : 'sudo apt-get install -y ' + app.package_or_exe);
    }
    return;
  }

  fetch('/api/install', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-TrueOS-Client': 'store' },
    body: JSON.stringify({ id: appId })
  })
    .then(function (r) {
      return r.json().then(function (data) {
        if (!r.ok || data.ok === false) {
          throw new Error(data.error || ('HTTP ' + r.status));
        }
        return data;
      });
    })
    .then(function (data) {
      if (data.installed) STORE.installedMap = data.installed;
      logBox.textContent = JSON.stringify(data, null, 2);
      renderSidebar();
      renderView();
    })
    .catch(function (e) {
      logBox.textContent = 'Lỗi: ' + String(e.message || e);
    });
}

function installAllSelected() {
  var ids = STORE.selectedIds.slice();
  if (ids.length === 0) return;
  var results = [];
  var next = function (i) {
    if (i >= ids.length) {
      renderSidebar();
      renderView();
      showToast('Đã xử lý xong ' + ids.length + ' ứng dụng');
      return;
    }
    fetch('/api/install', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-TrueOS-Client': 'store' },
      body: JSON.stringify({ id: ids[i] })
    })
      .then(function (r) {
        return r.json().then(function (data) {
          if (!r.ok || data.ok === false) {
            throw new Error(data.error || ('HTTP ' + r.status));
          }
          return data;
        });
      })
      .then(function (data) {
        if (data.installed) STORE.installedMap = data.installed;
        results.push(ids[i] + ': OK');
        next(i + 1);
      })
      .catch(function () {
        results.push(ids[i] + ': ERR');
        next(i + 1);
      });
  };
  next(0);
}

function downloadLabScript() {
  var sel = STORE.apps.filter(function (a) { return STORE.selectedSet.has(a.id); });
  var aptPkgs = sel.filter(function (a) { return a.install_type === 'apt'; }).map(function (a) { return a.package_or_exe; });
  var exeApps = sel.filter(function (a) { return a.install_type === 'wine_exe'; }).map(function (a) { return a.package_or_exe; });
  var lines = [
    '#!/usr/bin/env sh',
    'set -eu',
    '# Kịch bản cài đặt hàng loạt cho phòng tin học TrueOS (i3-7100 / 4GB RAM / 1TB HDD)',
    ''
  ];
  if (aptPkgs.length > 0) {
    lines.push('sudo apt-get update && sudo apt-get install -y --no-install-recommends ' + aptPkgs.join(' '));
  }
  exeApps.forEach(function (exe) {
    lines.push('edu-exe-runner "/opt/trueos/apps/' + exe + '" --low-ram --dry-run');
  });
  var blob = new Blob([lines.join('\n') + '\n'], { type: 'text/x-shellscript' });
  var a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'cai_phong_may_trueos.sh';
  a.click();
  URL.revokeObjectURL(a.href);
}

/* ================================================================
   Toast
   ================================================================ */

function showToast(msg, type) {
  type = type || '';
  var stack = document.getElementById('toastStack');
  var el = document.createElement('div');
  el.className = 'toast' + (type ? ' toast-' + type : '');
  el.textContent = msg;
  stack.appendChild(el);
  setTimeout(function () {
    if (el.parentNode) el.parentNode.removeChild(el);
  }, 3000);
}

/* ================================================================
   Theme toggle
   ================================================================ */

function toggleTheme() {
  if (typeof window.toggleStoreTheme === 'function') {
    window.toggleStoreTheme();
    return;
  }
  var isDark = document.body.getAttribute('data-theme') === 'dark';
  document.body.setAttribute('data-theme', isDark ? 'light' : 'dark');
}

/* ================================================================
   Keyboard shortcut: Escape closes drawer
   ================================================================ */

document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape' || e.key === 'Esc') {
    if (document.getElementById('drawerDetail').classList.contains('open')) {
      closeDetail();
    }
  }
});

/* ================================================================
   Boot
   ================================================================ */

init();
