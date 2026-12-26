#!/usr/bin/env python3
"""Speedometer web + simulator kecepatan. Buka http://<IP-Pi>:8001"""
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIR = Path(__file__).resolve().parent

HTML = """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Speedometer</title>
<style>
body{margin:0;background:#111;color:#eee;font-family:sans-serif;text-align:center;padding:16px}
svg{width:100%;max-width:420px}input[type=range]{width:100%;max-width:420px}
#jarum{transition:transform .2s}label{display:block;margin:14px;font-size:18px}
</style>
<svg viewBox="0 0 200 125">
  <path d="M20 100 A80 80 0 0 1 180 100" fill="none" stroke="#333" stroke-width="14"/>
  <path d="M100 20 A80 80 0 0 1 180 100" fill="none" stroke="#a22" stroke-width="14"/>
  <line id="jarum" x1="100" y1="100" x2="35" y2="100" stroke="#fff" stroke-width="3"
        style="transform-origin:100px 100px"/>
  <circle cx="100" cy="100" r="5" fill="#fff"/>
  <g fill="#aaa" font-size="9" text-anchor="middle">
    <text x="20" y="118">0</text><text x="100" y="10">50</text><text x="180" y="118">100</text></g>
</svg>
<h1><span id="angka">0</span> km/jam</h1><h2 id="buzzer">Buzzer mati</h2>
<label><input type="checkbox" id="mode"> Mode simulasi</label>
<input type="range" id="geser" min="0" max="100" value="0" disabled>
<p id="info"></p>
<script>
const $ = id => document.getElementById(id);
function tampil(v) {
  $('jarum').style.transform = `rotate(${Math.min(v, 100) * 1.8}deg)`;
  $('angka').textContent = Math.round(v);
  $('buzzer').textContent = v > 50 ? 'BUZZER NYALA' : 'Buzzer mati';
  $('buzzer').style.color = v > 50 ? '#f55' : '#777';
}
async function kirim() {
  if (!$('mode').checked) return;
  const r = await fetch('/sim?speed=' + $('geser').value, {method: 'POST'});
  if (!r.ok) throw new Error();
}
$('mode').onchange = () => { $('geser').disabled = !$('mode').checked; };
$('geser').oninput = () => { tampil(+$('geser').value); kirim().catch(() => {}); };
async function ulang() {
  try {
    if ($('mode').checked) {
      await kirim(); tampil(+$('geser').value);
      $('info').textContent = 'Sumber: simulasi';
    } else {
      const d = await (await fetch('/gps', {cache: 'no-store'})).json();
      tampil(d.speed ?? 0);
      $('info').textContent = d.speed === null ? 'GPS belum ada data' : 'Sumber: GPS asli';
    }
  } catch (e) { $('info').textContent = 'Tidak bisa terhubung ke Pi'; }
  setTimeout(ulang, 1000);
}
ulang();
</script>"""


class Handler(BaseHTTPRequestHandler):
    def balas(self, isi, tipe="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", tipe)
        self.end_headers()
        self.wfile.write(isi.encode())

    def do_GET(self):
        if self.path == "/":
            self.balas(HTML, "text/html; charset=utf-8")
        elif self.path == "/gps":
            speed = None
            try:
                f = DIR / "gps_now.json"
                if time.time() - f.stat().st_mtime < 10:
                    speed = float(json.loads(f.read_text())["speed"])
            except (OSError, ValueError, KeyError):
                pass
            self.balas(json.dumps({"speed": speed}))
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            path, nilai = self.path.split("?speed=")
            speed = float(nilai)
        except ValueError:
            self.send_error(400)
            return
        if path != "/sim" or not 0 <= speed <= 100:
            self.send_error(400)
            return
        sementara = DIR / "sim_speed.tmp"
        sementara.write_text(str(speed))
        sementara.replace(DIR / "sim_speed.txt")
        self.balas("{}")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Simulator jalan di port 8001")
    ThreadingHTTPServer(("0.0.0.0", 8001), Handler).serve_forever()
