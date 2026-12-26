#!/usr/bin/env python3
"""Dashboard web GPS. Buka http://<IP-Pi>:8000"""
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIR = Path(__file__).resolve().parent

HTML = """<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GPS Tracker</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
html,body{margin:0;height:100%;font-family:sans-serif}
#peta{position:fixed;inset:0;background:#ddd}
#status{position:fixed;top:10px;right:10px;z-index:1000;padding:6px 10px;border-radius:6px;background:#222;color:#eee}
#menu{position:fixed;left:10px;bottom:10px;z-index:1000;display:flex;gap:8px}
#menu button,#menu a{padding:10px 14px;border:0;border-radius:6px;background:#222;color:#eee;font:14px sans-serif;text-decoration:none}
#data{display:none;position:fixed;left:0;right:0;bottom:60px;max-height:50vh;overflow:auto;z-index:1000;background:#fff;color:#111}
#data table{border-collapse:collapse;font-size:12px;width:100%}
#data td{border:1px solid #ccc;padding:4px 6px;white-space:nowrap}
#sinyal{position:fixed;top:52px;right:10px;z-index:1000;display:flex;align-items:flex-end;gap:3px;height:22px;padding:6px 10px;border-radius:6px;background:#222}
#sinyal i{width:6px;background:#555;border-radius:1px}
.leaflet-popup-content td{padding:2px 6px;white-space:nowrap}
</style>
<div id="peta"></div><div id="status">Memuat...</div>
<div id="sinyal"><i style="height:6px"></i><i style="height:11px"></i><i style="height:16px"></i><i style="height:22px"></i></div>
<div id="data"></div>
<div id="menu"><button onclick="keGps()">&#9678; GPS</button><button onclick="lihat()">Lihat data</button><a href="/csv">Download CSV</a></div>
<script>
const NAMA = 'GPS1';  // nama device, ganti di sini
let peta, jalur, titik;
if (window.L) {
  peta = L.map('peta').setView([-6.2, 106.8], 11);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
              {attribution: '&copy; OpenStreetMap'}).addTo(peta);
}
let pertama = true;
async function ambil(url) {
  return (await fetch(url, {cache: 'no-store', signal: AbortSignal.timeout(5000)})).json();
}
async function muat() {
  const status = document.getElementById('status');
  try {
    const d = await ambil('/data');
    const n = d.now || {};
    const isi = [['Kecepatan (km/jam)', n.speed], ['Latitude', n.lat], ['Longitude', n.lon],
                 ['Altitude (m)', n.alt], ['Satelit', n.sats], ['Waktu', n.waktu]];
    const tabel = '<b>' + NAMA + '</b><table>' + isi.map(([a, b]) =>
      `<tr><td>${a}</td><td><b>${b ?? '-'}</b></td></tr>`).join('') + '</table>';
    // 0 bar bila data basi, selain itu mengikuti jumlah satelit
    const jml = d.umur !== null && d.umur < 10 ? +n.sats || 0 : 0;
    const bar = jml >= 8 ? 4 : jml >= 6 ? 3 : jml >= 4 ? 2 : jml >= 1 ? 1 : 0;
    document.querySelectorAll('#sinyal i').forEach((el, i) =>
      el.style.background = i < bar ? '#4c4' : '#555');
    status.textContent = d.umur !== null && d.umur < 10 ? 'Data real time'
      : 'Tidak ada data baru (cek sinyal GPS atau service)';
    if (peta) {
      if (d.now) {
        const p = [+n.lat, +n.lon];
        if (!titik) titik = L.circleMarker(p, {radius: 10, color: 'red', fillOpacity: 0.6})
                             .addTo(peta).bindPopup('', {autoPan: false})
                             .bindTooltip(NAMA, {permanent: true, direction: 'bottom', offset: [0, 10]});
        titik.setLatLng(p).setPopupContent(tabel);
        if (pertama) { peta.setView(p, 17); pertama = false; }
      }
    }
  } catch (e) {
    status.textContent = 'Tidak bisa terhubung ke Pi';
    document.querySelectorAll('#sinyal i').forEach(el => el.style.background = '#555');
  }
  setTimeout(muat, 300);
}
muat();
function keGps() {
  if (peta && titik) {
    peta.setView(titik.getLatLng(), 17);
    titik.openPopup();
  } else {
    alert('Posisi GPS belum tersedia');
  }
}
function barSinyal(jml) {
  const bar = jml >= 8 ? 4 : jml >= 6 ? 3 : jml >= 4 ? 2 : jml >= 1 ? 1 : 0;
  const kotak = document.createElement('span');
  kotak.style.cssText = 'display:inline-flex;align-items:flex-end;gap:2px;margin-right:6px';
  for (let i = 0; i < 4; i++) {
    const b = document.createElement('i');
    b.style.cssText = `width:3px;height:${4 + i * 3}px;background:${i < bar ? '#2a2' : '#ccc'}`;
    kotak.append(b);
  }
  return kotak;
}
let jadwalTabel;
async function lihat() {
  const kotak = document.getElementById('data');
  if (kotak.style.display === 'block') {
    kotak.style.display = 'none';
    clearTimeout(jadwalTabel);
    return;
  }
  kotak.textContent = 'Memuat data...';
  kotak.style.display = 'block';
  muatTabel();
}
async function muatTabel() {
  const kotak = document.getElementById('data');
  clearTimeout(jadwalTabel);
  try {
    const r = await fetch('/csv', {cache: 'no-store', signal: AbortSignal.timeout(15000)});
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const baris = (await r.text()).trim().split('\\n');
    // 10 data terbaru, paling baru di atas
    const tabel = document.createElement('table');
    [baris[0], ...baris.slice(1).slice(-10).reverse()].forEach((b, nomor) => {
      const tr = tabel.insertRow();
      b.split('|').forEach((k, i) => {
        const sel = tr.insertCell();
        sel.textContent = k.trim();
        if (i === 6 && nomor > 0) sel.prepend(barSinyal(+k));
      });
    });
    const geser = kotak.scrollLeft;
    kotak.replaceChildren(tabel);
    kotak.scrollLeft = geser;
  } catch (e) {
    kotak.textContent = 'Gagal memuat data: ' + e.message;
  }
  // perbarui lagi selama tabel masih terbuka
  clearTimeout(jadwalTabel);
  if (kotak.style.display === 'block') jadwalTabel = setTimeout(muatTabel, 3000);
}
</script>"""


def data():
    now, umur = None, None
    try:
        f = DIR / "gps_now.json"
        now = json.loads(f.read_text())
        umur = time.time() - f.stat().st_mtime
    except (OSError, ValueError):
        pass
    return {"now": now, "umur": umur}


def jalur():
    titik = []
    try:
        for baris in (DIR / "gps_log.csv").read_text().splitlines()[-2880:]:
            kolom = baris.split("|")
            try:
                titik.append([float(kolom[1]), float(kolom[2])])
            except (IndexError, ValueError):
                continue  # judul kolom atau baris rusak
    except OSError:
        pass
    return titik


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/data":
            isi, tipe = json.dumps(data()), "application/json"
        elif self.path == "/jalur":
            isi, tipe = json.dumps(jalur()), "application/json"
        elif self.path == "/csv":
            f = DIR / "gps_log.csv"
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="gps_log.csv"')
            self.end_headers()
            self.wfile.write(f.read_bytes() if f.exists() else b"")
            return
        elif self.path == "/":
            isi, tipe = HTML, "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", tipe)
        self.end_headers()
        self.wfile.write(isi.encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Dashboard jalan di port 8000")
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
