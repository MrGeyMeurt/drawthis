"""
drawthis : valide un schéma et le rend en PNG avec le navigateur déjà installé (Chrome, Edge,
Chromium, Brave). Bibliothèque standard Python uniquement : rien à installer.

  python3 render.py - --out docs/diagrams/x.png <<'FIN'    lit une description (voir spec.py), place, valide, rend
  python3 render.py x.gen.py --out docs/diagrams/x.png     idem depuis un générateur Python (voir kit.py)
  python3 render.py x.gen.py --check                       génère et valide seulement
  python3 render.py docs/diagrams/x.png --extract          affiche la source intégrée au PNG
  python3 render.py docs/diagrams/x.png                    re-rend un PNG depuis sa source intégrée
  python3 render.py docs/diagrams/x.png --sub ANCIEN NOUVEAU   idem, après remplacement d'un texte de la source

Options : --style croquis|classique (sinon celui du générateur), --scale N (défaut 2),
--padding N (défaut 40), --browser CHEMIN, --keep-scene (écrit aussi le .excalidraw), --wait S.

Le PNG produit contient :
  - la scène Excalidraw (on peut l'ouvrir et le retoucher sur excalidraw.com) ;
  - sa source, description ou générateur (chunk « drawthis:gen »), pour les mises à jour.
--no-embed produit un PNG nu (ni scène ni source), par exemple pour un repo public.
Le rendu charge Excalidraw depuis esm.sh : il faut Internet. Les mesures exactes des polices sont
faites au premier rendu et gardées en cache.
"""
from __future__ import annotations

import argparse
import base64
import itertools
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec  # noqa: E402
from kit import BRAND, COLORS, LINKS, SUBT, SUPPORTS, brand, cache_dir, crossing, far, text_width, themed  # noqa: E402

EXCALIDRAW_VERSION = "0.18.0"
STYLES = {"croquis": {"roughness": 1, "fontFamily": 5}, "classique": {"roughness": 0, "fontFamily": 6}}
GEN_KEY, META_KEY = "drawthis:gen", "drawthis:meta"
NOISE = ("Failed to use workers for subsetting",)
CHARSET = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
           ".,;:!?'\"()[]{}<>+-*/=_&%$#@|\\~^`·→←↑↓–—×…«»’‘“”✦✓✗°€"
           "àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŒÆñÑß")

PALETTE_BG = {"#e9ecef", "#ffffff", "#a5d8ff", "#ffec99", "#b2f2bb", "#d0bfff", "#ffc9c9", "#fff3bf",
              "#1e1e1e", "transparent",
              # teintes du type Structure (kit TINTS)
              "#f8f9fa", "#e7f5ff", "#d0ebff", "#f3f0ff", "#e5dbff", "#fff9db", "#ebfbee", "#d3f9d8",
              "#fff5f5", "#ffe3e3"}
PALETTE_STROKE = {"#868e96", "#1e1e1e", "#1971c2", "#f08c00", "#2f9e44", "#6741d9", "#e03131", "#fab005",
                  "#495057", "#e8590c", "#ffffff", "transparent"}
SHAPES = {"rectangle", "ellipse", "diamond"}
UNSANDBOX = ("relancer soi-même la commande hors sandbox (dangerouslyDisableSandbox: true, l'utilisateur valide), "
             "sans la lui faire taper ni modifier ses réglages.")
KNOWN_TYPES = SHAPES | {"text", "arrow", "line", "freedraw", "image", "frame"}
MAX_NODES = 15
SAME = 0.02         # écart perçu (kit far) sous lequel deux fonds se confondent, jugé à l'œil


def die(msg):
    sys.exit(f"ERREUR : {msg}")


# ================================================================== validation (sans navigateur)
def bbox(e):
    return e["x"], e["y"], e["x"] + e.get("width", 0), e["y"] + e.get("height", 0)


def overlap(a, b, m=2):
    return not (a[2] <= b[0] + m or b[2] <= a[0] + m or a[3] <= b[1] + m or b[3] <= a[1] + m)


def segments(e):
    if e["type"] in ("arrow", "line"):
        pts = [(e["x"] + p[0], e["y"] + p[1]) for p in e.get("points", [])]
        return list(zip(pts, pts[1:]))
    x0, y0, x1, y1 = bbox(e)
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def seg_hits_box(seg, box, m=2):
    """Intersection exacte segment / rectangle (Liang-Barsky), rectangle réduit de m px."""
    (ax, ay), (bx, by) = seg
    x0, y0, x1, y1 = box[0] + m, box[1] + m, box[2] - m, box[3] - m
    if x0 >= x1 or y0 >= y1:
        return False
    dx, dy, t0, t1 = bx - ax, by - ay, 0.0, 1.0
    for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True


def core(e):
    """Rectangle inscrit dans la forme : les coins vides d'un losange ou d'une ellipse ne comptent pas."""
    k = {"diamond": 0.5, "ellipse": 0.7}.get(e["type"], 1)
    x0, y0, x1, y1 = bbox(e)
    mx, my = (x1 - x0) * (1 - k) / 2, (y1 - y0) * (1 - k) / 2
    return x0 + mx, y0 + my, x1 - mx, y1 - my


def palette_warnings(palette, used):
    """Charte sans effet, ou qui rend deux couleurs du schéma plus proches que les deux plus proches d'origine."""
    colors, tints, links = themed(palette)
    seen = {name for _, name in used}
    if not seen & palette.keys():
        free = [name for name in BRAND if name in seen]
        return [f"palette sans effet : rien en {' ni en '.join(palette)} dans ce schéma ; "
                + (f"mettre la charte sur {' ou '.join(free)}" if free else "retirer la ligne")]

    def near(kind, a, b):
        if kind == "blocs":
            return far(colors[a][0], colors[b][0]) < SAME or all(
                far(x, y) < far(u, v) for x, y, u, v in zip(colors[a], colors[b], COLORS["bleu"], COLORS["violet"]))
        if kind == "zones":      # pas de trait ; la feuille est plus soutenue que la zone
            return far(tints[a][1], tints[b][1]) < SAME
        return far(links[a], links[b]) < far(LINKS["orange"], LINKS["rouge"])
    return [f"couleurs trop proches : {kind} {a} et {b} ; retirer {' ou '.join(n for n in (a, b) if n in palette)} de la palette"
            for (kind, a), (other, b) in itertools.combinations(used, 2)
            if kind == other and palette.keys() & {a, b} and near(kind, a, b)]


def validate(data, padding=40):
    errors, warnings = [], []
    els = [e for e in data["elements"] if not e.get("isDeleted")]
    ids = {}
    for e in els:
        for k in ("id", "type", "x", "y"):
            if k not in e:
                errors.append(f"élément sans '{k}' : {json.dumps(e)[:80]}")
        if e.get("id") in ids:
            errors.append(f"id en double : {e.get('id')}")
        ids[e.get("id")] = e
        if e.get("type") not in KNOWN_TYPES:
            warnings.append(f"type inhabituel '{e.get('type')}' ({e.get('id')})")
    if errors:
        return errors, warnings
    palette = data.get("x-diagram", {}).get("palette") or {}
    own = {c for code in palette.values() for c in brand(code)}
    for e in els:
        bg, st = e.get("backgroundColor"), e.get("strokeColor")
        if bg and bg.lower() not in PALETTE_BG | own:
            warnings.append(f"couleur de fond hors charte {bg} ({e['id']})")
        if st and st.lower() not in PALETTE_STROKE | own:
            warnings.append(f"couleur de trait hors charte {st} ({e['id']})")
        if e["type"] == "text":
            if not str(e.get("text", "")).strip():
                warnings.append(f"texte vide ({e['id']})")
            if e.get("containerId") and e["containerId"] not in ids:
                errors.append(f"texte {e['id']} lié à un conteneur absent")
        if e["type"] in ("arrow", "line"):
            if len(e.get("points") or []) < 2:
                errors.append(f"flèche/ligne {e['id']} sans au moins 2 points")
            for side in ("startBinding", "endBinding"):
                b = e.get(side)
                if b and b.get("elementId") not in ids:
                    errors.append(f"{side} de {e['id']} vers un élément absent")
    if palette:
        warnings += palette_warnings(palette, data["x-diagram"].get("used", []))
    support = data.get("x-diagram", {}).get("support")
    if support:
        width, height, least, unit = SUPPORTS[support]
        w, h = (max(t) - min(t) + 2 * padding for t in zip(*(p for e in els for s in segments(e) for p in s)))
        size = round(SUBT * min(width / w, height / h))
        if size < least:
            most = " × ".join(f"{SUBT * t / least:.0f}" for t in (width, height) if t < math.inf)
            warnings.append(f"{support} : texte affiché à {size} {unit}, {least} au moins ; le schéma fait {w:.0f} × {h:.0f}, "
                            f"viser {most}{' de large' * (height == math.inf)} au plus. Resserrer le plan"
                            + ", puis {sans légende}" * (support == "diapo" and height / h < width / w) + ", sinon vue d'ensemble + détail")
    groups = {}
    for e in els:
        for g in e.get("groupIds") or []:
            groups.setdefault(g, []).append(e)
    nodes = [e for e in els if e["type"] in SHAPES and e.get("backgroundColor", "transparent") != "transparent"
             and e.get("width", 0) >= 60 and e.get("height", 0) >= 40
             and not (e.get("strokeStyle") == "dashed" and not e.get("groupIds"))]     # cadre teinté : pas un bloc
    n_blocks = len({(e.get("groupIds") or [e["id"]])[0] for e in nodes
                    if e.get("strokeColor") != "#fab005"})   # post-it exclus ; badges déjà trop petits
    if n_blocks > MAX_NODES:
        warnings.append(f"{n_blocks} blocs : au-delà de {MAX_NODES}, découper en vue d'ensemble + détails")
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            if not set(a.get("groupIds") or []) & set(b.get("groupIds") or []) and overlap(bbox(a), bbox(b)):
                warnings.append(f"chevauchement : {a['id']} / {b['id']}")
    for g, members in groups.items():
        shapes = [m for m in members if m["type"] in SHAPES]
        if not shapes:
            continue
        shape = max(shapes, key=lambda s: s.get("width", 0) * s.get("height", 0))
        if shape.get("width", 0) < 40:
            continue
        room = shape["width"] * {"diamond": 0.55, "ellipse": 0.75}.get(shape["type"], 1) - 16
        for t in (m for m in members if m["type"] == "text"):
            w = text_width(str(t.get("text", "")), t.get("fontSize", 20), t.get("fontFamily", 5))
            if w > room:
                warnings.append(f"texte « {t['text'][:30]} » trop large pour {shape['id']} ({w:.0f} > {room:.0f} px)")
    lines = [e for e in els if e["type"] in ("arrow", "line") and not e.get("groupIds")]
    frames = [e for e in els if e["type"] == "rectangle" and e.get("strokeStyle") == "dashed"]
    for t in els:
        if t["type"] == "text" and not t.get("groupIds"):
            for l in lines + frames:
                if any(seg_hits_box(s, bbox(t)) for s in segments(l)):
                    warnings.append(f"texte « {t['text'][:30]} » posé sur {l['type']} {l['id']}")
                    break
    arrows = [e for e in els if e["type"] == "arrow"]
    leaders = [e for e in els if e["type"] == "line" and e.get("strokeStyle") == "dotted"]
    for i, a in enumerate(arrows):
        for n in nodes:
            if any(seg_hits_box(s, core(n)) for s in segments(a)):
                title = next((t["text"] for g in n.get("groupIds") or [] for t in groups[g] if t["type"] == "text"), n["id"])
                warnings.append(f"flèche {a['id']} traverse « {' '.join(title.split())[:30]} »")
        for b in arrows[i + 1:] + leaders:
            at = next((p for s in segments(a) for t in segments(b) if (p := crossing(s, t))), None)
            if at:
                what = f"flèches {a['id']} et {b['id']} se croisent" if b["type"] == "arrow" else \
                    f"ligne de rappel {b['id']} coupe la flèche {a['id']}"
                warnings.append(f"{what} en {at}")
    ends = {}
    for e in els:
        if e["type"] == "arrow" and e.get("endBinding") and e.get("points"):
            px, py = e["points"][-1]
            ends.setdefault(e["endBinding"]["elementId"], []).append((e["id"], e["x"] + px, e["y"] + py))
    for target, lst in ends.items():
        for i, (ia, xa, ya) in enumerate(lst):
            for ib, xb, yb in lst[i + 1:]:
                if abs(xa - xb) < 16 and abs(ya - yb) < 16:
                    warnings.append(f"pointes entassées sur {target} : {ia} / {ib}")
    return errors, warnings


def apply_style(data, style):
    s = STYLES[style]
    for e in data["elements"]:
        if e.get("type") == "text":
            if e.get("fontFamily") != 3:   # chasse fixe (kit MONO) gardée dans les deux styles
                e["fontFamily"] = s["fontFamily"]
        elif e.get("type") in SHAPES | {"arrow", "line"} or "roughness" in e:
            e["roughness"] = s["roughness"]
    data.setdefault("x-diagram", {})["style"] = style


# ================================================================== PNG : chunks drawthis
def png_chunks(data: bytes):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        die("ce fichier n'est pas un PNG")
    i, out = 8, []
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        out.append((data[i + 4:i + 8], data[i + 8:i + 8 + n]))
        i += 12 + n
    return out


def png_add_text(data: bytes, items: dict) -> bytes:
    """Ajoute des chunks zTXt (texte compressé) juste avant IEND, en remplaçant ceux de même clé."""
    keep = [(t, d) for t, d in png_chunks(data)
            if not (t == b"zTXt" and d.split(b"\0", 1)[0].decode("latin-1") in items)]
    body = b""
    for t, d in keep:
        if t == b"IEND":
            for k, v in items.items():
                payload = k.encode("latin-1") + b"\0\0" + zlib.compress(v.encode("utf-8"), 9)
                body += struct.pack(">I", len(payload)) + b"zTXt" + payload + \
                    struct.pack(">I", zlib.crc32(b"zTXt" + payload) & 0xFFFFFFFF)
        body += struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + body


def png_read_text(data: bytes) -> dict:
    out = {}
    for t, d in png_chunks(data):
        if t == b"zTXt":
            k, rest = d.split(b"\0", 1)
            out[k.decode("latin-1")] = zlib.decompress(rest[1:]).decode("utf-8")
    return out


# ================================================================== navigateur
def find_browser(explicit=None):
    if explicit:
        return explicit
    if os.environ.get("DRAWTHIS_BROWSER"):
        return os.environ["DRAWTHIS_BROWSER"]
    cands = []
    if sys.platform == "darwin":
        for app in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser", "Google Chrome Canary"):
            for root in ("/Applications", str(Path.home() / "Applications")):
                cands.append(f"{root}/{app}.app/Contents/MacOS/{app}")
    elif sys.platform == "win32":
        for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")):
            if base:
                cands += [rf"{base}\Microsoft\Edge\Application\msedge.exe",
                          rf"{base}\Google\Chrome\Application\chrome.exe",
                          rf"{base}\BraveSoftware\Brave-Browser\Application\brave.exe"]
    else:
        cands += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium",
                                            "chromium-browser", "microsoft-edge", "brave-browser")]
    for c in cands:
        if c and Path(c).exists():
            return c
    die("aucun navigateur Chrome/Edge/Chromium trouvé. En installer un, ou demander à l'utilisateur le chemin du sien et le "
        "passer avec --browser CHEMIN (variable DRAWTHIS_BROWSER pour le retenir).")


PAGE = """<!doctype html><html><head><meta charset="utf-8">
<script>window.EXCALIDRAW_ASSET_PATH="https://esm.sh/@excalidraw/excalidraw@__V__/dist/prod/";</script>
</head><body><script type="module">
const post = r => fetch("/result", { method: "POST", body: JSON.stringify(r) });
window.addEventListener("error", e => post({ error: String(e.message || e) }));
window.addEventListener("unhandledrejection", e => post({ error: String((e.reason && e.reason.stack) || e.reason) }));
const asked = fetch("/job");   // la réponse arrive quand le schéma est placé : la bibliothèque se charge pendant ce temps
let EX;
try { EX = await import("https://esm.sh/@excalidraw/excalidraw@__V__?deps=react@18.3.1,react-dom@18.3.1"); }
catch (e) { await post({ error: "bibliothèque Excalidraw non chargée (Internet ? esm.sh ?) : " + e }); throw e; }
const job = await (await asked).json();
const texts = job.elements.filter(e => e.type === "text");
if (job.measure) {   // premier rendu : toutes les polices, avec tous les caractères utiles
  const chars = [...new Set(job.charset + texts.map(e => e.text).join(""))].filter(c => c !== "\\n").join("");
  texts.push(...EX.convertToExcalidrawElements([3, 5, 6].map((f, i) =>
    ({ type: "text", x: 0, y: i * 80, text: chars, fontSize: 20, fontFamily: f }))));
}
// 1. Un export minuscule fait charger à Excalidraw les polices utilisées, avant de mesurer les textes.
await EX.exportToCanvas({ elements: EX.restoreElements(texts, null), appState: {}, files: null,
  getDimensions: () => ({ width: 1, height: 1, scale: 0.01 }) });
const NAMES = { 3: "Cascadia", 5: "Excalifont", 6: "Nunito" };
for (const f of new Set(texts.map(e => e.fontFamily)))
  if (![...document.fonts].some(ff => ff.family.replace(/["']/g, "") === NAMES[f] && ff.status === "loaded"))
    { await post({ error: `police ${NAMES[f]} non chargée` }); throw new Error("fonts"); }
// 2. Mesures des polices (au premier rendu seulement).
let metrics = null;
if (job.measure) {
  const ctx = document.createElement("canvas").getContext("2d");
  metrics = {};
  for (const f of [5, 6]) {
    ctx.font = `100px ${NAMES[f]}`;
    const m = {};
    for (const c of job.charset) m[c] = Math.round(ctx.measureText(c).width / 100 * 10000) / 10000;
    metrics[f] = m;
  }
}
// 3. Remesurer les textes avec les vraies polices en gardant leur centre.
const centers = new Map();
for (const e of job.elements)
  if (e.type === "text" && !e.containerId && (e.textAlign || "center") === "center") centers.set(e.id, e.x + (e.width || 0) / 2);
const els = EX.restoreElements(job.elements, null, { refreshDimensions: true, repairBindings: true })
  .map(e => centers.has(e.id) ? { ...e, x: centers.get(e.id) - e.width / 2 } : e);
// 4. PNG avec la scène intégrée (réouvrable dans Excalidraw).
const blob = await EX.exportToBlob({
  elements: els, files: null, mimeType: "image/png", exportPadding: job.padding,
  appState: { exportBackground: true, viewBackgroundColor: "#ffffff", exportWithDarkMode: false, exportEmbedScene: job.embed },
  getDimensions: (w, h) => ({ width: w * job.scale, height: h * job.scale, scale: job.scale }),
});
const png = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(blob); });
await post({ png, elements: els, metrics });
</script></body></html>"""


def take_profile():
    """Profil de navigateur libre : deux rendus simultanés ne partagent pas le même (sinon ils se bloquent).
    Le profil garde le cache HTTP (esm.sh) d'un rendu à l'autre. Renvoie (dossier, verrou à garder ouvert)."""
    for n in range(1, 9):
        prof = cache_dir() / ("chrome-profile" if n == 1 else f"chrome-profile-{n}")
        try:
            prof.mkdir(parents=True, exist_ok=True)
            lock = open(prof.with_name(prof.name + ".lock"), "w")
        except OSError:
            break
        try:                                         # verrou du système : libéré même si le rendu est tué
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return prof, lock
        except OSError:
            lock.close()
    return Path(tempfile.mkdtemp(prefix="drawthis-")), None


class Browser:
    """Navigateur sans interface, lancé dès la création : il démarre pendant que le schéma se prépare.
    La page et le job sont servis sur 127.0.0.1 ; `render(job)` attend le POST /result."""

    def __init__(self, path, wait):
        self.path, self.wait = path, wait
        self.job, self.ready, self.done, self.result, self.proc = None, threading.Event(), threading.Event(), {}, None
        page = PAGE.replace("__V__", EXCALIDRAW_VERSION).encode()
        session = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, body, ctype):
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:                      # navigateur arrêté entre-temps
                    pass

            def do_GET(self):
                if self.path.startswith("/job"):
                    session.ready.wait()
                    self._send(json.dumps(session.job).encode(), "application/json")
                else:
                    self._send(page, "text/html; charset=utf-8")

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                session.result.update(json.loads(self.rfile.read(n) or b"{}"))
                self._send(b"ok", "text/plain")
                session.done.set()

        try:
            self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        except OSError as e:
            die(f"serveur local impossible ({e}). Le sandbox de Claude Code bloque les ports locaux : {UNSANDBOX}")
        self.srv.handle_error = lambda *a: None      # connexion coupée à l'arrêt du navigateur
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.profile, self.lock = take_profile()
        self._launch([])

    def _launch(self, extra):
        cmd = [self.path, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               "--disable-extensions", "--hide-scrollbars", f"--user-data-dir={self.profile}", *extra,
               f"http://127.0.0.1:{self.srv.server_address[1]}/"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def close(self):
        """Arrête le navigateur ; renvoie sa sortie d'erreur."""
        self.proc.terminate()
        try:
            return self.proc.communicate(timeout=10)[1].decode(errors="replace")
        except subprocess.TimeoutExpired:
            self.proc.kill()
            return ""

    def render(self, job):
        self.job = job
        self.ready.set()
        ok = self.done.wait(self.wait)
        err = self.close()
        if not ok:   # certains bacs à sable (sandbox de Claude Code) empêchent celui de Chrome
            self._launch(["--no-sandbox"])
            ok = self.done.wait(self.wait)
            err = self.close()
        if not ok:
            tail = "\n".join(l for l in err.splitlines()[-8:] if l.strip())
            die(f"le navigateur n'a rien renvoyé en {self.wait} s. Si le sandbox de Claude Code est actif : {UNSANDBOX}\n{tail}")
        msg = self.result.get("error")
        if msg and not any(n in msg for n in NOISE):
            if "esm.sh" in msg or "dynamically imported module" in msg:
                msg = ("bibliothèque Excalidraw non chargée : le rendu a besoin d'Internet (esm.sh). "
                       "Dans Claude Code, autoriser l'accès réseau pour cette commande.\n  détail : " + msg[:200])
            die(msg)
        return self.result


# ================================================================== entrées / sorties
def source_suffix(src):
    return ".txt" if spec.is_spec(src) else ".gen.py"


def load_scene(path: Path, subs=()):
    """Retourne (scène, source ou None) à partir d'une description, d'un .gen.py, .excalidraw ou .png.
    subs : remplacements (ancien, nouveau) à faire dans la source intégrée au PNG."""
    if path.suffix == ".txt" or str(path) == "-":
        src = sys.stdin.buffer.read().decode("utf-8") if str(path) == "-" else path.read_text(encoding="utf-8")
        try:
            return spec.build(src).scene(), src
        except spec.SpecError as e:
            die(f"description : {e}")
    if path.suffix == ".py":
        src = path.read_text(encoding="utf-8")
        tmp = Path(tempfile.mkdtemp(prefix="drawthis-")) / "scene.excalidraw"
        env = dict(os.environ, DRAWTHIS_SCENE=str(tmp),
                   PYTHONPATH=os.pathsep.join(filter(None, [str(HERE), os.environ.get("PYTHONPATH")])))
        r = subprocess.run([sys.executable, str(path)], env=env, capture_output=True, text=True)
        if r.returncode != 0:
            die(f"le générateur a échoué :\n{r.stderr[-2000:]}")
        if not tmp.exists():
            die("le générateur n'a pas appelé d.save()")
        return json.loads(tmp.read_text(encoding="utf-8")), src
    if path.suffix == ".png":
        meta = png_read_text(path.read_bytes())
        if GEN_KEY not in meta:
            die("ce PNG ne contient pas de générateur drawthis")
        tmp = Path(tempfile.mkdtemp(prefix="drawthis-")) / (path.stem + source_suffix(meta[GEN_KEY]))
        src = meta[GEN_KEY]
        for old, new in subs:
            if src.count(old) != 1:
                die(f"--sub : « {old} » apparaît {src.count(old)} fois dans la source, il faut exactement une fois.\n\n{src.strip()}")
            src = src.replace(old, new)
        tmp.write_text(src, encoding="utf-8")
        return load_scene(tmp)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        die(f"lecture impossible de {path} : {e}")
    if data.get("type") != "excalidraw":
        die("ce n'est pas un fichier Excalidraw")
    return data, None


def save_metrics(m):
    if not m:
        return
    out = {"_info": "Largeurs mesurées par drawthis au premier rendu (fraction de fontSize)."}
    for f, chars in m.items():
        vals = [v for c, v in chars.items() if c.isalpha()]
        out[str(f)] = {"default": round(sum(vals) / len(vals), 4), "chars": chars}
    try:
        p = cache_dir() / "metrics.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def main():
    ap = argparse.ArgumentParser(description="drawthis : validation et rendu PNG d'un schéma.")
    ap.add_argument("input", type=Path, help="- (description sur l'entrée standard), .txt, .gen.py, .excalidraw ou .png drawthis")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--style", choices=sorted(STYLES))
    ap.add_argument("--scale", type=float, default=2)
    ap.add_argument("--padding", type=int, default=40)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--extract", action="store_true")
    ap.add_argument("--sub", nargs=2, action="append", default=[], metavar=("ANCIEN", "NOUVEAU"),
                    help="remplace un texte dans la source du PNG avant de le re-rendre (répétable)")
    ap.add_argument("--keep-scene", action="store_true")
    ap.add_argument("--no-embed", action="store_true", help="PNG sans générateur ni scène (pour publier)")
    ap.add_argument("--browser")
    ap.add_argument("--wait", type=int, default=90)
    a = ap.parse_args()
    stdin = str(a.input) == "-"
    if stdin and not (a.out or a.check):
        die("avec une description sur l'entrée standard, donner --out CHEMIN.png")
    if a.sub and a.input.suffix != ".png":
        die("--sub modifie la source intégrée à un PNG : donner le PNG")
    if not stdin and not a.input.exists():
        die(f"fichier introuvable : {a.input}")

    if a.extract:
        meta = png_read_text(a.input.read_bytes())
        if GEN_KEY not in meta:
            die("ce PNG ne contient pas de générateur drawthis")
        dest = a.out or Path(tempfile.gettempdir()) / "drawthis" / (a.input.stem + source_suffix(meta[GEN_KEY]))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(meta[GEN_KEY], encoding="utf-8")
        hint = "" if spec.is_spec(meta[GEN_KEY]) else ("\nSource en Python (ancien schéma) : se corrige aussi avec --sub, positions calculées "
                                                       "à la main ; fonctions dans references/format-excalidraw.md")
        print(f"{dest}{hint}\n\n{meta[GEN_KEY].strip()}")
        return

    t0 = time.time()
    browser = None if a.check else Browser(find_browser(a.browser), a.wait)
    try:
        draw(a, browser, t0)
    finally:
        if browser and browser.proc.poll() is None:
            browser.close()


def draw(a, browser, t0):
    data, gen_src = load_scene(a.input, a.sub)
    errors, warnings = validate(data, a.padding)
    for w in warnings:
        print("  ATTENTION :", w)
    if errors:
        for e in errors:
            print("  ERREUR :", e)
        die(f"{len(errors)} erreur(s) : corrige le générateur avant le rendu.")
    if a.check:
        print(f"OK : {a.input.name} valide ({len(warnings)} avertissement(s)).")
        return

    style = a.style or data.get("x-diagram", {}).get("style", "croquis")
    apply_style(data, style)
    name = a.input.name.split(".")[0]
    out = a.out or (a.input if a.input.suffix == ".png" else Path.cwd() / f"{name}.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    measure = not (cache_dir() / "metrics.json").exists()
    job = {"elements": data["elements"], "scale": a.scale, "padding": a.padding,
           "measure": measure, "charset": CHARSET, "embed": not a.no_embed}
    res = browser.render(job)
    png = base64.b64decode(res["png"].split(",", 1)[1])
    items = {META_KEY: json.dumps({"style": style, **{k: v for k, v in data.get("x-diagram", {}).items()
                                                        if k != "style"}}, ensure_ascii=False)}
    if gen_src:
        items[GEN_KEY] = gen_src
    out.write_bytes(png if a.no_embed else png_add_text(png, items))
    save_metrics(res.get("metrics"))
    if a.keep_scene:
        data["elements"] = res["elements"]
        out.with_suffix(".excalidraw").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK : {out} (style {style}, ×{a.scale:g}, {time.time() - t0:.1f} s)")


if __name__ == "__main__":
    main()
