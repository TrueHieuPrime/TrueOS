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
  gradeFilterId: 'all',
  freeMb: null,
  hideInstalled: false,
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
  renderGradeFilter();
  renderView();
  loadFreeSpace();
  renderFirstRun();
}

/* Idea #41: a brand-new machine has nothing installed and no history, which is
   exactly when a teacher needs the three first steps. Dismissible, and it comes
   back only if the store state is empty again (a reset machine). */
var FIRST_RUN_KEY = 'trueos-first-run-dismissed';

function isFirstRun() {
  var installed = STORE.installedMap ? Object.keys(STORE.installedMap).length : 0;
  var history = STORE.history || [];
  return installed === 0 && history.length === 0;
}

function renderFirstRun() {
  var panel = document.getElementById('firstRun');
  if (!panel) return;
  var dismissed = localStorage.getItem(FIRST_RUN_KEY) === '1';
  panel.hidden = dismissed || !isFirstRun();
}

function dismissFirstRun() {
  localStorage.setItem(FIRST_RUN_KEY, '1');
  renderFirstRun();
}

/* Free disk space, so the cart can warn before an install would run out
   (idea #33). The health endpoint is local and read-only. */
function loadFreeSpace() {
  fetch('/api/health')
    .then(function (r) { return r.json(); })
    .then(function (health) {
      var disk = health && health.disk;
      if (disk && typeof disk.free_mb === 'number') {
        STORE.freeMb = disk.free_mb;
        renderView();
      }
    })
    .catch(function () { /* keep the cart without the hint */ });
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
   Grade filter chips (idea #22)
   Catalog grades look like "10, 11" or "Tất cả"; the filter offers only the
   grades that actually exist in the catalog, so it can never be a dead end.
   ================================================================ */

function gradeList(app) {
  return String(app.grades || '')
    .split(',')
    .map(function (s) { return s.trim(); })
    .filter(Boolean);
}

function availableGrades() {
  var seen = {};
  STORE.apps.forEach(function (app) {
    gradeList(app).forEach(function (g) {
      if (g !== 'Tất cả') seen[g] = true;
    });
  });
  return Object.keys(seen).sort(function (a, b) { return Number(a) - Number(b); });
}

function renderGradeFilter() {
  var box = document.getElementById('gradeFilter');
  if (!box) return;
  var grades = availableGrades();
  if (!grades.length) { box.innerHTML = ''; return; }
  var html = '<button class="chip" type="button" data-value="all" aria-pressed="'
    + (STORE.gradeFilterId === 'all' ? 'true' : 'false')
    + '" onclick="setGradeFilter(\'all\')">Mọi khối</button>';
  grades.forEach(function (g) {
    html += '<button class="chip" type="button" data-value="' + esc(g) + '" aria-pressed="'
      + (STORE.gradeFilterId === g ? 'true' : 'false')
      + '" onclick="setGradeFilter(\'' + escapeQuoted(g) + '\')">Khối ' + esc(g) + '</button>';
  });
  box.innerHTML = html;
}

function setGradeFilter(val) {
  STORE.gradeFilterId = val;
  document.querySelectorAll('#gradeFilter .chip').forEach(function (b) {
    b.setAttribute('aria-pressed', b.dataset.value === val ? 'true' : 'false');
  });
  var action = document.getElementById('selectGradeBtn');
  if (action) action.disabled = val === 'all';
  renderView();
}

/* Idea #23: one click prepares a whole class — every app meant for the chosen
   grade goes into the install list, so a teacher does not tick 15 boxes. */
function selectAllForGrade() {
  var grade = STORE.gradeFilterId;
  if (!grade || grade === 'all') {
    showToast('Hãy chọn một khối trước, rồi bấm “Chọn cả khối”.', 'warn');
    return;
  }
  var apps = STORE.apps.filter(function (a) { return appMatchesGrade(a, grade); });
  var toAdd = apps.filter(function (a) { return !STORE.selectedSet.has(a.id); });
  if (!toAdd.length) {
    showToast('Mọi phần mềm của khối ' + grade + ' đã có trong danh sách cài.', '');
    return;
  }
  var chain = Promise.resolve();
  toAdd.forEach(function (app) {
    chain = chain.then(function () { return updateSelected('add', app.id); });
  });
  chain
    .then(function () {
      showToast('Đã thêm ' + toAdd.length + ' phần mềm cho khối ' + grade + '.', '');
    })
    .catch(function (err) {
      showToast('Không thêm được: ' + (err && err.message ? err.message : err), 'error');
    });
}

function appMatchesGrade(app, grade) {
  if (grade === 'all') return true;
  var grades = gradeList(app);
  return grades.indexOf('Tất cả') !== -1 || grades.indexOf(grade) !== -1;
}

/* Idea #34: on a machine that already has part of the catalogue, hide what is
   installed so the teacher only sees what is still missing. */
function toggleHideInstalled() {
  STORE.hideInstalled = !STORE.hideInstalled;
  var btn = document.getElementById('hideInstalledBtn');
  if (btn) {
    btn.setAttribute('aria-pressed', STORE.hideInstalled ? 'true' : 'false');
    btn.classList.toggle('active', STORE.hideInstalled);
  }
  renderView();
}

/* ------------------------------------------------------------------
   Machine profile (idea #37): export one machine's setup and import it on
   the other twenty, so a lab does not get configured by hand.
   ------------------------------------------------------------------ */
var PROFILE_FORMAT = 'trueos-profile';
var PROFILE_TEXT_KEY = 'trueos-text-size';
var PROFILE_CONTRAST_KEY = 'trueos-contrast';

function collectProfile() {
  return {
    format: PROFILE_FORMAT,
    version: 1,
    created: new Date().toISOString(),
    settings: {
      textSize: localStorage.getItem(PROFILE_TEXT_KEY) === 'large' ? 'large' : 'normal',
      contrast: localStorage.getItem(PROFILE_CONTRAST_KEY) === 'high' ? 'high' : 'normal',
    },
    selected_ids: STORE.selectedIds.slice().sort(),
  };
}

function validateProfile(data) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return 'Tệp không phải một hồ sơ hợp lệ.';
  if (data.format !== PROFILE_FORMAT) return 'Tệp không phải hồ sơ TrueOS (thiếu "format").';
  var s = data.settings || {};
  if (s.textSize && ['normal', 'large'].indexOf(s.textSize) === -1) return 'Giá trị cỡ chữ không hợp lệ.';
  if (s.contrast && ['normal', 'high'].indexOf(s.contrast) === -1) return 'Giá trị tương phản không hợp lệ.';
  if (data.selected_ids !== undefined && !Array.isArray(data.selected_ids)) return 'Danh sách phần mềm phải là mảng.';
  return '';
}

function exportProfile() {
  var text = JSON.stringify(collectProfile(), null, 2);
  var blob = new Blob([text], { type: 'application/json' });
  var url = URL.createObjectURL(blob);
  var link = document.createElement('a');
  link.href = url;
  link.download = 'trueos-profile.json';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function applyProfileSettings(settings) {
  var size = settings.textSize === 'large' ? 'large' : 'normal';
  var contrast = settings.contrast === 'high' ? 'high' : 'normal';
  document.body.setAttribute('data-text', size);
  document.body.setAttribute('data-contrast', contrast);
  localStorage.setItem(PROFILE_TEXT_KEY, size);
  localStorage.setItem(PROFILE_CONTRAST_KEY, contrast);
  var sizeLabel = document.getElementById('textSizeLabel');
  var contrastLabel = document.getElementById('contrastLabel');
  if (sizeLabel) sizeLabel.textContent = 'Cỡ chữ: ' + (size === 'large' ? 'Lớn' : 'Thường');
  if (contrastLabel) contrastLabel.textContent = 'Tương phản: ' + (contrast === 'high' ? 'Cao' : 'Thường');
}

function importProfileFile(input) {
  var file = input && input.files && input.files[0];
  if (!file) return;
  var reader = new FileReader();
  reader.onload = function () {
    var data;
    try {
      data = JSON.parse(String(reader.result));
    } catch (err) {
      window.alert('Tệp không phải JSON hợp lệ.');
      input.value = '';
      return;
    }
    var problem = validateProfile(data);
    if (problem) {
      window.alert(problem);
      input.value = '';
      return;
    }
    applyProfileSettings(data.settings || {});
    var known = {};
    STORE.apps.forEach(function (a) { known[a.id] = true; });
    var ids = (data.selected_ids || []).filter(function (id) { return known[String(id)]; });
    // One atomic request: clear+add in sequence raced and dropped apps.
    updateSelected('set', ids.map(String));
    window.alert('Đã nhập hồ sơ: ' + ids.length + ' phần mềm, cỡ chữ ' +
      (data.settings && data.settings.textSize === 'large' ? 'lớn' : 'thường') + '.');
    input.value = '';
  };
  reader.readAsText(file);
}

/* ================================================================
   Filtered apps
   ================================================================ */

/* Go dau tieng Viet (NFD) de tim kiem khong dau van tim duoc, vd "toan" -> "Toan"/"To&aacute;n". */
function foldVi(s) {
  return String(s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd').replace(/Đ/g, 'D')
    .toLowerCase();
}

function getFiltered() {
  var q = foldVi((document.getElementById('searchInput').value || '').trim());
  var fmt = STORE.typeFilterId;
  var grade = STORE.gradeFilterId;

  return STORE.apps.filter(function (app) {
    if (STORE.currentView === 'catalog' && STORE.currentSubject !== 'Tất cả' && app.subject !== STORE.currentSubject) return false;
    if (STORE.currentView === 'selected' && !STORE.selectedSet.has(app.id)) return false;
    if (STORE.currentView === 'installed' && !STORE.installedMap[app.id]) return false;
    if (fmt !== 'all' && app.install_type !== fmt) return false;
    if (!appMatchesGrade(app, grade)) return false;
    if (STORE.hideInstalled && STORE.currentView === 'catalog' && STORE.installedMap[app.id]) return false;
    if (q) {
      var hay = foldVi(app.name + ' ' + (app.subject || '') + ' ' + (app.summary || '') + ' ' + (app.package_or_exe || ''));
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
    document.getElementById('viewHeadSub').textContent = 'Chỉ hiển thị ứng dụng được xác nhận cài đặt thật (APT/Wine qua edu-exe-runner). Chế độ mô phỏng không tính vào đây.';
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
    /* Idea #33: say it *before* the install fails on a full disk. */
    var warn = document.getElementById('cartWarn');
    if (warn) {
      if (typeof STORE.freeMb === 'number' && d > STORE.freeMb) {
        warn.textContent = 'Vượt dung lượng trống (chỉ còn ' + formatMB(STORE.freeMb) + ')';
        warn.hidden = false;
      } else {
        // No problem to report: stay quiet instead of adding noise.
        warn.textContent = '';
        warn.hidden = true;
      }
    }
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
    if (action === 'set') {
      var wanted = Array.isArray(id) ? id.map(String) : [];
      STORE.selectedIds = wanted.filter(function (x, i) { return wanted.indexOf(x) === i; });
      STORE.selectedSet = new Set(STORE.selectedIds);
    } else if (action === 'clear') {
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

  var body = JSON.stringify(action === 'set' ? { action: action, ids: id } : { action: action, id: id });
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
      var lines = [];
      if (data.simulated) {
        lines.push('MÔ PHỎNG — KHÔNG CÀI ĐẶT THẬT');
        if (data.detail && data.detail.note) lines.push(data.detail.note);
        if (data.detail && data.detail.command) lines.push('Lệnh tương đương: ' + data.detail.command);
      } else {
        lines.push('[Đã cài đặt thật]');
        if (data.detail && data.detail.command) lines.push('Lệnh: ' + data.detail.command);
        if (data.detail && data.detail.mode) lines.push('Chế độ: ' + data.detail.mode);
      }
      lines.push('');
      lines.push(JSON.stringify(data, null, 2));
      logBox.textContent = lines.join('\n');
      renderSidebar();
      renderView();
      refreshDetailAfterInstall(appId, logBox);
    })
    .catch(function (e) {
      logBox.textContent = 'Lỗi: ' + String(e.message || e);
    });
}

/* Giữ nội dung logBox nhưng cập nhật lại badge/nút trong drawer sau khi cài xong. */
function refreshDetailAfterInstall(appId, logBox) {
  if (STORE._detailId !== appId) return;
  var app = STORE.apps.filter(function (a) { return a.id === appId; })[0];
  if (!app) return;
  var savedText = null, savedDisplay = null;
  if (logBox) { savedText = logBox.textContent; savedDisplay = logBox.style.display; }
  renderDetail(app);
  var newBox = document.getElementById('dResultBox');
  if (newBox && savedText !== null && savedDisplay === 'block') {
    newBox.textContent = savedText;
    newBox.style.display = 'block';
  }
}

function installAllSelected() {
  var ids = STORE.selectedIds.slice();
  if (ids.length === 0) return;
  var okReal = 0, simulated = 0, failed = 0;
  var failedIds = [];
  var next = function (i) {
    if (i >= ids.length) {
      renderSidebar();
      renderView();
      var msg = 'Hoàn tất: ' + okReal + ' cài thật, ' + simulated + ' mô phỏng, ' + failed + ' lỗi / ' + ids.length + ' ứng dụng';
      if (failedIds.length) msg += ' (lỗi: ' + failedIds.join(', ') + ')';
      showToast(msg);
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
        if (data.simulated) simulated++; else okReal++;
        next(i + 1);
      })
      .catch(function () {
        failed++;
        failedIds.push(ids[i]);
        next(i + 1);
      });
  };
  next(0);
}

function downloadLabScript() {
  var sel = STORE.apps.filter(function (a) { return STORE.selectedSet.has(a.id); });
  if (sel.length === 0) { showToast('Chưa chọn ứng dụng nào'); return; }
  var aptPkgs = sel.filter(function (a) { return a.install_type === 'apt'; }).map(function (a) { return a.package_or_exe; });
  var exeApps = sel.filter(function (a) { return a.install_type === 'wine_exe'; }).map(function (a) { return a.package_or_exe; });
  var lines = [
    '#!/usr/bin/env bash',
    'set -euo pipefail',
    '# Kịch bản tham khảo cho phòng máy TrueOS (i3-7100 / 4GB RAM / 1TB HDD).',
    '#',
    '# LƯU Ý QUAN TRỌNG:',
    '#  - Đây là kịch bản THAM KHẢO, không phải trình cài đặt hoàn chỉnh.',
    '#  - Phần apt-get cần chạy với quyền root và kho apt hợp lệ (mạng/nội bộ).',
    '#  - Các file .exe trong repo hiện là fixture thử 128 byte, KHÔNG phải bộ cài thật.',
    '#    Script sẽ bỏ qua (không cài) các fixture thay vì giả vờ cài thành công.',
    '#  - Để cài thật các app Wine, cần bộ cài .exe thật, wine64 và prefix hợp lệ.',
    '#  - Hãy đọc và chỉnh sửa trước khi chạy; không chạy trên máy đang dùng nếu chưa kiểm tra.',
    ''
  ];
  lines.push('if [ "$(id -u)" != "0" ]; then');
  lines.push('  echo "Lỗi: hãy chạy bằng root (sudo bash cai_phong_may_trueos.sh)." >&2');
  lines.push('  exit 1');
  lines.push('fi');
  lines.push('');
  if (aptPkgs.length > 0) {
    lines.push('if command -v apt-get >/dev/null 2>&1; then');
    lines.push('  echo "==> apt-get: ' + aptPkgs.join(' ') + '"');
    lines.push('  apt-get update');
    lines.push('  apt-get install -y --no-install-recommends ' + aptPkgs.join(' '));
    lines.push('else');
    lines.push('  echo "Không tìm thấy apt-get: bỏ qua phần APT." >&2');
    lines.push('fi');
    lines.push('');
  }
  if (exeApps.length > 0) {
    lines.push('SAMPLE_DIR="/opt/trueos/demo-kit/assets/sample_app"');
    lines.push('if ! command -v edu-exe-runner >/dev/null 2>&1; then');
    lines.push('  echo "Không tìm thấy edu-exe-runner: bỏ qua phần ứng dụng .exe." >&2');
    lines.push('else');
    lines.push('  if ! command -v wine64 >/dev/null 2>&1; then');
    lines.push('    echo "CẢNH BÁO: không có wine64; các app .exe sẽ không chạy được." >&2');
    lines.push('  fi');
    exeApps.forEach(function (exe) {
      lines.push('  installer="$SAMPLE_DIR/' + exe + '"');
      lines.push('  if [ ! -f "$installer" ]; then');
      lines.push('    echo "Bỏ qua ' + exe + ': không tìm thấy tại $installer (bộ cài chưa được đóng gói)." >&2');
      lines.push('    continue');
      lines.push('  fi');
      lines.push('  size=$(wc -c < "$installer" | tr -d " ")');
      lines.push('  if [ "$size" -le 1024 ]; then');
      lines.push('    echo "Bỏ qua ' + exe + ': tệp ${size} byte là fixture thử nghiệm, không phải bộ cài thật." >&2');
      lines.push('    continue');
      lines.push('  fi');
      lines.push('  echo "==> edu-exe-runner $installer"');
      lines.push('  edu-exe-runner "$installer" --low-ram || echo "Lỗi khi chạy ' + exe + '" >&2');
    });
    lines.push('fi');
    lines.push('');
  }
  lines.push('echo "Hoàn tất kịch bản tham khảo. Hãy kiểm tra lại từng ứng dụng đã cài."');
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
