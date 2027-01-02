"""
Kit de dessin du skill drawthis : produit des scènes Excalidraw conformes à la charte (style C).

On place les blocs par leur CENTRE ; le kit calcule leur taille à partir du texte mesuré, route les
flèches (droites ou coudées), écarte les arrivées multiples, place les libellés à côté des traits,
puis ajoute légende et cartouche (titre centré au-dessus, date en pied de page). Bibliothèque standard uniquement.

Un générateur ne s'exécute pas seul : on le passe à render.py, qui le lance, valide la scène et
produit le PNG (avec la scène et le générateur intégrés) :

    from kit import Diagram
    d = Diagram("Cycle d'une alerte")                 # style="classique" pour le trait net
    a = d.block("Alarme", "toutes les 10 min", "gris", 300, 160, shape="ellipse")
    b = d.block("Nouvelles ?", None, "jaune", 300, 320, shape="diamond")
    d.arrow(a, b)
    d.legend([("gris", "déclencheur"), ("jaune", "décision")])
    d.save()

    python3 render.py alerte.gen.py --out docs/diagrams/alerte.png

Voir examples/*.gen.py pour des schémas complets.
"""
from __future__ import annotations

import datetime as _dt
import itertools
import json
import math
import os
import re
import sys
from pathlib import Path

INK, SUB, FRAME = "#1e1e1e", "#495057", "#868e96"
COLORS = {  # nom : (fond, trait)
    "gris": ("#e9ecef", "#868e96"), "blanc": ("#ffffff", "#1e1e1e"), "bleu": ("#a5d8ff", "#1971c2"),
    "violet": ("#d0bfff", "#6741d9"), "jaune": ("#ffec99", "#f08c00"), "vert": ("#b2f2bb", "#2f9e44"),
    "rouge": ("#ffc9c9", "#e03131"), "note": ("#fff3bf", "#fab005"),
}
TINTS = {  # type « Structure » : nom : (zone, feuille), teintes claires sans trait
    "gris": ("#f8f9fa", "#e9ecef"), "bleu": ("#e7f5ff", "#d0ebff"), "violet": ("#f3f0ff", "#e5dbff"),
    "jaune": ("#fff9db", "#fff3bf"), "vert": ("#ebfbee", "#d3f9d8"), "rouge": ("#fff5f5", "#ffe3e3"),
}
ZONES = [  # option {par zone}, dans l'ordre des cadres : (fond, bord) du cadre, de ses blocs, de ses données.
    # Teintes voisines de celle du cadre (moins de 60° d'écart) : opposées, elles jurent. Bord du cadre plus clair que celui des blocs.
    (("#e7f5ff", "#228be6"), ("#99e9f2", "#0c8599"), ("#bac8ff", "#3b5bdb")),      # bleu : cyan, indigo
    (("#e3fafc", "#15aabf"), ("#a5d8ff", "#1971c2"), ("#b2f2bb", "#2f9e44")),      # cyan : bleu, vert
    (("#fff4e6", "#fd7e14"), ("#fcc2d7", "#c2255c"), ("#ffd8a8", "#e8590c")),      # orange : rose, orange
    (("#f3f0ff", "#7950f2"), ("#eebefa", "#9c36b5"), ("#bac8ff", "#3b5bdb")),      # violet : mauve, indigo
    (("#ebfbee", "#40c057"), ("#96f2d7", "#099268"), ("#d8f5a2", "#66a80f")),      # vert : sarcelle, citron
    (("#fff9db", "#fab005"), ("#ffd8a8", "#e8590c"), ("#ffec99", "#f08c00")),      # jaune : orange, jaune
]
LINKS = {"noir": INK, "gris": FRAME, "bleu": "#1971c2", "orange": "#e8590c", "rouge": "#e03131", "vert": "#2f9e44"}
FONT = 5            # Excalifont ; le style (croquis/classique) est appliqué par render.py
MONO = 3            # Cascadia : identifiants techniques, gardée quel que soit le style
SHAPE_W, LINK_W = 1, 1.5
GAP = 8             # distance flèche / forme
MIN_W, PAD_X, PAD_Y = 160, 24, 14
TITLE, SUBT, SMALL = 20, 16, 14
SUPPORTS = {  # zone utile (largeur, hauteur), taille minimale d'un texte de 16 une fois affiché
    "diapo": (1760, 860, 22, "px"),             # 1920 × 1080 moins le titre et les marges
    "readme": (830, math.inf, 10, "px"),        # largeur d'une image sur la page d'un dépôt GitHub
    "a4": (482, 700, 7, "pt"),                  # debout, moins des marges de 2 cm et une ligne de titre
}
BRAND = ("bleu", "violet", "vert", "gris", "orange")      # couleurs qu'une charte peut remplacer

_METRICS = None


def cache_dir() -> Path:
    """Dossier de cache (mesures des polices, profil du navigateur)."""
    if os.environ.get("DRAWTHIS_CACHE"):
        return Path(os.environ["DRAWTHIS_CACHE"])
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "drawthis"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "drawthis"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "drawthis"


def _metrics():
    """Mesures exactes (cache, écrit au premier rendu) sinon estimation livrée avec le skill."""
    global _METRICS
    if _METRICS is None:
        for p in (cache_dir() / "metrics.json", Path(__file__).with_name("metrics.json")):
            try:
                _METRICS = json.loads(p.read_text(encoding="utf-8"))
                break
            except (OSError, ValueError):
                continue
        else:
            _METRICS = {}
    return _METRICS


def text_width(s: str, size: float, font: int = FONT) -> float:
    """Largeur mesurée (metrics.json) de la ligne la plus longue."""
    if font == MONO:   # chasse fixe : même avance pour tous les caractères
        return max(len(line) for line in s.split("\n")) * 0.6 * size
    m = _metrics().get(str(font), {"default": 0.52, "chars": {}})
    ch, dflt = m.get("chars", {}), m.get("default", 0.52)
    return max(sum(ch.get(c, dflt) for c in line) * size for line in s.split("\n"))


def text_height(s: str, size: float) -> float:
    return size * 1.25 * (s.count("\n") + 1)


def crossing(s, t, m=2):
    """Point où deux segments se croisent à plus de m px de leurs bouts (sinon ils se rejoignent), ou None."""
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = *s, *t
    ux, uy, vx, vy = bx - ax, by - ay, dx - cx, dy - cy
    den = ux * vy - uy * vx
    if abs(den) < 1e-9:
        return None
    p, q = ((cx - ax) * vy - (cy - ay) * vx) / den, ((cx - ax) * uy - (cy - ay) * ux) / den
    lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
    if m < p * lu < lu - m and m < q * lv < lv - m:
        return round(ax + p * ux), round(ay + p * uy)
    return None


class Node:
    """Bloc placé. Coordonnées utiles : x, y, w, h, cx, cy, left, right, top, bottom."""

    def __init__(self, id, shape, x, y, w, h):
        self.id, self.shape, self.x, self.y, self.w, self.h = id, shape, x, y, w, h

    cx = property(lambda s: s.x + s.w / 2)
    cy = property(lambda s: s.y + s.h / 2)
    left = property(lambda s: s.x)
    right = property(lambda s: s.x + s.w)
    top = property(lambda s: s.y)
    bottom = property(lambda s: s.y + s.h)

    def side_point(self, side, t=0.5):
        """Point du bord `side` (left/right/top/bottom), t = position le long du bord (0..1)."""
        if self.shape in ("diamond", "ellipse", "dot"):
            t = 0.5
        if side == "left":
            return (self.x, self.y + self.h * t)
        if side == "right":
            return (self.x + self.w, self.y + self.h * t)
        if side == "top":
            return (self.x + self.w * t, self.y)
        return (self.x + self.w * t, self.y + self.h)


_NORMAL = {"left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1)}
CORNERS = {"top-left": (-1, -1), "top-right": (1, -1), "bottom-left": (-1, 1), "bottom-right": (1, 1)}


# ================================================================== charte d'un projet
def _linear(c):
    """« #rrggbb » → rouge, vert, bleu linéaires, de 0 à 1."""
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))]


def _mix(c, part, end):
    """Couleur c gardée à `part` (0 à 1), complétée de blanc (end=255) ou de noir (end=0)."""
    return "#" + "".join(f"{round(int(c[i:i + 2], 16) * part + end * (1 - part)):02x}" for i in (1, 3, 5))


def contrast(a, b):
    """Contraste WCAG entre deux couleurs, de 1 à 21."""
    lo, hi = sorted(sum(k * v for k, v in zip((0.2126, 0.7152, 0.0722), _linear(c))) for c in (a, b))
    return (hi + 0.05) / (lo + 0.05)


def far(a, b):
    """Écart perçu entre deux couleurs (distance OKLab)."""
    def lab(c):
        r, g, b = _linear(c)
        l, m, s = ((x * r + y * g + z * b) ** (1 / 3) for x, y, z in
                   ((0.4122, 0.5363, 0.0515), (0.2119, 0.6807, 0.1074), (0.0883, 0.2817, 0.6300)))
        return 0.2105 * l + 0.7936 * m - 0.0041 * s, 1.9780 * l - 2.4286 * m + 0.4506 * s, 0.0259 * l + 0.7828 * m - 0.8087 * s
    return math.dist(lab(a), lab(b))


def brand(c):
    """Couleur d'une charte → (fond, trait, zone, feuille) : un fond clair où un sous-titre reste lisible,
    un trait foncé juste assez pour se lire sur blanc."""
    fond = next(f for t in range(60, -1, -1) if contrast(SUB, f := _mix(c, t / 100, 255)) >= 5.5)
    trait = next(s for t in range(100, -1, -1) if contrast(s := _mix(c, t / 100, 0), "#ffffff") >= 3)
    return fond, trait, _mix(fond, 0.3, 255), _mix(fond, 0.6, 255)


def themed(palette):
    """COLORS, TINTS et LINKS, avec les couleurs de la charte {"bleu": "#3b5bdb"} à la place de celles qu'elle cite."""
    if not palette:
        return COLORS, TINTS, LINKS      # les tables elles-mêmes : un générateur a pu y ajouter une couleur
    colors, tints, links = dict(COLORS), dict(TINTS), dict(LINKS)
    for name, code in palette.items():
        if name not in BRAND or not re.fullmatch("#[0-9a-fA-F]{6}", code):
            raise ValueError(f"palette : « {name}={code} » refusé ; attendu : {', '.join(BRAND)} = #rrggbb (rouge et jaune gardent leur sens)")
        fond, trait, zone, leaf = brand(code)
        if name in COLORS:
            colors[name], tints[name] = (fond, trait), (zone, leaf)
        if name in LINKS:
            links[name] = trait
    return colors, tints, links


class Diagram:
    def __init__(self, title: str, lang: str = "fr", date: str | bool | None = None, subtitle: str | None = None,
                 style: str = "croquis", header: bool = True, support: str | None = None,
                 palette: dict | None = None):
        """style : "croquis" (défaut) ou "classique" ; lang : "fr" ou "en" ; date=False : sans date ;
        support : "diapo", "a4" ou "readme", render.py y vérifie la taille du texte ;
        palette : couleurs d'une charte, {"bleu": "#3b5bdb"}."""
        if support and support not in SUPPORTS:
            raise ValueError(f"support « {support} » inconnu ({', '.join(SUPPORTS)})")
        self.els, self.n, self.seed = [], 0, 1000
        self.title, self.lang, self.style, self.support = title, lang, style, support
        self.palette = palette or {}
        self.colors, self.tints, self.links = themed(self.palette)
        self.used = set()       # (famille, couleur) dessinées : render.py y compare celles de la charte
        self.arrows = []        # flèches en attente (routées à save())
        self.content = []       # éléments de contenu (pour placer légende et cartouche)
        self.header, self.date, self.subtitle = header, date, subtitle   # cartouche placé à save()

    # ---------------------------------------------------------------- bas niveau
    def _id(self, p):
        self.n += 1
        return f"{p}-{self.n}"

    def _el(self, t, x, y, w, h, content=True, **kw):
        self.seed += 7
        e = {"id": kw.pop("id", None) or self._id(t[:3]), "type": t, "x": round(x, 2), "y": round(y, 2),
             "width": round(w, 2), "height": round(h, 2), "angle": 0, "strokeColor": INK,
             "backgroundColor": "transparent", "fillStyle": "solid", "strokeWidth": SHAPE_W,
             "strokeStyle": "solid", "roughness": 1, "opacity": 100, "groupIds": [], "roundness": None,
             "seed": self.seed, "boundElements": [], "isDeleted": False, "locked": False}
        e.update(kw)
        self.els.append(e)
        if content:
            self.content.append(e)
        return e

    def text(self, s, x, y, size=SUBT, color=INK, align="center", group=None, content=True, mono=False):
        """Texte libre. align=center : x est le CENTRE ; align=left : x est le bord gauche. y = haut.
        mono=True : police à chasse fixe (identifiant, chemin, commande)."""
        font = MONO if mono else FONT
        w, h = text_width(s, size, font), text_height(s, size)
        tx = x - w / 2 if align == "center" else x
        return self._el("text", tx, y, w, h, content=content, text=s, originalText=s, fontSize=size,
                        fontFamily=font, textAlign=align, verticalAlign="top", strokeColor=color,
                        lineHeight=1.25, containerId=None, autoResize=True,
                        groupIds=[group] if group else [])

    def _labels(self, cx, cy, title, sub, g, color_title=INK):
        th = text_height(title, TITLE)
        total = th + (3 + text_height(sub, SUBT) if sub else 0)
        top = cy - total / 2
        self.text(title, cx, top, TITLE, color_title, group=g)
        if sub:
            self.text(sub, cx, top + th + 3, SUBT, SUB, group=g)

    @staticmethod
    def size_for(title, sub=None, shape="rect", min_w=MIN_W):
        """Taille (w, h) qu'aurait un bloc pour ce texte."""
        tw = max(text_width(title, TITLE), text_width(sub, SUBT) if sub else 0)
        w = max(min_w, tw + 2 * PAD_X)
        h = 2 * PAD_Y + text_height(title, TITLE) + (3 + text_height(sub, SUBT) if sub else 0)
        h = max(56, h)
        if shape == "diamond":
            w, h = w * 1.8, h * 1.8
        elif shape == "ellipse":
            w, h = w * 1.4, h * 1.4
        elif shape == "cylinder":
            h += 32
        return round(w), round(h)

    # ---------------------------------------------------------------- blocs
    def block(self, title, sub, color, cx, cy, shape="rect", dashed=False, w=None, h=None, min_w=MIN_W) -> Node:
        """Bloc centré sur (cx, cy). shape : rect | ellipse | diamond | cylinder. `title` peut contenir \\n.
        Préfixer le titre par « ✦ » pour une étape réalisée par un modèle IA."""
        aw, ah = self.size_for(title, sub, shape, min_w)
        w, h = max(w or 0, aw), max(h or 0, ah)
        x, y = cx - w / 2, cy - h / 2
        bg, st = self.colors[color]
        self.used.add(("blocs", color))
        g = self._id("g")
        style = "dashed" if dashed else "solid"
        if shape == "cylinder":
            e = 16
            self._el("ellipse", x, y + h - 2 * e, w, 2 * e, backgroundColor=bg, strokeColor=st,
                     strokeStyle=style, groupIds=[g], roundness={"type": 2})
            body = self._el("rectangle", x, y + e, w, h - 2 * e, backgroundColor=bg, strokeColor="transparent",
                            groupIds=[g])
            for lx in (x, x + w):
                self._el("line", lx, y + e, 0, h - 2 * e, points=[[0, 0], [0, h - 2 * e]], strokeColor=st,
                         strokeStyle=style, groupIds=[g])
            self._el("ellipse", x, y, w, 2 * e, backgroundColor=bg, strokeColor=st, strokeStyle=style,
                     groupIds=[g], roundness={"type": 2})
            self._labels(cx, cy + e / 2, title, sub, g)
            return Node(body["id"], "cylinder", x, y, w, h)
        kind = {"rect": "rectangle"}.get(shape, shape)
        el = self._el(kind, x, y, w, h, backgroundColor=bg, strokeColor=st, strokeStyle=style, groupIds=[g],
                      roundness={"type": 3} if kind == "rectangle" else {"type": 2})
        self._labels(cx, cy, title, sub, g)
        return Node(el["id"], shape, x, y, w, h)

    def container(self, label, nodes=None, box=None, pad=30, head=44, color=FRAME, mono=False,
                  label_pos="top-left", fill="transparent", label_color=None) -> Node:
        """Cadre en pointillés autour de `nodes` (marges auto) ou de `box`=(x, y, w, h).
        mono=True : nom en chasse fixe (type Structure).
        label_pos : coin du nom, top-left | top-right | bottom-left | bottom-right.
        fill : teinte de fond ; le cadre doit alors être dessiné avant ses blocs.
        label_color : couleur du nom, celle du bord par défaut."""
        if label_pos not in CORNERS:
            raise ValueError(f"label_pos inconnu : {label_pos} (choix : {', '.join(CORNERS)})")
        sx, sy = CORNERS[label_pos]
        lw = text_width(label, SUBT, MONO if mono else FONT)
        if nodes:
            x0 = min(n.left for n in nodes) - pad
            y0 = min(n.top for n in nodes) - (head if sy < 0 else pad)
            x1 = max(n.right for n in nodes) + pad
            y1 = max(getattr(n, "badge_bottom", n.bottom) for n in nodes) + (pad if sy < 0 else head)
            x1 = max(x1, x0 + lw + 2 * 16)
            box = (x0, y0, x1 - x0, y1 - y0)
        x, y, w, h = box
        el = self._el("rectangle", x, y, w, h, strokeColor=color, strokeStyle="dashed", strokeWidth=1,
                      backgroundColor=fill, roundness={"type": 3})
        self.text(label, x + 16 if sx < 0 else x + w - 16 - lw, y + 12 if sy < 0 else y + h - 12 - text_height(label, SUBT),
                  SUBT, label_color or color, align="left", mono=mono)
        return Node(el["id"], "container", x, y, w, h)

    def zone(self, title, color, items, cx, top, w=None, gap=10) -> Node:
        """Type Structure : zone teintée sans trait, titre en haut, feuilles pleine largeur empilées dessous.
        items : libellés (chasse fixe) ou (libellé, hauteur) ; « … » pour une répétition.
        Placée par son centre horizontal `cx` et son bord HAUT `top` ; empiler avec `top=zone.bottom + 18`.
        `w` et les hauteurs sont des minimums, agrandis si le texte ne tient pas."""
        zbg, lbg = self.tints[color]
        self.used.add(("zones", color))
        items = [it if isinstance(it, tuple) else (it, 44) for it in items]
        items = [(lab, max(lh, text_height(lab, SUBT) + 24)) for lab, lh in items]
        tw = max([text_width(title, TITLE)] + [text_width(lab, SUBT, MONO) for lab, _ in items])
        w = max(w or 320, tw + 2 * (20 + PAD_X))
        head = 27 + text_height(title, TITLE)
        h = head + sum(lh for _, lh in items) + gap * (len(items) - 1) + 20
        g = self._id("g")
        el = self._el("rectangle", cx - w / 2, top, w, h, backgroundColor=zbg, strokeColor="transparent",
                      groupIds=[g], roundness={"type": 3})
        self.text(title, cx, top + 14, TITLE, group=g)
        y = top + head
        for lab, lh in items:
            self._el("rectangle", cx - w / 2 + 20, y, w - 40, lh, backgroundColor=lbg, strokeColor="transparent",
                     groupIds=[g], roundness={"type": 3})
            self.text(lab, cx, y + lh / 2 - text_height(lab, SUBT) / 2, SUBT, SUB, group=g, mono=True)
            y += lh + gap
        return Node(el["id"], "zone", cx - w / 2, top, w, h)

    def badge(self, node: Node, label, color, gap=14) -> Node:
        """Petite étiquette de statut centrée sous un bloc. Le vert d'un statut ne suit pas la charte."""
        bg, st = (COLORS if color == "vert" else self.colors)[color]
        if color != "vert":
            self.used.add(("blocs", color))
        w = text_width(label, SMALL) + 28
        x, y = node.cx - w / 2, node.bottom + gap
        g = self._id("g")
        el = self._el("rectangle", x, y, w, 26, backgroundColor=bg, strokeColor=st, groupIds=[g],
                      roundness={"type": 3})
        self.text(label, node.cx, y + 4.25, SMALL, INK, group=g)
        node.badge_bottom = y + 26          # les cadres englobent aussi le badge
        return Node(el["id"], "badge", x, y, w, 26)

    def note(self, s, x, y, w=None) -> Node:
        """Post-it (coin haut gauche en x, y). Texte aligné à gauche, \\n pour les retours à la ligne."""
        bg, st = COLORS["note"]
        w = w or text_width(s, SUBT) + 32
        h = text_height(s, SUBT) + 28
        g = self._id("g")
        el = self._el("rectangle", x, y, w, h, backgroundColor=bg, strokeColor=st, groupIds=[g])
        self.text(s, x + 16, y + 14, SUBT, INK, align="left", group=g)
        return Node(el["id"], "note", x, y, w, h)

    def num(self, cx, cy, n):
        g = self._id("g")
        self._el("ellipse", cx - 14, cy - 14, 28, 28, backgroundColor=INK, strokeColor=INK, groupIds=[g],
                 roundness={"type": 2})
        self.text(str(n), cx, cy - 10, SUBT, "#ffffff", group=g)

    def start(self, cx, cy) -> Node:
        el = self._el("ellipse", cx - 9, cy - 9, 18, 18, backgroundColor=INK, strokeColor=INK,
                      roundness={"type": 2})
        return Node(el["id"], "dot", cx - 9, cy - 9, 18, 18)

    def end(self, cx, cy) -> Node:
        el = self._el("ellipse", cx - 13, cy - 13, 26, 26, strokeColor=INK, roundness={"type": 2})
        self._el("ellipse", cx - 7, cy - 7, 14, 14, backgroundColor=INK, strokeColor=INK, roundness={"type": 2})
        return Node(el["id"], "dot", cx - 13, cy - 13, 26, 26)

    @staticmethod
    def point(node: Node, where):
        """Point du bord d'un bloc : left | right | top | bottom, ou un coin (« bottom-right »…),
        pris sur le tracé réel du losange, de l'ellipse et du cylindre."""
        if where not in CORNERS:
            return node.side_point(where)
        sx, sy = CORNERS[where]
        if node.shape == "diamond":
            return node.cx + sx * node.w / 4, node.cy + sy * node.h / 4
        k = math.sqrt(0.5)
        if node.shape in ("ellipse", "dot"):
            return node.cx + sx * k * node.w / 2, node.cy + sy * k * node.h / 2
        if node.shape == "cylinder":   # couvercle et fond : ellipses de 16 de demi-hauteur
            return node.cx + sx * k * node.w / 2, node.cy + sy * (node.h / 2 - 16 + 16 * k)
        return node.cx + sx * node.w / 2, node.cy + sy * node.h / 2

    def leader(self, a, b):
        """Ligne de rappel pointillée (post-it → bloc). a, b : points (x, y)."""
        (x1, y1), (x2, y2) = a, b
        self._el("line", x1, y1, x2 - x1, y2 - y1, points=[[0, 0], [x2 - x1, y2 - y1]], strokeColor=FRAME,
                 strokeStyle="dotted")

    # ---------------------------------------------------------------- flèches
    def arrow(self, a, b, sides=None, via=None, color="noir", dashed=False, label=None, label_at=None,
              head=True, spread=True):
        """Flèche de a vers b (Node ou point (x, y)).
        sides=("right","left") force les bords ; sinon choisis selon la position relative.
        via=[(x, y), ...] : points de passage (coudes) à angle droit.
        label : libellé posé À CÔTÉ du plus long segment (jamais sur le trait) ; label_at=(x, y) pour forcer.
        Arrivées/départs multiples sur un même bord : écartés automatiquement (spread)."""
        if sides is None and isinstance(a, Node) and isinstance(b, Node):
            dx, dy = b.cx - a.cx, b.cy - a.cy
            if abs(dy) >= abs(dx):
                sides = ("bottom", "top") if dy > 0 else ("top", "bottom")
            else:
                sides = ("right", "left") if dx > 0 else ("left", "right")
        if color in self.links:
            self.used.add(("liens pointillés" if dashed else "liens", color))
        spec = dict(a=a, b=b, sides=sides or (None, None), via=via or [], color=self.links.get(color, color),
                    dashed=dashed, label=label, label_at=label_at, head=head, spread=spread)
        self.arrows.append(spec)
        return spec

    @staticmethod
    def _path(s):
        """Points de passage d'une flèche, d'un bout à l'autre."""
        if s.get("path"):      # tracé imposé (layout.py)
            return s["path"]
        pts, via = [], [tuple(p) for p in s["via"]]
        for end, node, side in (("a", s["a"], s["sides"][0]), ("b", s["b"], s["sides"][1])):
            if isinstance(node, Node):
                px, py = node.side_point(side, s.get("t_" + end, 0.5))
                nx, ny = _NORMAL[side]
                pts.append((px + nx * GAP, py + ny * GAP))
                if via:   # coude aligné sur le milieu du bord : il suit l'arrivée écartée, l'angle reste droit
                    i = 0 if end == "a" else -1
                    if side in ("left", "right") and abs(via[i][1] - node.cy) < 1:
                        via[i] = (via[i][0], py)
                    elif side in ("top", "bottom") and abs(via[i][0] - node.cx) < 1:
                        via[i] = (px, via[i][1])
            else:
                pts.append(tuple(node))
        p0, p1 = pts
        if via:
            return [p0, *via, p1]
        sa, sb = s["sides"]
        if abs(p0[0] - p1[0]) < 1 or abs(p0[1] - p1[1]) < 1:
            return [p0, p1]
        if sa in ("left", "right") and sb in ("left", "right"):
            mx = (p0[0] + p1[0]) / 2
            return [p0, (mx, p0[1]), (mx, p1[1]), p1]
        if sa in ("top", "bottom") and sb in ("top", "bottom"):
            my = (p0[1] + p1[1]) / 2
            return [p0, (p0[0], my), (p1[0], my), p1]
        if sa in ("left", "right"):
            return [p0, (p1[0], p0[1]), p1]
        return [p0, (p0[0], p1[1]), p1]

    def _crossings(self, lst):
        """Nombre de flèches du dessin coupées par celles de `lst`."""
        mine = [s for s, _ in lst]
        paths = {id(s): self._path(s) for s in self.arrows}
        segs = {k: list(zip(p, p[1:])) for k, p in paths.items()}
        return sum(any(crossing(u, v) for u in segs[id(s)] for v in segs[id(o)])
                   for s in mine for o in self.arrows if o is not s)

    def _route(self):
        slots = {}
        for s in self.arrows:
            for end, node, side in (("a", s["a"], s["sides"][0]), ("b", s["b"], s["sides"][1])):
                if isinstance(node, Node) and side and s["spread"]:
                    slots.setdefault((node.id, side), []).append((s, end))
        for (nid, side), lst in slots.items():
            n = len(lst)
            # trie selon la position de l'autre extrémité pour éviter les croisements
            def other(item):
                s, end = item
                o = s["b"] if end == "a" else s["a"]
                p = (o.cx, o.cy) if isinstance(o, Node) else o
                return p[1] if side in ("left", "right") else p[0]
            for i, item in enumerate(sorted(lst, key=other)):
                item[0]["t_" + item[1]] = (i + 1) / (n + 1) if n > 1 else 0.5
        for lst in slots.values():   # cet ordre croise encore des flèches : garder celui qui en croise le moins
            if 1 < len(lst) <= 5 and self._crossings(lst):
                def place(ts):
                    for (s, end), t in zip(lst, ts):
                        s["t_" + end] = t
                    return self._crossings(lst)
                place(min(itertools.permutations([s["t_" + end] for s, end in lst]), key=place))
        for s in self.arrows:
            path = self._path(s)
            x0, y0 = path[0]
            rel = [[round(px - x0, 2), round(py - y0, 2)] for px, py in path]
            xs, ys = [p[0] for p in rel], [p[1] for p in rel]
            bind = lambda n: {"elementId": n.id, "focus": 0, "gap": GAP} if isinstance(n, Node) and n.shape != "container" else None
            el = self._el("arrow", x0, y0, max(xs) - min(xs), max(ys) - min(ys), points=rel,
                          strokeColor=s["color"], strokeWidth=LINK_W,
                          strokeStyle="dashed" if s["dashed"] else "solid",
                          startArrowhead=None, endArrowhead="arrow" if s["head"] else None,
                          startBinding=bind(s["a"]), endBinding=bind(s["b"]))
            for n in (s["a"], s["b"]):
                if isinstance(n, Node) and n.shape != "container":
                    for e in self.els:
                        if e["id"] == n.id:
                            e["boundElements"].append({"id": el["id"], "type": "arrow"})
            if s["label"]:
                self._arrow_label(s, path)

    def _arrow_label(self, s, path):
        col = s["color"] if s["color"] not in (INK,) else SUB
        if s["label_at"]:
            x, y = s["label_at"]
            self.text(s["label"], x, y, SUBT, col, align="left")
            return
        segs = list(zip(path, path[1:]))
        (ax, ay), (bx, by) = max(segs, key=lambda p: abs(p[1][0] - p[0][0]) + abs(p[1][1] - p[0][1]))
        w, h = text_width(s["label"], SUBT), text_height(s["label"], SUBT)
        if abs(ay - by) < 1:      # segment horizontal : au-dessus, centré
            self.text(s["label"], (ax + bx) / 2, ay - h - 6, SUBT, col)
        elif ax <= min(p[0] for p in path) + 1 and len(path) > 2:   # segment le plus à gauche : à gauche
            self.text(s["label"], ax - w - 10, (ay + by) / 2 - h / 2, SUBT, col, align="left")
        else:                     # segment vertical : à droite, centré
            self.text(s["label"], ax + 10, (ay + by) / 2 - h / 2, SUBT, col, align="left")

    # ---------------------------------------------------------------- séquence
    def participants(self, names, y=140, gap=60, colors=None, x0=0):
        """Ligne de participants (boîtes h=56, même largeur). colors : liste de couleurs, défaut blanc."""
        w = max(self.size_for(n)[0] for n in names)
        nodes = []
        for i, name in enumerate(names):
            cx = x0 + w / 2 + i * (w + gap)
            nodes.append(self.block(name, None, (colors or ["blanc"] * len(names))[i], cx, y + 28, w=w))
        return nodes

    def actor(self, name, cx, y=140, sub=None) -> Node:
        """Acteur humain en bonhomme (tête, corps, bras, jambes) + nom et sous-titre dessous."""
        g = self._id("g")
        self._el("ellipse", cx - 8, y, 16, 16, strokeColor=INK, groupIds=[g], roundness={"type": 2})
        for (x1, y1, x2, y2) in ((cx, y + 16, cx, y + 34), (cx - 12, y + 22, cx + 12, y + 22),
                                 (cx, y + 34, cx - 10, y + 48), (cx, y + 34, cx + 10, y + 48)):
            self._el("line", x1, y1, x2 - x1, y2 - y1, points=[[0, 0], [x2 - x1, y2 - y1]], strokeColor=INK,
                     groupIds=[g])
        self.text(name, cx, y + 52, SUBT, INK, group=g)
        if sub:
            self.text(sub, cx, y + 72, SMALL, SUB, group=g)
        return Node(g, "actor", cx - 30, y, 60, 72 + (text_height(sub, SMALL) if sub else 0))

    def lifelines(self, nodes, bottom):
        for n in nodes:
            self._el("line", n.cx, n.bottom + 6, 0, bottom - n.bottom - 6,
                     points=[[0, 0], [0, bottom - n.bottom - 6]], strokeColor=FRAME, strokeStyle="dashed")

    def message(self, a: Node, b: Node, y, label, reply=False, dx=0):
        """Message horizontal entre lignes de vie à la hauteur y. reply=True : retour en pointillés.
        Libellé au-dessus, aligné à gauche après le départ. dx : décalage (barre d'activation)."""
        x1, x2 = a.cx + (dx if b.cx > a.cx else -dx), b.cx - (dx if b.cx > a.cx else -dx)
        self.arrow((x1, y), (x2, y), color="noir", dashed=reply, spread=False)
        lx = min(x1, x2) + 14
        self.text(label, lx, y - 26, SUBT, INK if not reply else SUB, align="left")

    def activation(self, n: Node, y1, y2):
        """Barre d'activation (rectangle étroit blanc) sur la ligne de vie de n."""
        self._el("rectangle", n.cx - 7, y1, 14, y2 - y1, backgroundColor="#ffffff", strokeColor=INK)

    def frame(self, kind, cond, first: Node, last: Node, y1, y2, margin=40, lead=0):
        """Cadre loop / alt / opt autour des lignes de vie de `first` à `last`, entre y1 et y2.
        L'onglet et la condition sont placés AVANT la première ligne de vie (jamais dessus) :
        laisser assez de place à gauche de `first`. margin, lead : débord à droite de `last`, à gauche de `first`
        (plus grand pour un cadre qui en contient un autre)."""
        tw = text_width(kind, SMALL) + 20
        cw = text_width(f"[{cond}]", SMALL) + 12 if cond else 0
        x = first.cx - max(tw + cw + 16, lead)
        w = last.cx + margin - x
        self._el("rectangle", x, y1, w, y2 - y1, strokeColor=FRAME, strokeStyle="dashed", strokeWidth=1,
                 roundness={"type": 3})
        self._el("rectangle", x, y1, tw, 26, backgroundColor="#e9ecef", strokeColor=FRAME)
        self.text(kind, x + tw / 2, y1 + 4.25, SMALL, SUB)
        if cond:
            self.text(f"[{cond}]", x + tw + 8, y1 + 4.25, SMALL, SUB, align="left")
        return Node(None, "container", x, y1, w, y2 - y1)

    def separator(self, x, y, w, cond=None):
        """Séparation pointillée entre deux branches d'un cadre alt."""
        self._el("line", x, y, w, 0, points=[[0, 0], [w, 0]], strokeColor=FRAME, strokeStyle="dashed")
        if cond:
            self.text(f"[{cond}]", x + 12, y + 6, SMALL, SUB, align="left")

    # ---------------------------------------------------------------- légende et sortie
    def legend(self, items, gap=60):
        """items : (couleur, libellé) pour une case, (couleur, libellé, True) en pointillés, ou ("ligne", couleur_lien, pointillé:bool, libellé).
        Placée 60 px sous le contenu et centrée sur lui, espacée selon la largeur réelle des libellés."""
        self._legend = (items, gap)

    def _place_legend(self):
        if not getattr(self, "_legend", None):
            return
        items, gap = self._legend
        x0, _, x1, y1 = self._bounds()
        y = y1 + gap
        x, start = 0, len(self.els)
        for it in items:
            if it[0] == "ligne":
                _, col, dashed, lab = it
                c = self.links.get(col, col)
                self._el("line", x, y + 12, 28, 0, points=[[0, 0], [28, 0]], strokeColor=c, strokeWidth=LINK_W,
                         strokeStyle="dashed" if dashed else "solid", content=False)
                t = self.text(lab, x + 38, y + 2, SUBT, SUB, align="left", content=False)
            else:
                col, lab, dashed = (*it, False)[:3]
                bg, st = self.colors[col]
                self._el("rectangle", x, y, 24, 24, backgroundColor=bg, strokeColor=st, content=False,
                         **({"strokeStyle": "dashed"} if dashed else {}))
                t = self.text(lab, x + 34, y + 2, SUBT, SUB, align="left", content=False)
            x = t["x"] + t["width"] + 40
        dx = (x0 + x1) / 2 - (x - 40) / 2
        for e in self.els[start:]:
            e["x"] = round(e["x"] + dx, 2)
        self._legend_bottom = y + 24

    def _bounds(self):
        """Emprise (x0, y0, x1, y1) du contenu, flèches comprises."""
        xs, ys = [], []
        for e in self.content:
            if e["type"] in ("arrow", "line"):
                xs += [e["x"] + p[0] for p in e["points"]]
                ys += [e["y"] + p[1] for p in e["points"]]
            else:
                xs += [e["x"], e["x"] + e["width"]]
                ys += [e["y"], e["y"] + e["height"]]
        return min(xs), min(ys), max(xs), max(ys)

    def _place_header(self):
        """Titre (+ sous-titre) centré au-dessus du contenu ; date en pied de page, en bas à droite."""
        if not self.header:   # sans cartouche : schéma intégré à un document qui porte déjà le titre
            return
        x0, y0, x1, y1 = self._bounds()
        cx = (x0 + x1) / 2
        th = text_height(self.title, 28)
        sh = 6 + text_height(self.subtitle, SUBT) if self.subtitle else 0
        top = y0 - 60 - th - sh
        self.text(self.title, cx, top, 28, INK, content=False)
        if self.subtitle:
            self.text(self.subtitle, cx, top + th + 6, SUBT, SUB, content=False)
        if self.date is False:
            return
        t = _dt.date.today()   # mois en lettres, sans locale : 03/12 se lirait 12 mars en anglais
        if self.lang == "fr":
            m = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()[t.month - 1]
            d = self.date or f"{'1er' if t.day == 1 else t.day} {m} {t.year}"
        else:
            m = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[t.month - 1]
            d = self.date or f"{m} {t.day}, {t.year}"
        s = ("Mis à jour le " if self.lang == "fr" else "Updated ") + d
        y = getattr(self, "_legend_bottom", y1) + (24 if hasattr(self, "_legend_bottom") else 40)
        self.text(s, x1 - text_width(s, SMALL), y, SMALL, FRAME, align="left", content=False)

    def scene(self) -> dict:
        """Route les flèches, place légende et cartouche, et renvoie la scène Excalidraw."""
        self._route()
        self._place_legend()
        self._place_header()
        return {"type": "excalidraw", "version": 2, "source": "skill-drawthis",
                "x-diagram": {"style": self.style, "lang": self.lang, "title": self.title,
                              **({"support": self.support} if self.support else {}),
                              **({"palette": self.palette, "used": sorted(self.used)} if self.palette else {})},
                "elements": self.els, "appState": {"viewBackgroundColor": "#ffffff", "gridSize": 20},
                "files": {}}

    def save(self, path=None):
        """Écrit la scène. Sans chemin : là où render.py l'attend (variable DRAWTHIS_SCENE),
        sinon <nom du script>.excalidraw à côté du générateur."""
        data = self.scene()
        if path is None:
            path = os.environ.get("DRAWTHIS_SCENE") or Path(sys.argv[0]).resolve().with_suffix(".excalidraw")
        p = Path(path)
        if p.suffix != ".excalidraw":
            p = p.with_name(p.name + ".excalidraw")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return p
