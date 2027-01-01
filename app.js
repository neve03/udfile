const $ = id => document.getElementById(id);
const fmtBytes = n => n < 1024 ? n + ' B'
  : n < 1048576 ? (n / 1024).toFixed(1) + ' KB'
  : n < 1073741824 ? (n / 1048576).toFixed(1) + ' MB'
  : n < 1099511627776 ? (n / 1073741824).toFixed(2) + ' GB'
  : (n / 1099511627776).toFixed(2) + ' TB';

function formatEta(s) {
  s = Math.max(0, Math.round(s));
  if (s < 60) return s + 's';
  if (s < 3600) return Math.floor(s / 60) + 'm ' + (s % 60) + 's';
  return Math.floor(s / 3600) + 'h ' + Math.floor((s % 3600) / 60) + 'm';
}

function tracker(bar, stats) {
  let lastT = performance.now(), lastLoaded = 0, speed = 0;
  return {
    reset() { lastT = performance.now(); lastLoaded = 0; speed = 0; bar.hidden = false; bar.value = 0; stats.textContent = ''; },
    update(loaded, total) {
      const now = performance.now(), dt = (now - lastT) / 1000;
      if (dt > 0 && (dt >= 0.5 || speed === 0)) {
        const instant = (loaded - lastLoaded) / dt;
        speed = speed ? speed * 0.7 + instant * 0.3 : instant;
        lastT = now; lastLoaded = loaded;
      }
      const pct = total ? (loaded / total) * 100 : 0;
      bar.value = pct;
      const eta = speed > 0 && total ? ', ETA ' + formatEta((total - loaded) / speed) : '';
      stats.textContent = pct.toFixed(1) + '% of ' + fmtBytes(total || loaded) +
        ' at ' + fmtBytes(speed) + '/s' + eta;
    },
    done() { bar.hidden = true; stats.textContent = ''; }
  };
}

let uploadQueue = [];
let queueCounter = 0;
let uploading = false;
let upXhr = null;
let completedCount = 0;

$('upload-btn').addEventListener('click', () => {
  const input = document.createElement('input');
  input.type = 'file';
  input.multiple = true;
  input.addEventListener('change', async () => {
    if (diskFree === null) await refreshDisk();
    const maxAllowed = diskFree * 0.8;
    const tooBig = [];
    for (const f of input.files) {
      if (f.size > maxAllowed) tooBig.push(f.name);
      else uploadQueue.push({ id: ++queueCounter, file: f, status: 'queued' });
    }
    if (tooBig.length) alert('Skipped (larger than 80% of free space): ' + tooBig.join(', '));
    renderQueue();
    processQueue();
  });
  input.click();
});

$('up-cancel').addEventListener('click', () => { if (upXhr) upXhr.abort(); });

function renderQueue() {
  const ul = $('upload-queue');
  ul.innerHTML = '';
  for (const item of uploadQueue) {
    const li = document.createElement('li');
    const num = document.createElement('span');
    num.textContent = '#' + item.id + ' ';
    const name = document.createElement('span');
    name.className = 'q-name';
    name.textContent = item.file.name;
    const status = document.createElement('span');
    status.textContent = ' — ' + item.status;
    li.append(num, name, status);
    ul.appendChild(li);
  }
}

function processQueue() {
  if (uploading || uploadQueue.length === 0) return;
  const item = uploadQueue[0];
  uploading = true;
  item.status = 'uploading';
  renderQueue();
  startUpload(item);
}

function startUpload(item) {
  const t = tracker($('up-bar'), $('up-stats'));
  item.tracker = t;
  const cancelBtn = $('up-cancel');
  t.reset();
  cancelBtn.hidden = false;
  const xhr = new XMLHttpRequest();
  upXhr = xhr;
  xhr.open('PUT', '/upload?name=' + encodeURIComponent(item.file.name));
  xhr.setRequestHeader('Content-Type', 'application/octet-stream');
  xhr.upload.onprogress = e => { if (e.lengthComputable) t.update(e.loaded, e.total); };
  xhr.onload = () => finishUpload(item, xhr.status === 201 ? 'done' : 'failed', xhr.status === 201 ? '' : 'Upload failed: ' + xhr.responseText);
  xhr.onabort = () => finishUpload(item, 'cancelled', '');
  xhr.onerror = () => finishUpload(item, 'failed', 'Upload failed');
  xhr.send(item.file);
}

function finishUpload(item, status, message) {
  upXhr = null;
  uploading = false;
  $('up-cancel').hidden = true;
  item.tracker.done();
  const idx = uploadQueue.indexOf(item);
  if (idx !== -1) uploadQueue.splice(idx, 1);
  renderQueue();
  if (status === 'failed') alert(message || 'Upload failed');
  if (status === 'cancelled') $('up-stats').textContent = 'Upload cancelled';
  if (status === 'done') { completedCount++; refresh(); }
  processQueue();
  if (!uploading && uploadQueue.length === 0 && completedCount > 0) {
    $('up-stats').textContent = 'Upload complete for ' + completedCount + ' file' + (completedCount === 1 ? '' : 's');
    completedCount = 0;
  }
}

function download(name) {
  const a = document.createElement('a');
  a.href = '/files/' + encodeURIComponent(name);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

function confirmDelete(message) {
  return new Promise(resolve => {
    const modal = $('delete-modal');
    $('delete-modal-text').textContent = message;
    modal.hidden = false;
    const yes = $('delete-yes');
    const no = $('delete-no');
    const finish = result => {
      modal.hidden = true;
      yes.removeEventListener('click', onYes);
      no.removeEventListener('click', onNo);
      resolve(result);
    };
    const onYes = () => finish(true);
    const onNo = () => finish(false);
    yes.addEventListener('click', onYes);
    no.addEventListener('click', onNo);
  });
}

async function remove(name) {
  if (!await confirmDelete('Delete "' + name + '" now?')) return;
  const res = await fetch('/files/' + encodeURIComponent(name), { method: 'DELETE' });
  if (res.status === 204) refresh();
  else alert('Delete failed: ' + res.status);
}

let allFiles = [];
let sortKey = 'name';
let sortDir = 1;
let searchTerm = '';
let selected = new Set();
let diskFree = null;

function iconButton(className, label, paths, onClick) {
  const a = document.createElement('a');
  a.className = className;
  a.setAttribute('aria-label', label);
  a.title = label;
  a.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + paths + '</svg>';
  a.addEventListener('click', onClick);
  return a;
}

async function refresh() {
  allFiles = await (await fetch('/api/files')).json();
  const names = new Set(allFiles.map(f => f.name));
  selected = new Set([...selected].filter(n => names.has(n)));
  renderFiles();
  refreshDisk();
}

async function refreshDisk() {
  const d = await (await fetch('/api/disk')).json();
  diskFree = d.free;
  const pct = d.total ? (d.used / d.total) * 100 : 0;
  const color = pct >= 80 ? '#ef4444' : pct >= 50 ? '#facc15' : '#4ade80';
  $('disk-info').innerHTML =
    '<div>Free: ' + fmtBytes(d.free) + '</div>' +
    '<div>Used: ' + fmtBytes(d.used) + '</div>' +
    '<div>Disk: ' + fmtBytes(d.total) + ' (' + pct.toFixed(0) + '%)</div>' +
    '<div class="disk-bar"><div class="disk-fill" style="width:' + pct + '%;background:' + color + '"></div></div>';
}

function globToRegExp(glob) {
  const escaped = glob.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
  return new RegExp('^' + escaped + '$', 'i');
}

function matches(name, term) {
  if (term.includes('*') || term.includes('?')) return globToRegExp(term).test(name);
  return name.toLowerCase().includes(term.toLowerCase());
}

function getVisibleFiles() {
  return allFiles
    .filter(f => matches(f.name, searchTerm))
    .sort((a, b) => {
      const cmp = sortKey === 'size' ? a.size - b.size
        : sortKey === 'uploaded' ? a.uploaded - b.uploaded
        : a.name.localeCompare(b.name);
      return cmp * sortDir;
    });
}

function renderFiles() {
  const ul = $('file-list');
  ul.innerHTML = '';
  const header = document.createElement('li');
  header.className = 'row header';
  const headCell = document.createElement('span');
  const headCheckbox = document.createElement('input');
  headCheckbox.type = 'checkbox';
  headCheckbox.id = 'select-all';
  headCheckbox.addEventListener('change', () => {
    const visible = getVisibleFiles();
    if (headCheckbox.checked) visible.forEach(f => selected.add(f.name));
    else visible.forEach(f => selected.delete(f.name));
    renderFiles();
  });
  headCell.appendChild(headCheckbox);
  header.appendChild(headCell);
  for (const [label, key] of [['Name', 'name'], ['Size', 'size'], ['Date uploaded', 'uploaded'], ['', '']]) {
    const th = document.createElement('span');
    if (key) {
      th.className = 'sortable';
      th.addEventListener('click', () => setSort(key));
      const labelSpan = document.createElement('span');
      labelSpan.textContent = label;
      const icon = document.createElement('span');
      icon.className = 'sort-icon';
      icon.dataset.key = key;
      th.append(labelSpan, icon);
    } else {
      th.textContent = label;
    }
    header.appendChild(th);
  }
  ul.appendChild(header);

  const files = getVisibleFiles();

  for (const f of files) {
    const li = document.createElement('li');
    li.className = 'row';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = selected.has(f.name);
    checkbox.addEventListener('change', () => {
      if (checkbox.checked) selected.add(f.name);
      else selected.delete(f.name);
      updateDeleteSelectedBtn();
      updateHeaderCheckbox();
    });
    const name = document.createElement('span');
    name.className = 'name'; name.textContent = f.name; name.title = f.name;
    const size = document.createElement('span');
    size.className = 'size'; size.textContent = fmtBytes(f.size);
    const date = document.createElement('span');
    date.className = 'date'; date.textContent = new Date(f.uploaded * 1000).toLocaleString(undefined, { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });
    const dl = iconButton('dl', 'Download ' + f.name,
      '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
      ev => { ev.preventDefault(); download(f.name); });
    const del = iconButton('dl del', 'Delete ' + f.name,
      '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
      ev => { ev.preventDefault(); remove(f.name); });
    const actions = document.createElement('span');
    actions.className = 'actions';
    actions.append(dl, del);
    li.append(checkbox, name, size, date, actions);
    ul.appendChild(li);
  }
  updateSortIcons();
  updateDeleteSelectedBtn();
  updateHeaderCheckbox();
}

function updateDeleteSelectedBtn() {
  const btn = $('delete-selected-btn');
  btn.hidden = selected.size === 0;
  btn.textContent = 'Delete selected (' + selected.size + ')';
}

function updateHeaderCheckbox() {
  const box = $('select-all');
  if (!box) return;
  const visible = getVisibleFiles();
  const count = visible.filter(f => selected.has(f.name)).length;
  box.checked = visible.length > 0 && count === visible.length;
  box.indeterminate = count > 0 && count < visible.length;
}

const ARROW_UP = '<line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/>';
const ARROW_DOWN = '<line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/>';
const ARROW_UP_DOWN = '<polyline points="8 9 12 5 16 9"/><polyline points="16 15 12 19 8 15"/>';

function svgWrap(inner) {
  return '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + inner + '</svg>';
}

function updateSortIcons() {
  document.querySelectorAll('#file-list .sort-icon').forEach(icon => {
    const active = icon.dataset.key === sortKey;
    icon.innerHTML = svgWrap(active ? (sortDir === 1 ? ARROW_UP : ARROW_DOWN) : ARROW_UP_DOWN);
    icon.style.opacity = active ? 1 : 0.4;
  });
}

function setSort(key) {
  if (sortKey === key) sortDir = -sortDir;
  else { sortKey = key; sortDir = (key === 'size' || key === 'uploaded') ? -1 : 1; }
  renderFiles();
}

$('delete-selected-btn').addEventListener('click', async () => {
  const names = [...selected];
  if (names.length === 0) return;
  if (!await confirmDelete('Delete ' + names.length + ' file' + (names.length === 1 ? '' : 's') + ' now?')) return;
  for (const n of names) {
    await fetch('/files/' + encodeURIComponent(n), { method: 'DELETE' });
  }
  selected.clear();
  refresh();
});

$('search-input').addEventListener('input', e => { searchTerm = e.target.value; renderFiles(); });
$('refresh-btn').addEventListener('click', refresh);
refresh();
