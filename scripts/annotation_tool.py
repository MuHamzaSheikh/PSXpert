"""
Lightweight Local Web Labeling Tool for PSXpert Human Sentiment Annotation (Issue #9).
Zero external dependencies (pure Python stdlib `http.server` + CSV persistence).

Usage:
  python scripts/annotation_tool.py --csv data/annotations/psx_sentiment_annotation_batch.csv --annotator Shoaib --port 8765
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Dict, List

LOCK = threading.Lock()
CSV_PATH: Path = Path("data/annotations/psx_sentiment_annotation_batch.csv")
ANNOTATOR_ID: str = "annotator_1"
ROWS: List[Dict[str, str]] = []
FIELDNAMES: List[str] = []


def load_csv(path: Path) -> None:
    global ROWS, FIELDNAMES
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        FIELDNAMES = list(reader.fieldnames or [])
        for req in ("human_label", "annotator_id", "notes"):
            if req not in FIELDNAMES:
                FIELDNAMES.append(req)
        ROWS = [dict(r) for r in reader]


def save_csv(path: Path) -> None:
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(ROWS)
    tmp.replace(path)


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>PSXpert Human Sentiment Annotator</title>
<style>
  body { font-family: Inter, system-ui, sans-serif; background: #F4EFE6; color: #252A2B; max-width: 880px; margin: 28px auto; padding: 0 18px; }
  .card { background: rgba(255,252,246,0.92); border: 1px solid #DDD5C9; border-radius: 16px; padding: 22px; box-shadow: 0 8px 24px rgba(0,0,0,0.06); }
  .meta { display: flex; flex-wrap: wrap; gap: 10px; font-size: 12px; color: #77736C; margin-bottom: 12px; }
  .pill { background: #E7E0D5; color: #252A2B; padding: 3px 10px; border-radius: 999px; font-weight: 700; }
  .target { background: #2F7D68; color: #fff; }
  h2 { margin: 8px 0 12px; font-size: 19px; line-height: 1.35; }
  .ctx { background: #fff; border: 1px solid #DDD5C9; border-radius: 12px; padding: 14px; font-size: 14px; line-height: 1.6; white-space: pre-wrap; margin-bottom: 16px; }
  .btns { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
  button { border: 1px solid #DDD5C9; border-radius: 10px; padding: 10px 16px; font-weight: 700; cursor: pointer; font-size: 13px; }
  .pos { background: #287A50; color: #fff; border-color: #287A50; }
  .neg { background: #C64C4C; color: #fff; border-color: #C64C4C; }
  .neu { background: #B88732; color: #fff; border-color: #B88732; }
  .irr { background: #77736C; color: #fff; border-color: #77736C; }
  .nav { background: #FFFCF6; color: #252A2B; }
  input[type=text] { width: 100%; padding: 9px 12px; border-radius: 10px; border: 1px solid #DDD5C9; box-sizing: border-box; margin-bottom: 12px; }
  .progress { font-size: 13px; font-weight: 700; margin-bottom: 12px; display: flex; justify-content: space-between; }
</style>
</head>
<body>
  <div class="progress">
    <span id="prog">Loading...</span>
    <span>Keys: [1] POSITIVE &nbsp; [2] NEGATIVE &nbsp; [3] NEUTRAL &nbsp; [4] IRRELEVANT &nbsp; [←/→] Prev/Next</span>
  </div>
  <div class="card">
    <div class="meta">
      <span class="pill target" id="target"></span>
      <span class="pill" id="pub"></span>
      <span class="pill" id="date"></span>
      <span class="pill" id="sec"></span>
      <span class="pill" id="curLabel"></span>
    </div>
    <h2 id="headline"></h2>
    <div class="ctx" id="ctx"></div>
    <input type="text" id="notes" placeholder="Optional annotator notes (e.g., mixed dividend vs margin compression)"/>
    <div class="btns">
      <button class="pos" onclick="submitLabel('POSITIVE')">1 · POSITIVE</button>
      <button class="neg" onclick="submitLabel('NEGATIVE')">2 · NEGATIVE</button>
      <button class="neu" onclick="submitLabel('NEUTRAL')">3 · NEUTRAL</button>
      <button class="irr" onclick="submitLabel('IRRELEVANT')">4 · IRRELEVANT</button>
      <button class="nav" onclick="move(-1)">← Prev</button>
      <button class="nav" onclick="move(1)">Next →</button>
      <button class="nav" onclick="jumpNextUnlabeled()">Next Unlabeled</button>
    </div>
  </div>
<script>
let idx = 0, total = 0;
async function loadItem(i) {
  const res = await fetch('/api/item?index=' + i);
  const d = await res.json();
  idx = d.index; total = d.total;
  document.getElementById('prog').textContent = `Item ${idx+1} / ${total} | Labeled: ${d.labeled} (${d.pct}%) | Annotator: ${d.annotator}`;
  const r = d.row;
  document.getElementById('target').textContent = `TARGET: ${r.target_symbol} (${r.company_name || ''})`;
  document.getElementById('pub').textContent = r.publisher || '';
  document.getElementById('date').textContent = r.published_at || '';
  document.getElementById('sec').textContent = r.primary_sector || '';
  document.getElementById('curLabel').textContent = 'Current: ' + (r.human_label || 'UNLABELED');
  document.getElementById('headline').textContent = r.headline || '';
  document.getElementById('ctx').textContent = r.entity_context || '';
  document.getElementById('notes').value = r.notes || '';
}
async function submitLabel(lbl) {
  const notes = document.getElementById('notes').value;
  await fetch('/api/label', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({index: idx, label: lbl, notes})
  });
  if (idx + 1 < total) loadItem(idx + 1); else loadItem(idx);
}
function move(delta) { loadItem(Math.max(0, Math.min(total - 1, idx + delta))); }
async function jumpNextUnlabeled() {
  const res = await fetch('/api/next-unlabeled?from=' + idx);
  const d = await res.json();
  loadItem(d.index);
}
document.addEventListener('keydown', e => {
  if (document.activeElement.id === 'notes') return;
  if (e.key === '1') submitLabel('POSITIVE');
  else if (e.key === '2') submitLabel('NEGATIVE');
  else if (e.key === '3') submitLabel('NEUTRAL');
  else if (e.key === '4') submitLabel('IRRELEVANT');
  else if (e.key === 'ArrowRight') move(1);
  else if (e.key === 'ArrowLeft') move(-1);
});
jumpNextUnlabeled();
</script>
</body>
</html>"""


class AnnotatorHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/" or self.path.startswith("/?"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path.startswith("/api/item"):
            q = self.path.split("index=")[-1]
            idx = max(0, min(len(ROWS) - 1, int(q))) if q.isdigit() else 0
            with LOCK:
                labeled = sum(1 for r in ROWS if (r.get("human_label") or "").strip())
                self._send_json(
                    {
                        "index": idx,
                        "total": len(ROWS),
                        "labeled": labeled,
                        "pct": round(100.0 * labeled / max(1, len(ROWS)), 1),
                        "annotator": html.escape(ANNOTATOR_ID),
                        "row": ROWS[idx] if ROWS else {},
                    }
                )
            return

        if self.path.startswith("/api/next-unlabeled"):
            with LOCK:
                target = 0
                for i, r in enumerate(ROWS):
                    if not (r.get("human_label") or "").strip():
                        target = i
                        break
                self._send_json({"index": target})
            return

        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        if self.path == "/api/label":
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            idx = int(body["index"])
            lbl = str(body["label"]).upper()
            notes = str(body.get("notes", ""))
            with LOCK:
                if 0 <= idx < len(ROWS):
                    ROWS[idx]["human_label"] = lbl
                    ROWS[idx]["annotator_id"] = ANNOTATOR_ID
                    ROWS[idx]["notes"] = notes
                    save_csv(CSV_PATH)
            self._send_json({"ok": True})
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    global CSV_PATH, ANNOTATOR_ID
    parser = argparse.ArgumentParser(description="Launch PSXpert local sentiment annotation UI")
    parser.add_argument("--csv", default="data/annotations/psx_sentiment_annotation_batch.csv")
    parser.add_argument("--annotator", default="annotator_1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    CSV_PATH = Path(args.csv)
    ANNOTATOR_ID = args.annotator
    if not CSV_PATH.exists():
        raise SystemExit(f"Annotation CSV not found: {CSV_PATH}. Run scripts/prepare_annotation_batch.py first.")

    load_csv(CSV_PATH)
    server = HTTPServer(("127.0.0.1", args.port), AnnotatorHandler)
    print(f"PSXpert Annotator UI running at http://127.0.0.1:{args.port} ({len(ROWS)} rows, annotator={ANNOTATOR_ID})")
    server.serve_forever()


if __name__ == "__main__":
    main()
