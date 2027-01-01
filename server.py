#!/usr/bin/env python3
"""udFile - minimal HTTP file upload/download server with a web UI.

Stdlib only. The page shows per-transfer speed, % complete and ETA.
"""
import argparse
import json
import os
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

INDEX_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>udFile</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 720px; margin: 2rem auto; padding: 0 1rem; background: #0f1115; color: #e6e6e6; }
  h1 { font-size: 1.4rem; margin-bottom: 1.5rem; }
  h2 { font-size: 1.05rem; }
  .section-head { display: flex; align-items: center; gap: .5rem; }
  section { background: #171a21; border: 1px solid #2a2f3a; border-radius: 8px; padding: 1rem; margin-bottom: 1rem; }
  .upload-area { margin-bottom: 1rem; }
  .upload-top { display: flex; align-items: center; justify-content: space-between; gap: 1rem; }
  .disk-info { text-align: right; font-size: .85rem; color: #9ca3af; }
  .disk-bar { width: 180px; height: .6rem; background: #2a2f3a; border-radius: 4px; overflow: hidden; margin: .3rem 0 0 auto; }
  .disk-fill { height: 100%; border-radius: 4px; }
  li .date { color: #9ca3af; font-size: .85rem; white-space: nowrap; text-align: center; }
  button { background: #3b82f6; color: white; border: 0; border-radius: 6px; padding: .5rem 1rem; cursor: pointer; }
  progress { width: 100%; height: 1rem; margin-top: .75rem; }
  .progress-row { display: flex; align-items: center; gap: .75rem; margin-top: .75rem; }
  .progress-row progress { flex: 1; margin-top: 0; }
  #up-cancel { background: #4b5563; padding: .3rem .7rem; }
  .stats { font-variant-numeric: tabular-nums; font-size: .85rem; color: #9ca3af; margin-top: .35rem; min-height: 1.1em; }
  #upload-queue { list-style: none; padding: 0; margin: .5rem 0 0; }
  #upload-queue li { padding: .2rem 0; font-size: .85rem; color: #9ca3af; }
  #upload-queue .q-name { color: #e6e6e6; }
  .list-tools { display: flex; gap: .5rem; margin: .5rem 0; }
  .list-tools input { background: #0f1115; color: #e6e6e6; border: 1px solid #2a2f3a; border-radius: 6px; padding: .4rem .6rem; flex: 1; }
  .sort-icon { display: inline-flex; vertical-align: middle; margin-left: .3rem; }
  .sort-icon svg { display: block; }
  li .sortable { cursor: pointer; user-select: none; }
  li .sortable:hover { color: #e6e6e6; }
  #upload-btn { background: #c4b5fd; color: #1f2937; display: flex; align-items: center; gap: .4rem; margin: 0; width: fit-content; padding: 1rem 2rem; font-size: 2rem; }
  #upload-btn svg { display: block; width: 32px; height: 32px; }
  #refresh-btn { background: none; color: #c4b5fd; padding: 0; display: inline-flex; align-items: center; }
  #refresh-btn svg { display: block; }
  ul { list-style: none; padding: 0; margin: 0; }
  li.row { display: grid; grid-template-columns: 40px minmax(0, 1fr) 80px 160px 48px; gap: .5rem; align-items: center; padding: .45rem 0; border-bottom: 1px solid #2a2f3a; }
  input[type=checkbox] { accent-color: #c4b5fd; width: 16px; height: 16px; cursor: pointer; }
  li.row > input[type=checkbox] { justify-self: center; }
  li.header span:first-child { text-align: center; }
  #delete-selected-btn { background: #ef4444; color: #fff; padding: .4rem .7rem; font-size: .8rem; }
  li.header { color: #9ca3af; font-size: .78rem; text-transform: uppercase; letter-spacing: .05em; }
  li.header span { white-space: nowrap; }
  li.header span:nth-child(3) { text-align: center; }
  li.header span:nth-child(4) { text-align: center; }
  li .actions { display: flex; gap: .25rem; justify-self: end; }
  li .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  li .size { color: #9ca3af; font-size: .85rem; text-align: center; }
  a.dl { color: #c4b5fd; cursor: pointer; justify-self: center; display: inline-flex; }
  a.dl.del { color: #ef4444; }
  a.dl svg { display: block; }
  a.dl:hover { filter: brightness(1.2); }
  .modal-overlay { position: fixed; inset: 0; background: rgba(0, 0, 0, .6); display: flex; align-items: center; justify-content: center; z-index: 100; }
  .modal-overlay[hidden] { display: none; }
  .modal { background: #171a21; border: 1px solid #2a2f3a; border-radius: 8px; padding: 1.25rem; width: 90%; max-width: 320px; }
  .modal-text { margin-bottom: 1rem; overflow-wrap: anywhere; }
  .modal-actions { display: flex; gap: .5rem; justify-content: flex-end; }
  #delete-yes { background: #ef4444; }
  #delete-no { background: #4b5563; }
  @media (max-width: 640px) {
    body { padding: 0 .75rem; }
    h1 { margin-bottom: 1rem; }
    section { padding: .75rem; }
    .upload-top { flex-direction: column; align-items: flex-start; gap: .5rem; }
    .disk-info { text-align: left; max-width: 100%; }
    .disk-bar { margin-left: 0; }
    #upload-btn { font-size: 1.25rem; padding: .75rem 1.25rem; }
    #upload-btn svg { width: 24px; height: 24px; }
    .list-tools { flex-wrap: wrap; }
    li.row { grid-template-columns: 32px minmax(0, 1fr) 64px 40px; gap: .4rem; }
    .col-date { display: none; }
  }
</style>
</head>
<body>
<h1>udFile</h1>
<div class="upload-area">
  <div class="upload-top">
    <button id="upload-btn"><svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>Upload</button>
    <div class="disk-info" id="disk-info"></div>
  </div>
  <div class="progress-row">
    <progress id="up-bar" value="0" max="100" hidden></progress>
    <button id="up-cancel" hidden>Cancel</button>
  </div>
  <div class="stats" id="up-stats"></div>
  <ul id="upload-queue"></ul>
</div>
<section>
  <div class="section-head">
    <h2>Files</h2>
    <button id="refresh-btn" aria-label="Refresh" title="Refresh"><svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg></button>
  </div>
  <div class="list-tools">
    <input type="search" id="search-input" placeholder="Search files...">
    <button id="delete-selected-btn" hidden>Delete selected</button>
  </div>
  <ul id="file-list"></ul>
</section>
<div class="modal-overlay" id="delete-modal" hidden>
  <div class="modal">
    <div class="modal-text" id="delete-modal-text"></div>
    <div class="modal-actions">
      <button id="delete-yes">Yes</button>
      <button id="delete-no">No</button>
    </div>
  </div>
</div>
<script>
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
  input.addEventListener('change', () => {
    for (const f of input.files) {
      uploadQueue.push({ id: ++queueCounter, file: f, status: 'queued' });
    }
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
  const pct = d.total ? (d.used / d.total) * 100 : 0;
  const color = pct >= 80 ? '#ef4444' : pct >= 50 ? '#facc15' : '#4ade80';
  $('disk-info').innerHTML =
    '<div>Free: ' + fmtBytes(d.free) + '</div>' +
    '<div>Used: ' + fmtBytes(d.used) + '</div>' +
    '<div>Disk: ' + fmtBytes(d.total) + ' (' + pct.toFixed(0) + '%)</div>' +
    '<div class="disk-bar"><div class="disk-fill" style="width:' + pct + '%;background:' + color + '"></div></div>';
}

function getVisibleFiles() {
  const term = searchTerm.toLowerCase();
  return allFiles
    .filter(f => f.name.toLowerCase().includes(term))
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
      th.className = key === 'uploaded' ? 'sortable col-date' : 'sortable';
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
    date.className = 'date col-date'; date.textContent = new Date(f.uploaded * 1000).toLocaleString(undefined, { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });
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
  if (!await confirmDelete('Delete "' + names.length + '" files now?')) return;
  for (const n of names) {
    await fetch('/files/' + encodeURIComponent(n), { method: 'DELETE' });
  }
  selected.clear();
  refresh();
});

$('search-input').addEventListener('input', e => { searchTerm = e.target.value; renderFiles(); });
$('refresh-btn').addEventListener('click', refresh);
refresh();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "udFile/1.0"
    root = "files"

    def log_message(self, *args):
        pass

    def _send(self, code, body=b"", ctype="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    @staticmethod
    def _name(raw):
        name = unquote(raw).strip()
        if not name or name in (".", "..") or "/" in name or "\\" in name:
            return None
        return name

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            self._send(200, INDEX_HTML.encode(), "text/html; charset=utf-8")
        elif u.path == "/api/files":
            files = []
            for n in sorted(os.listdir(self.root)):
                p = os.path.join(self.root, n)
                if os.path.isfile(p):
                    files.append({"name": n, "size": os.path.getsize(p), "uploaded": os.path.getmtime(p)})
            self._send(200, json.dumps(files).encode(), "application/json")
        elif u.path == "/api/disk":
            usage = shutil.disk_usage(self.root)
            data = {"total": usage.total, "used": usage.used, "free": usage.free}
            self._send(200, json.dumps(data).encode(), "application/json")
        elif u.path.startswith("/files/"):
            name = self._name(u.path[len("/files/"):])
            path = os.path.join(self.root, name) if name else ""
            if not name:
                self._send(400, b"bad name")
            elif not os.path.isfile(path):
                self._send(404, b"not found")
            else:
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(os.path.getsize(path)))
                self.send_header("Content-Disposition", f'attachment; filename="{name}"')
                self.end_headers()
                with open(path, "rb") as f:
                    while chunk := f.read(65536):
                        self.wfile.write(chunk)
        else:
            self._send(404, b"not found")

    def do_PUT(self):
        u = urlparse(self.path)
        if u.path != "/upload":
            self._send(404, b"not found")
            return
        name = self._name(parse_qs(u.query).get("name", [""])[0])
        if not name:
            self._send(400, b"bad name")
            return
        path = os.path.join(self.root, name)
        remaining = int(self.headers.get("Content-Length", 0))
        try:
            with open(path, "wb") as f:
                while remaining > 0:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)
        except OSError:
            remaining = 1
        if remaining > 0:
            try:
                os.remove(path)
            except OSError:
                pass
            try:
                self._send(400, b"incomplete upload")
            except OSError:
                pass
            return
        try:
            self._send(201, b"ok")
        except OSError:
            pass

    def do_DELETE(self):
        u = urlparse(self.path)
        if not u.path.startswith("/files/"):
            self._send(404, b"not found")
            return
        name = self._name(u.path[len("/files/"):])
        path = os.path.join(self.root, name) if name else ""
        if not name:
            self._send(400, b"bad name")
        elif not os.path.isfile(path):
            self._send(404, b"not found")
        else:
            os.remove(path)
            self._send(204)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--dir", default=os.environ.get("FILES_DIR", "files"))
    args = ap.parse_args()
    Handler.root = args.dir
    os.makedirs(args.dir, exist_ok=True)
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"udFile on http://{args.host}:{args.port} (files: {os.path.abspath(args.dir)})")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
