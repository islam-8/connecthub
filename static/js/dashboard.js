/* ==========================================================================
   ConnectHub — dashboard.js
   منطق الواجهة الأمامية: التنقل، الاتصال بواجهات API، الرسوم البيانية الحية،
   ومخطط الأقمار الصناعية القطبي.
   ========================================================================== */

const API = '/api';
let currentSection = 'dashboard';
let refreshInterval = 5000;
let refreshTimer = null;
let currentModemId = null;
const chartHistories = {};

/* ---------------------------------------------------------------------- */
/*  أدوات مساعدة عامة                                                     */
/* ---------------------------------------------------------------------- */
async function apiGet(path) {
  try {
    const res = await fetch(API + path);
    return await res.json();
  } catch (e) {
    return { error: true, available: false, message: 'تعذر الاتصال بالخادم' };
  }
}

async function apiPost(path, body) {
  try {
    const res = await fetch(API + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {}),
    });
    return await res.json();
  } catch (e) {
    return { success: false, message: 'تعذر الاتصال بالخادم' };
  }
}

function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

function formatBytes(bytes) {
  if (bytes === null || bytes === undefined || isNaN(bytes)) return '—';
  const abs = Math.abs(bytes);
  if (abs < 1024) return bytes.toFixed(0) + ' B';
  if (abs < 1024 ** 2) return (bytes / 1024).toFixed(1) + ' KB';
  if (abs < 1024 ** 3) return (bytes / 1024 ** 2).toFixed(1) + ' MB';
  return (bytes / 1024 ** 3).toFixed(2) + ' GB';
}
function formatSpeed(bps) { return formatBytes(bps) + '/s'; }

function showToast(message, isError = false) {
  if (!message) return;
  const stack = document.getElementById('toast-stack');
  const toast = document.createElement('div');
  toast.className = 'toast' + (isError ? ' error' : '');
  toast.textContent = message;
  stack.appendChild(toast);
  setTimeout(() => {
    toast.style.transition = 'opacity 300ms ease';
    toast.style.opacity = '0';
    setTimeout(() => toast.remove(), 320);
  }, 3800);
}

/* ---------------------------------------------------------------------- */
/*  التنقل بين الأقسام                                                    */
/* ---------------------------------------------------------------------- */
const SECTION_TITLES = {
  dashboard: 'لوحة التحكم', wifi: 'الواي فاي', bluetooth: 'البلوتوث',
  cellular: 'الاتصال الخلوي', satellite: 'الاتصال الفضائي', internet: 'الإنترنت',
  monitor: 'مراقبة الشبكة', settings: 'الإعدادات',
};

function initNavigation() {
  document.querySelectorAll('.nav-item').forEach((item) => {
    item.addEventListener('click', () => showSection(item.dataset.section));
  });
}

function showSection(section) {
  document.querySelectorAll('.section').forEach((s) => s.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach((n) => n.classList.remove('active'));
  document.getElementById('section-' + section)?.classList.add('active');
  document.querySelector(`.nav-item[data-section="${section}"]`)?.classList.add('active');
  document.getElementById('section-title').textContent = SECTION_TITLES[section] || '';
  currentSection = section;
  loadSection(section);
}

function loadSection(section) {
  switch (section) {
    case 'dashboard': loadDashboard(); break;
    case 'wifi': loadWifiStatus(); loadSavedWifi(); break;
    case 'bluetooth': loadBtStatus(); loadPairedBt(); break;
    case 'cellular': loadCellular(); break;
    case 'satellite': loadSatellite(); break;
    case 'internet': loadInternetStatus(); break;
    case 'monitor': loadMonitor(); break;
    case 'settings': loadSettings(); break;
  }
}

/* ---------------------------------------------------------------------- */
/*  الساعة والمظهر                                                        */
/* ---------------------------------------------------------------------- */
function startClock() {
  const clockEl = document.getElementById('clock');
  const pad = (n) => n.toString().padStart(2, '0');
  const tick = () => {
    const now = new Date();
    clockEl.textContent = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
  };
  tick();
  setInterval(tick, 1000);
}

function initTheme() {
  const saved = localStorage.getItem('connecthub-theme') || 'dark';
  document.documentElement.setAttribute('data-theme', saved);
}
function toggleTheme() {
  const current = document.documentElement.getAttribute('data-theme') || 'dark';
  const next = current === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem('connecthub-theme', next);
}

/* ---------------------------------------------------------------------- */
/*  لوحة التحكم الرئيسية (نظرة عامة)                                      */
/* ---------------------------------------------------------------------- */
const CARD_META = {
  wifi: { icon: 'wifi', title: 'الواي فاي' },
  bluetooth: { icon: 'bluetooth', title: 'البلوتوث' },
  cellular: { icon: 'cellular', title: 'الاتصال الخلوي' },
  satellite: { icon: 'satellite', title: 'الاتصال الفضائي' },
  internet: { icon: 'internet', title: 'الإنترنت' },
};

function cardShell(key, connected, valueText, subText) {
  const meta = CARD_META[key];
  const div = document.createElement('div');
  div.className = 'overview-card' + (connected ? ' connected' : '');
  div.tabIndex = 0;
  div.setAttribute('role', 'button');
  div.setAttribute('aria-label', meta.title);
  const activate = () => showSection(key);
  div.addEventListener('click', activate);
  div.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); activate(); }
  });
  div.innerHTML = `
    <div class="overview-card-head">
      <span class="overview-card-icon" data-icon="${meta.icon}"></span>
      <span class="overview-card-status ${connected ? 'on' : 'off'}"></span>
    </div>
    <span class="overview-card-title">${meta.title}</span>
    <span class="overview-card-value">${escapeHtml(valueText)}</span>
    <span class="overview-card-sub">${escapeHtml(subText)}</span>
  `;
  return div;
}

function buildWifiCard(w) {
  if (!w || !w.available) return cardShell('wifi', false, 'غير متاح', w?.error || '—');
  if (w.connected) return cardShell('wifi', true, w.ssid || 'متصل', (w.signal != null ? w.signal + '%' : '') + (w.ip_address ? ' · ' + w.ip_address : ''));
  return cardShell('wifi', false, 'غير متصل', w.radio_on === false ? 'الواي فاي متوقف' : 'لا يوجد اتصال حالي');
}
function buildBluetoothCard(b) {
  if (!b || !b.available) return cardShell('bluetooth', false, 'غير متاح', b?.error || '—');
  if (!b.powered) return cardShell('bluetooth', false, 'متوقف', 'اضغط للتفعيل');
  const count = b.connected_count || 0;
  return cardShell('bluetooth', count > 0, count > 0 ? `${count} جهاز متصل` : 'مفعّل', count > 0 ? (b.connected_devices[0]?.name || '') : 'لا أجهزة متصلة');
}
function buildCellularCard(c) {
  if (!c || !c.available) return cardShell('cellular', false, 'غير متاح', c?.error || '—');
  if (!c.modem_found) return cardShell('cellular', false, 'لا يوجد مودم', 'لم يتم العثور على مودم خلوي');
  return cardShell('cellular', !!c.connected, c.connected ? 'متصل' : 'غير متصل', [c.operator, c.network_type].filter(Boolean).join(' · ') || '—');
}
function buildSatelliteCard(s) {
  if (!s || !s.available) return cardShell('satellite', false, 'غير متاح', s?.error || 'gpsd غير متصل');
  const hasFix = (s.fix_code || 0) >= 2;
  return cardShell('satellite', hasFix, s.fix_mode || '—', `${s.satellites_used || 0}/${s.satellites_visible || 0} أقمار`);
}
function buildInternetCard(i) {
  if (!i) return cardShell('internet', false, 'غير معروف', '—');
  return cardShell('internet', !!i.connected, i.connected ? 'متصل' : 'غير متصل', i.public_ip || (i.connected ? '' : 'تحقق من الاتصال'));
}

function setDot(key, isOn) {
  const dot = document.getElementById('dot-' + key);
  if (!dot) return;
  dot.classList.remove('on', 'off');
  dot.classList.add(isOn ? 'on' : 'off');
}

async function loadDashboard() {
  const data = await apiGet('/overview');
  const container = document.getElementById('overview-cards');
  container.innerHTML = '';
  container.appendChild(buildWifiCard(data.wifi));
  container.appendChild(buildBluetoothCard(data.bluetooth));
  container.appendChild(buildCellularCard(data.cellular));
  container.appendChild(buildSatelliteCard(data.satellite));
  container.appendChild(buildInternetCard(data.internet));

  setDot('wifi', !!data.wifi?.connected);
  setDot('bluetooth', (data.bluetooth?.connected_count || 0) > 0);
  setDot('cellular', !!data.cellular?.connected);
  setDot('satellite', (data.satellite?.fix_code || 0) >= 2);
  setDot('internet', !!data.internet?.connected);
  const anyIssue = [data.wifi, data.bluetooth, data.cellular, data.satellite].some((d) => d && d.available === false);
  setDot('dashboard', !!data.internet?.connected && !anyIssue);

  loadSystemInfo();
}

async function loadSystemInfo() {
  const info = await apiGet('/system/info');
  const list = document.getElementById('system-info-list');
  list.innerHTML = `
    <div class="kv-row"><dt>اسم الجهاز</dt><dd>${escapeHtml(info.hostname || '—')}</dd></div>
    <div class="kv-row"><dt>النواة (Kernel)</dt><dd>${escapeHtml(info.kernel || '—')}</dd></div>
    <div class="kv-row"><dt>مدة التشغيل</dt><dd>${escapeHtml(info.uptime || '—')}</dd></div>
  `;
}

/* ---------------------------------------------------------------------- */
/*  الواي فاي                                                              */
/* ---------------------------------------------------------------------- */
async function loadWifiStatus() {
  const s = await apiGet('/wifi/status');
  const led = document.getElementById('wifi-led');
  const title = document.getElementById('wifi-status-title');
  const sub = document.getElementById('wifi-status-sub');
  const radioBtn = document.getElementById('wifi-toggle-radio');

  led.className = 'status-led';
  if (!s.available) {
    led.classList.add('off');
    title.textContent = 'غير متاح';
    sub.textContent = s.error || 'تعذر الوصول إلى NetworkManager';
    return;
  }
  if (s.connected) {
    led.classList.add('on');
    title.textContent = s.ssid || 'متصل';
    sub.textContent = [s.ip_address, s.signal != null ? `قوة الإشارة ${s.signal}%` : null, s.security].filter(Boolean).join(' · ');
  } else {
    led.classList.add(s.radio_on === false ? 'off' : 'pending');
    title.textContent = s.radio_on === false ? 'الواي فاي متوقف' : 'غير متصل';
    sub.textContent = s.device ? `الواجهة: ${s.device}` : '—';
  }
  radioBtn.textContent = s.radio_on === false ? 'تشغيل الواي فاي' : 'إيقاف الواي فاي';
  radioBtn.dataset.enabled = s.radio_on === false ? 'false' : 'true';
}

function signalDotsHtml(percent) {
  let cls = 's1';
  if (percent >= 75) cls = 's4'; else if (percent >= 50) cls = 's3'; else if (percent >= 25) cls = 's2';
  return `<span class="signal-dots ${cls}"><span></span><span></span><span></span><span></span></span>`;
}

function renderWifiNetworkItem(n) {
  const div = document.createElement('div');
  div.className = 'list-item';
  const isOpen = n.security === 'مفتوحة';
  div.innerHTML = `
    <span class="list-item-icon" data-icon="wifi"></span>
    <div class="list-item-body">
      <div class="list-item-title">${escapeHtml(n.ssid)}${n.in_use ? ' · متصل الآن' : ''}</div>
      <div class="list-item-sub">${signalDotsHtml(n.signal)} ${n.signal}% · ${escapeHtml(n.security)}</div>
    </div>
    <div class="list-item-actions">
      <button class="btn btn-primary btn-connect">${n.in_use ? 'متصل' : 'اتصال'}</button>
    </div>
  `;
  const connectBtn = div.querySelector('.btn-connect');
  if (n.in_use) connectBtn.disabled = true;
  connectBtn.addEventListener('click', () => {
    if (isOpen) {
      connectWifiHandler(n.ssid, null);
    } else {
      const pwd = prompt(`كلمة مرور شبكة «${n.ssid}»:`);
      if (pwd !== null) connectWifiHandler(n.ssid, pwd);
    }
  });
  return div;
}

async function scanWifi() {
  const btn = document.getElementById('wifi-scan-btn');
  const list = document.getElementById('wifi-network-list');
  const countLabel = document.getElementById('wifi-scan-count');
  btn.disabled = true; btn.textContent = 'جارِ الفحص…';
  list.innerHTML = '<p class="empty-state">جارِ البحث عن شبكات قريبة…</p>';

  const data = await apiGet('/wifi/scan');
  btn.disabled = false; btn.textContent = 'فحص الشبكات';

  if (!data.available) {
    list.innerHTML = `<p class="empty-state">${escapeHtml(data.error || 'تعذر الفحص')}</p>`;
    return;
  }
  if (!data.networks.length) {
    list.innerHTML = '<p class="empty-state">لم يتم العثور على شبكات</p>';
    return;
  }
  countLabel.textContent = `${data.networks.length} شبكة`;
  list.innerHTML = '';
  data.networks.forEach((n) => list.appendChild(renderWifiNetworkItem(n)));
}

async function connectWifiHandler(ssid, password) {
  showToast(`جارِ الاتصال بشبكة «${ssid}»…`);
  const res = await apiPost('/wifi/connect', { ssid, password });
  showToast(res.message || (res.success ? 'تم الاتصال' : 'فشل الاتصال'), !res.success);
  loadWifiStatus();
  if (currentSection === 'dashboard') loadDashboard();
}

async function loadSavedWifi() {
  const data = await apiGet('/wifi/saved');
  const list = document.getElementById('wifi-saved-list');
  if (!data.networks || !data.networks.length) {
    list.innerHTML = '<p class="empty-state">لا توجد شبكات محفوظة</p>';
    return;
  }
  list.innerHTML = '';
  data.networks.forEach((n) => {
    const div = document.createElement('div');
    div.className = 'list-item';
    div.innerHTML = `
      <span class="list-item-icon" data-icon="wifi"></span>
      <div class="list-item-body">
        <div class="list-item-title">${escapeHtml(n.ssid)}</div>
        <div class="list-item-sub">${n.autoconnect ? 'اتصال تلقائي مفعّل' : 'اتصال تلقائي متوقف'}</div>
      </div>
      <div class="list-item-actions"><button class="btn btn-ghost btn-forget">نسيان</button></div>
    `;
    div.querySelector('.btn-forget').addEventListener('click', async () => {
      const res = await apiPost('/wifi/forget', { ssid: n.ssid });
      showToast(res.success ? `تم نسيان «${n.ssid}»` : 'فشل الحذف', !res.success);
      loadSavedWifi();
    });
    list.appendChild(div);
  });
}

function bindWifiEvents() {
  document.getElementById('wifi-scan-btn').addEventListener('click', scanWifi);
  document.getElementById('wifi-disconnect-btn').addEventListener('click', async () => {
    const res = await apiPost('/wifi/disconnect', {});
    showToast(res.message || '', !res.success);
    loadWifiStatus();
  });
  document.getElementById('wifi-toggle-radio').addEventListener('click', async (e) => {
    const enable = e.target.dataset.enabled === 'false';
    e.target.disabled = true;
    await apiPost('/wifi/radio', { enabled: enable });
    setTimeout(() => { e.target.disabled = false; loadWifiStatus(); }, 1000);
  });
  document.getElementById('hotspot-create-btn').addEventListener('click', async () => {
    const ssid = document.getElementById('hotspot-ssid').value.trim();
    const password = document.getElementById('hotspot-password').value;
    const res = await apiPost('/wifi/hotspot', { ssid, password });
    showToast(res.message || '', !res.success);
    loadWifiStatus();
  });
}

/* ---------------------------------------------------------------------- */
/*  البلوتوث                                                               */
/* ---------------------------------------------------------------------- */
async function loadBtStatus() {
  const s = await apiGet('/bluetooth/status');
  const led = document.getElementById('bt-led');
  const title = document.getElementById('bt-status-title');
  const sub = document.getElementById('bt-status-sub');
  const powerBtn = document.getElementById('bt-toggle-power');

  led.className = 'status-led';
  if (!s.available) {
    led.classList.add('off');
    title.textContent = 'غير متاح';
    sub.textContent = s.error || 'تعذر الوصول إلى محول البلوتوث';
    return;
  }
  if (!s.powered) {
    led.classList.add('off');
    title.textContent = 'البلوتوث متوقف';
    sub.textContent = s.name || '—';
    powerBtn.textContent = 'تشغيل البلوتوث';
    powerBtn.dataset.on = 'false';
    return;
  }
  led.classList.add((s.connected_count || 0) > 0 ? 'on' : 'pending');
  title.textContent = s.name || 'مفعّل';
  sub.textContent = (s.connected_count || 0) > 0 ? `${s.connected_count} جهاز متصل` : 'لا توجد أجهزة متصلة';
  powerBtn.textContent = 'إيقاف البلوتوث';
  powerBtn.dataset.on = 'true';
}

function renderBtDeviceItem(d, isPaired) {
  const div = document.createElement('div');
  div.className = 'list-item';
  const iconType = ['headphones', 'phone'].includes(d.type) ? d.type : 'device';
  let actionsHtml = isPaired
    ? (d.connected ? '<button class="btn btn-ghost btn-disconnect">قطع</button>' : '<button class="btn btn-primary btn-connect">اتصال</button>') + '<button class="btn btn-ghost btn-remove">حذف</button>'
    : '<button class="btn btn-primary btn-pair">إقران</button>';

  div.innerHTML = `
    <span class="list-item-icon" data-icon="${iconType}"></span>
    <div class="list-item-body">
      <div class="list-item-title">${escapeHtml(d.name || d.mac)}</div>
      <div class="list-item-sub">${d.mac}${isPaired && d.connected ? ' · متصل' : ''}</div>
    </div>
    <div class="list-item-actions">${actionsHtml}</div>
  `;

  if (isPaired) {
    div.querySelector('.btn-remove')?.addEventListener('click', async () => {
      await apiPost('/bluetooth/remove', { mac: d.mac });
      showToast('تم حذف الجهاز');
      loadPairedBt();
    });
    div.querySelector('.btn-connect')?.addEventListener('click', async () => {
      const res = await apiPost('/bluetooth/connect', { mac: d.mac });
      showToast(res.message || '', !res.success);
      loadPairedBt();
    });
    div.querySelector('.btn-disconnect')?.addEventListener('click', async () => {
      await apiPost('/bluetooth/disconnect', { mac: d.mac });
      loadPairedBt();
    });
  } else {
    div.querySelector('.btn-pair').addEventListener('click', async () => {
      showToast(`جارِ إقران «${d.name || d.mac}»…`);
      const res = await apiPost('/bluetooth/pair', { mac: d.mac });
      showToast(res.message || '', !res.success);
      if (res.success) loadPairedBt();
    });
  }
  return div;
}

async function scanBtHandler() {
  const btn = document.getElementById('bt-scan-btn');
  const list = document.getElementById('bt-discovered-list');
  btn.disabled = true; btn.textContent = 'جارِ الفحص…';
  list.innerHTML = '<p class="empty-state">جارِ البحث عن أجهزة قريبة…</p>';

  const data = await apiGet('/bluetooth/scan');
  btn.disabled = false; btn.textContent = 'فحص الأجهزة (٨ ثوانٍ)';

  if (!data.available) { list.innerHTML = `<p class="empty-state">${escapeHtml(data.error || 'تعذر الفحص')}</p>`; return; }
  if (!data.devices.length) { list.innerHTML = '<p class="empty-state">لم يتم العثور على أجهزة</p>'; return; }
  list.innerHTML = '';
  data.devices.forEach((d) => list.appendChild(renderBtDeviceItem(d, false)));
}

async function loadPairedBt() {
  const data = await apiGet('/bluetooth/paired');
  const list = document.getElementById('bt-paired-list');
  if (!data.devices || !data.devices.length) { list.innerHTML = '<p class="empty-state">لا توجد أجهزة مقترنة</p>'; return; }
  list.innerHTML = '';
  data.devices.forEach((d) => list.appendChild(renderBtDeviceItem(d, true)));
}

function bindBluetoothEvents() {
  document.getElementById('bt-scan-btn').addEventListener('click', scanBtHandler);
  document.getElementById('bt-toggle-power').addEventListener('click', async (e) => {
    const turnOn = e.target.dataset.on === 'false';
    e.target.disabled = true;
    await apiPost('/bluetooth/power', { power: turnOn });
    setTimeout(() => { e.target.disabled = false; loadBtStatus(); }, 1000);
  });
}

/* ---------------------------------------------------------------------- */
/*  الاتصال الخلوي                                                         */
/* ---------------------------------------------------------------------- */
function resetSignalMeter(percent) {
  const bars = document.querySelectorAll('#cellular-signal-meter .signal-bar');
  const level = Math.ceil((percent / 100) * 5);
  bars.forEach((bar, i) => {
    bar.classList.remove('active', 'warn');
    if (i < level) bar.classList.add(percent < 40 ? 'warn' : 'active');
  });
}

async function loadCellular() {
  const modemsData = await apiGet('/cellular/modems');
  const led = document.getElementById('cellular-led');
  const title = document.getElementById('cellular-status-title');
  const sub = document.getElementById('cellular-status-sub');
  const infoList = document.getElementById('cellular-info-list');

  led.className = 'status-led';
  if (!modemsData.available) {
    led.classList.add('off');
    title.textContent = 'غير متاح';
    sub.textContent = modemsData.error || 'ModemManager غير مثبت';
    resetSignalMeter(0);
    return;
  }
  if (!modemsData.modems.length) {
    led.classList.add('off');
    title.textContent = 'لا يوجد مودم';
    sub.textContent = 'لم يتم العثور على مودم خلوي متصل بالجهاز';
    infoList.innerHTML = `
      <div class="kv-row"><dt>المشغّل</dt><dd>—</dd></div>
      <div class="kv-row"><dt>نوع الشبكة</dt><dd>—</dd></div>
      <div class="kv-row"><dt>قوة الإشارة</dt><dd>—</dd></div>`;
    resetSignalMeter(0);
    return;
  }

  currentModemId = modemsData.modems[0].id;
  const status = await apiGet('/cellular/status/' + currentModemId);
  if (status.error) {
    led.classList.add('off');
    title.textContent = 'خطأ في قراءة المودم';
    sub.textContent = status.error;
    return;
  }

  const connected = status.state === 'connected';
  led.classList.add(connected ? 'on' : 'pending');
  title.textContent = connected ? 'متصل ببيانات الجوال' : (status.state || 'جاهز');
  sub.textContent = [status.manufacturer, status.model].filter(Boolean).join(' ') || `المودم: ${currentModemId}`;

  infoList.innerHTML = `
    <div class="kv-row"><dt>المشغّل</dt><dd>${escapeHtml(status.operator_name || '—')}</dd></div>
    <div class="kv-row"><dt>نوع الشبكة</dt><dd>${escapeHtml(status.access_tech || '—')}</dd></div>
    <div class="kv-row"><dt>قوة الإشارة</dt><dd>${status.signal_quality != null ? status.signal_quality + '%' : '—'}</dd></div>
    <div class="kv-row"><dt>حالة التسجيل</dt><dd>${escapeHtml(status.registration_state || '—')}</dd></div>
  `;
  resetSignalMeter(status.signal_quality || 0);
}

function bindCellularEvents() {
  document.getElementById('cellular-connect-btn').addEventListener('click', async () => {
    const apn = document.getElementById('cellular-apn').value.trim();
    if (!currentModemId) { showToast('لا يوجد مودم متاح', true); return; }
    const res = await apiPost('/cellular/connect', { modem_id: currentModemId, apn });
    showToast(res.message || '', !res.success);
    loadCellular();
  });
  document.getElementById('cellular-disconnect-btn').addEventListener('click', async () => {
    if (!currentModemId) return;
    await apiPost('/cellular/disconnect', { modem_id: currentModemId });
    loadCellular();
  });
  document.getElementById('sms-send-btn').addEventListener('click', async () => {
    const number = document.getElementById('sms-number').value.trim();
    const text = document.getElementById('sms-text').value.trim();
    if (!currentModemId) { showToast('لا يوجد مودم متاح', true); return; }
    const res = await apiPost('/cellular/sms/send', { modem_id: currentModemId, number, text });
    showToast(res.message || '', !res.success);
    if (res.success) { document.getElementById('sms-number').value = ''; document.getElementById('sms-text').value = ''; }
  });
}

/* ---------------------------------------------------------------------- */
/*  الاتصال الفضائي (الأقمار الصناعية)                                     */
/* ---------------------------------------------------------------------- */
function renderSkyView(satellites) {
  const svg = document.getElementById('sky-view');
  const W = 300, H = 300, cx = 150, cy = 150, R = 130;
  let html = '';

  [1, 0.667, 0.333].forEach((f) => {
    html += `<circle cx="${cx}" cy="${cy}" r="${R * f}" fill="none" stroke="var(--grid-line)" stroke-width="1"/>`;
  });
  html += `<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="var(--grid-line)" stroke-width="1.4"/>`;
  [0, 45, 90, 135].forEach((deg) => {
    const rad = (deg * Math.PI) / 180;
    const x1 = cx - R * Math.sin(rad), y1 = cy + R * Math.cos(rad);
    const x2 = cx + R * Math.sin(rad), y2 = cy - R * Math.cos(rad);
    html += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="var(--grid-line)" stroke-width="1"/>`;
  });
  html += `<text x="${cx}" y="14" text-anchor="middle" class="sky-label">N</text>`;
  html += `<text x="${cx}" y="${H - 6}" text-anchor="middle" class="sky-label">S</text>`;
  html += `<text x="${W - 8}" y="${cy + 4}" text-anchor="middle" class="sky-label">E</text>`;
  html += `<text x="8" y="${cy + 4}" text-anchor="middle" class="sky-label">W</text>`;

  satellites.forEach((sat) => {
    if (sat.elevation == null || sat.azimuth == null) return;
    const r = R * (1 - Math.max(0, Math.min(90, sat.elevation)) / 90);
    const rad = (sat.azimuth * Math.PI) / 180;
    const x = cx + r * Math.sin(rad);
    const y = cy - r * Math.cos(rad);
    const snr = sat.snr || 0;
    const radius = 4 + Math.min(snr, 45) / 45 * 5;
    const color = sat.used ? 'var(--signal-cyan)' : 'var(--dial-amber)';
    html += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${radius.toFixed(1)}" fill="${color}" opacity="${sat.used ? 0.9 : 0.5}"><title>${escapeHtml(sat.system)} PRN${sat.prn} · SNR ${snr}dB</title></circle>`;
  });

  svg.innerHTML = html;
}

async function loadSatellite() {
  const status = await apiGet('/satellite/status');
  const led = document.getElementById('sat-led');
  const title = document.getElementById('sat-status-title');
  const sub = document.getElementById('sat-status-sub');
  const posList = document.getElementById('sat-position-list');

  led.className = 'status-led';
  if (!status.available) {
    led.classList.add('off');
    title.textContent = 'غير متاح';
    sub.textContent = status.error || 'gpsd غير متصل';
    renderSkyView([]);
    document.getElementById('sat-list').innerHTML = '<p class="empty-state">لا توجد بيانات — تأكد من تشغيل gpsd واتصال جهاز GNSS/فضائي</p>';
    return;
  }

  const hasFix = (status.fix_code || 0) >= 2;
  led.classList.add(hasFix ? 'on' : 'pending');
  title.textContent = status.fix_mode || 'جارِ البحث…';
  sub.textContent = `${status.satellites_used || 0} من ${status.satellites_visible || 0} أقمار مستخدَمة للتثبيت`;

  posList.innerHTML = `
    <div class="kv-row"><dt>خط العرض</dt><dd>${status.latitude != null ? status.latitude.toFixed(5) : '—'}</dd></div>
    <div class="kv-row"><dt>خط الطول</dt><dd>${status.longitude != null ? status.longitude.toFixed(5) : '—'}</dd></div>
    <div class="kv-row"><dt>الارتفاع</dt><dd>${status.altitude != null ? status.altitude.toFixed(1) + ' م' : '—'}</dd></div>
    <div class="kv-row"><dt>السرعة</dt><dd>${status.speed != null ? status.speed.toFixed(1) + ' م/ث' : '—'}</dd></div>
    <div class="kv-row"><dt>أقمار مستخدَمة</dt><dd>${status.satellites_used || 0} / ${status.satellites_visible || 0}</dd></div>
  `;

  const satData = await apiGet('/satellite/satellites');
  const sats = satData.available ? satData.satellites : [];
  renderSkyView(sats);

  const listEl = document.getElementById('sat-list');
  if (!sats.length) {
    listEl.innerHTML = '<p class="empty-state">لا توجد أقمار مرئية حالياً</p>';
  } else {
    listEl.innerHTML = '';
    sats.slice(0, 14).forEach((s) => {
      const div = document.createElement('div');
      div.className = 'list-item';
      div.innerHTML = `
        <span class="list-item-icon" data-icon="satellite"></span>
        <div class="list-item-body">
          <div class="list-item-title">${escapeHtml(s.system)} PRN ${s.prn}</div>
          <div class="list-item-sub">ارتفاع ${s.elevation}° · اتجاه ${s.azimuth}° · SNR ${s.snr}dB</div>
        </div>
        <div class="list-item-actions">${s.used ? '<span class="chip">مستخدَم</span>' : ''}</div>
      `;
      listEl.appendChild(div);
    });
  }
}

/* ---------------------------------------------------------------------- */
/*  الإنترنت                                                               */
/* ---------------------------------------------------------------------- */
async function loadInternetStatus() {
  const s = await apiGet('/internet/status');
  const led = document.getElementById('net-led');
  const title = document.getElementById('net-status-title');
  const sub = document.getElementById('net-status-sub');

  led.className = 'status-led';
  led.classList.add(s.connected ? 'on' : 'off');
  title.textContent = s.connected ? 'متصل بالإنترنت' : 'لا يوجد اتصال بالإنترنت';
  sub.textContent = s.connected
    ? [s.public_ip ? 'IP عام: ' + s.public_ip : null, s.local_ip ? 'IP محلي: ' + s.local_ip : null].filter(Boolean).join(' · ')
    : 'تحقق من اتصال الشبكة';
}

function bindInternetEvents() {
  document.getElementById('speedtest-btn').addEventListener('click', async () => {
    const btn = document.getElementById('speedtest-btn');
    btn.disabled = true; btn.textContent = 'جارِ الاختبار… قد يستغرق دقيقة';
    ['speed-download', 'speed-upload', 'speed-ping'].forEach((id) => (document.getElementById(id).textContent = '…'));

    const res = await apiGet('/internet/speedtest');
    btn.disabled = false; btn.textContent = 'بدء اختبار السرعة';

    if (!res.available) {
      showToast(res.error || 'تعذر إجراء اختبار السرعة', true);
      ['speed-download', 'speed-upload', 'speed-ping'].forEach((id) => (document.getElementById(id).textContent = '—'));
      return;
    }
    document.getElementById('speed-download').textContent = res.download_mbps;
    document.getElementById('speed-upload').textContent = res.upload_mbps;
    document.getElementById('speed-ping').textContent = res.ping_ms;
  });

  document.getElementById('ping-btn').addEventListener('click', async () => {
    const host = document.getElementById('ping-host').value.trim() || '8.8.8.8';
    const out = document.getElementById('ping-output');
    out.textContent = 'جارِ التنفيذ…';
    const res = await apiPost('/internet/ping', { host, count: 4 });
    out.textContent = res.raw || res.error || 'لا توجد نتيجة';
  });

  document.getElementById('trace-btn').addEventListener('click', async () => {
    const host = document.getElementById('trace-host').value.trim() || '8.8.8.8';
    const out = document.getElementById('trace-output');
    out.textContent = 'جارِ التنفيذ… قد يستغرق بضع ثوانٍ';
    const res = await apiPost('/internet/traceroute', { host });
    out.textContent = res.raw || res.error || 'لا توجد نتيجة';
  });

  document.getElementById('dns-btn').addEventListener('click', async () => {
    const domain = document.getElementById('dns-domain').value.trim();
    const out = document.getElementById('dns-output');
    if (!domain) { out.textContent = 'أدخل اسم نطاق أولاً'; return; }
    out.textContent = 'جارِ البحث…';
    const res = await apiPost('/internet/dns', { domain });
    out.textContent = res.success ? `${res.domain} → ${res.ip}` : (res.error || 'فشل البحث');
  });
}

/* ---------------------------------------------------------------------- */
/*  مراقبة الشبكة + الرسوم البيانية الحية                                  */
/* ---------------------------------------------------------------------- */
function pushHistory(canvasId, rx, tx, maxPoints = 40) {
  if (!chartHistories[canvasId]) chartHistories[canvasId] = { rx: [], tx: [] };
  const h = chartHistories[canvasId];
  h.rx.push(rx); h.tx.push(tx);
  if (h.rx.length > maxPoints) h.rx.shift();
  if (h.tx.length > maxPoints) h.tx.shift();
  return h;
}

function drawTrafficChart(canvasId, history) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || !canvas.offsetParent) return; // تخطَّ الرسم إن كان القسم غير ظاهر حالياً
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const cssW = canvas.clientWidth || 300;
  const cssH = canvas.clientHeight || parseInt(canvas.getAttribute('height'), 10) || 140;

  if (canvas.width !== Math.round(cssW * dpr) || canvas.height !== Math.round(cssH * dpr)) {
    canvas.width = Math.round(cssW * dpr);
    canvas.height = Math.round(cssH * dpr);
  }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, cssW, cssH);

  const styles = getComputedStyle(document.documentElement);
  const gridColor = styles.getPropertyValue('--grid-line').trim();
  const cyan = styles.getPropertyValue('--signal-cyan').trim();
  const amber = styles.getPropertyValue('--dial-amber').trim();

  ctx.strokeStyle = gridColor; ctx.lineWidth = 1;
  for (let i = 0; i <= 3; i++) {
    const y = (cssH / 3) * i;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(cssW, y); ctx.stroke();
  }

  const maxVal = Math.max(...history.rx, ...history.tx, 1024);
  function drawLine(data, color) {
    if (data.length < 2) return;
    ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.beginPath();
    data.forEach((v, i) => {
      const x = (i / (data.length - 1)) * cssW;
      const y = cssH - (v / maxVal) * (cssH - 10) - 5;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.stroke();
  }
  drawLine(history.rx, cyan);
  drawLine(history.tx, amber);
}

async function tickMonitorTraffic() {
  const data = await apiGet('/monitor/traffic');
  const interfaces = (data.interfaces || []).filter((i) => i.name !== 'lo');
  let totalRx = 0, totalTx = 0;

  const tbody = document.querySelector('#interfaces-table tbody');
  if (tbody) {
    tbody.innerHTML = '';
    interfaces.forEach((i) => {
      totalRx += i.rx_speed_bps; totalTx += i.tx_speed_bps;
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${escapeHtml(i.name)}</td><td>${formatSpeed(i.rx_speed_bps)}</td><td>${formatSpeed(i.tx_speed_bps)}</td>`;
      tbody.appendChild(tr);
    });
  } else {
    interfaces.forEach((i) => { totalRx += i.rx_speed_bps; totalTx += i.tx_speed_bps; });
  }

  const h1 = pushHistory('dash-traffic-chart', totalRx, totalTx);
  drawTrafficChart('dash-traffic-chart', h1);
  const h2 = pushHistory('monitor-chart', totalRx, totalTx);
  drawTrafficChart('monitor-chart', h2);
}

async function loadMonitor() {
  await tickMonitorTraffic();
  const conns = await apiGet('/monitor/connections');
  const tbody = document.querySelector('#connections-table tbody');
  tbody.innerHTML = '';
  (conns.connections || []).slice(0, 30).forEach((c) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${escapeHtml(c.protocol)}</td><td>${escapeHtml(c.local)}</td><td>${escapeHtml(c.peer)}</td><td>${escapeHtml(c.state)}</td>`;
    tbody.appendChild(tr);
  });
}

/* ---------------------------------------------------------------------- */
/*  الإعدادات                                                              */
/* ---------------------------------------------------------------------- */
async function loadSettings() {
  const fw = await apiGet('/system/firewall');
  const el = document.getElementById('firewall-status-text');
  el.textContent = !fw.tool ? 'لم يتم العثور على أداة جدار حماية معروفة' : `${fw.tool} — ${fw.active ? 'مفعّل' : 'غير مفعّل'}`;
}

function bindSettingsEvents() {
  document.getElementById('settings-theme-btn').addEventListener('click', toggleTheme);
  document.getElementById('refresh-interval-select').addEventListener('change', (e) => {
    refreshInterval = parseInt(e.target.value, 10);
    localStorage.setItem('connecthub-refresh', String(refreshInterval));
    startAutoRefresh();
  });
}

/* ---------------------------------------------------------------------- */
/*  التحديث التلقائي                                                       */
/* ---------------------------------------------------------------------- */
function startAutoRefresh() {
  if (refreshTimer) clearInterval(refreshTimer);
  refreshTimer = setInterval(() => {
    tickMonitorTraffic();
    switch (currentSection) {
      case 'dashboard': loadDashboard(); break;
      case 'wifi': loadWifiStatus(); break;
      case 'bluetooth': loadBtStatus(); break;
      case 'cellular': loadCellular(); break;
      case 'satellite': loadSatellite(); break;
      case 'internet': loadInternetStatus(); break;
      case 'monitor': loadMonitor(); break;
    }
  }, refreshInterval);
}

/* ---------------------------------------------------------------------- */
/*  التهيئة العامة                                                         */
/* ---------------------------------------------------------------------- */
function bindGlobalEvents() {
  document.getElementById('theme-toggle').addEventListener('click', toggleTheme);
  document.getElementById('refresh-btn').addEventListener('click', () => {
    loadSection(currentSection);
    showToast('تم التحديث');
  });
}

document.addEventListener('DOMContentLoaded', () => {
  initTheme();

  const savedInterval = localStorage.getItem('connecthub-refresh');
  if (savedInterval) {
    refreshInterval = parseInt(savedInterval, 10);
    const sel = document.getElementById('refresh-interval-select');
    if (sel) sel.value = String(refreshInterval);
  }

  initNavigation();
  bindGlobalEvents();
  bindWifiEvents();
  bindBluetoothEvents();
  bindCellularEvents();
  bindInternetEvents();
  bindSettingsEvents();
  startClock();

  loadDashboard();
  tickMonitorTraffic();
  startAutoRefresh();
});
