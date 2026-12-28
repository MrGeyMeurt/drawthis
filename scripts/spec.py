"""
Description texte d'un schéma → dessin complet. Claude écrit le contenu, ce module fait le reste :
couleurs et formes de la charte, placement (layout.py), libellés, légende, cartouche.

    workflow Alertes : cycle de vérification
    début alarme = Alarme | toutes les 10 min
    choix pause = En pause ?
    étape recup = Récupération | page de recherche
    fin fini = Terminé
    alarme > pause
    pause > fini : oui
    pause > recup : non
    recup > alarme

Syntaxe complète : SKILL.md. Bibliothèque standard uniquement.
"""
from __future__ import annotations

import re
import unicodedata

import layout
from kit import COLORS, CORNERS, FRAME, INK, LINKS, MONO, SMALL, SUB, SUBT, TITLE, Diagram, Node, text_height, text_width

GRAPHS = ("workflow", "architecture", "infra", "cycle")
KINDS = GRAPHS + ("sequence", "structure", "matrice")
ROLES = {  # rôle : (couleur, forme, nom dans la légende fr, en)
    "debut": ("gris", "ellipse", "déclencheur", "trigger"), "etape": ("bleu", "rect", "étape", "step"),
    "ia": ("bleu", "rect", "étape", "step"), "choix": ("jaune", "diamond", "décision", "decision"),
    "fin": ("vert", "ellipse", "fin", "end"), "ignore": ("gris", "rect", "ignoré", "skipped"),
    "erreur": ("rouge", "rect", "erreur", "error"),
    "client": ("gris", "rect", "client", "client"), "service": ("bleu", "rect", "service", "service"),
    "donnees": ("violet", "cylinder", "données", "data"), "externe": ("blanc", "rect", "externe", "external"),
    "appareil": ("gris", "rect", "appareil", "device"), "passerelle": ("blanc", "rect", "passerelle", "gateway"),
    "disque": ("bleu", "cylinder", "disque interne", "internal disk"),
    "stockage": ("violet", "cylinder", "stockage", "storage"),
    "manque": ("rouge", "rect", "manquant", "missing"),
    "initial": ("gris", "rect", "état initial", "initial state"), "actif": ("bleu", "rect", "actif", "active"),
    "attente": ("jaune", "rect", "en attente", "waiting"), "termine": ("vert", "rect", "terminé", "done"),
}
STATUS = {"garde": ("vert", "gardé", "kept"), "modifie": ("jaune", "modifié", "changed"),
          "nouveau": ("bleu", "nouveau", "new"), "retire": ("rouge", "retiré", "removed")}
ALIAS = {"declencheur": "debut", "start": "debut", "step": "etape", "decision": "choix", "end": "fin", "utilisateur": "client",
         "base": "donnees", "data": "donnees", "external": "externe", "disque-externe": "stockage", "device": "appareil",
         "active": "actif", "waiting": "attente", "done": "termine", "error": "erreur", "kept": "garde", "changed": "modifie",
         "new": "nouveau", "removed": "retire", "composant": "service", "frame": "cadre", "group": "cadre",
         "cycle-de-vie": "cycle", "matrix": "matrice", "lifecycle": "cycle", "actor": "acteur", "ai": "ia"}
ORDER = ["gris", "bleu", "jaune", "violet", "blanc", "vert", "rouge"]


class SpecError(ValueError):
    pass


def key(s):
    """Mot-clé sans accent ni majuscule : « Décision » → « decision »."""
    s = "".join(c for c in unicodedata.normalize("NFD", s.strip().lower()) if not unicodedata.combining(c))
    return ALIAS.get(s, s)


def is_spec(text):
    first = next((l for l in text.splitlines() if l.strip() and not l.strip().startswith("#")), "")
    return key(first.split()[0]) in KINDS if first.split() else False


# ================================================================== lecture
def _attrs(line):
    """Sépare « … {attr, attr} » : (ligne sans attributs, [attributs])."""
    m = re.search(r"\s*\{([^{}]+)\}\s*$", line)
    return (line[:m.start()], [a.strip() for a in m.group(1).split(",") if a.strip()]) if m else (line, [])


def _pair(s):
    t, _, sub = s.partition("|")
    return t.strip(), sub.strip() or None


def parse(text):
    lines = [(n, l.strip()) for n, l in enumerate(text.splitlines(), 1) if l.strip() and not l.strip().startswith("#")]
    if not lines:
        raise SpecError("description vide")
    head, opts = _attrs(lines[0][1])
    kind, _, title = head.partition(" ")
    kind = key(kind)
    if kind not in KINDS:
        raise SpecError(f"première ligne : « <type> Titre », type parmi {', '.join(KINDS)}")
    doc = {"kind": kind, "title": title.strip(), "opts": opts, "sub": None, "nodes": [], "groups": {}, "links": [], "notes": [],
           "legend": {}, "body": [], "cols": None}
    ids, stack = {}, []

    def fail(n, msg):
        raise SpecError(f"ligne {n} : {msg}")

    for n, line in lines[1:]:
        if line == "}":
            if not stack:
                fail(n, "« } » sans cadre ouvert")
            doc["body"].append(("close", stack.pop()))
            continue
        if line.endswith("{"):
            word, _, rest = line[:-1].strip().partition(" ")
            word = key(word)
            if word in ("loop", "opt", "alt") and kind == "sequence":
                stack.append(word)
                doc["body"].append(("open", word, rest.strip()))
                continue
            if word != "cadre":
                fail(n, "un bloc ouvrant s'écrit « cadre Nom { »" + (" ou « loop/opt/alt condition { »" if kind == "sequence" else ""))
            gid, eq, name = rest.partition("=")
            gid, name = (gid.strip(), name.strip()) if eq else (rest.strip(), rest.strip())
            if gid in ids:
                fail(n, f"identifiant « {gid} » déjà pris")
            doc["groups"][gid] = {"name": name, "parents": tuple(stack)}
            ids[gid] = "cadre"
            stack.append(gid)
            doc["body"].append(("open", "cadre", name))
            continue
        line, attrs = _attrs(line)
        word, _, rest = line.partition(" ")
        w = key(word)
        if kind == "structure" and w in ("zone", "colonne", "texte"):
            if w == "zone":
                left, eq, items = rest.partition("=")
                color, _, name = left.strip().partition(" ")
                if key(color) not in COLORS:
                    color, name = None, left.strip()
                doc["body"].append(("zone", color and key(color), name.strip(), [i.strip() for i in items.split(";") if i.strip()]))
            else:
                doc["body"].append((w, rest.lstrip("= ").strip()))
            continue
        if kind == "matrice" and w in STATUS:
            name, _, cells = rest.partition("=")
            cur, _, tgt = cells.partition(" > ")
            doc["body"].append(("row", w, name.strip(), _pair(cur), _pair(tgt) if tgt.strip() else None))
            continue
        if kind == "sequence" and w in ("sinon", "else"):
            doc["body"].append(("else", rest.strip()))
            continue
        left, eq, right = line.partition("=")
        if eq and ">" not in left:
            words = left.split()
            w = key(words[0]) if words else ""
            if w == "sous-titre" or w == "subtitle":
                doc["sub"] = right.strip()
                continue
            if w == "colonnes" or w == "columns":
                doc["cols"] = [c.strip() for c in right.split(">")]
                continue
            if w == "legende" or w == "legend":
                doc["legend"][" ".join(words[1:])] = right.strip()
                continue
            if w == "note":
                doc["notes"].append((words[1] if len(words) > 1 else None, right.strip().replace("\\n", "\n")))
                continue
            role = "acteur" if w == "acteur" else w
            if role not in ROLES and role != "acteur":
                fail(n, f"rôle inconnu « {words[0]} » (rôles : {', '.join(ROLES)})")
            nid = words[1] if len(words) > 1 else w
            if nid in ids:
                fail(n, f"identifiant « {nid} » déjà pris")
            t, sub = _pair(right)
            if not t:
                fail(n, "titre du bloc manquant")
            ids[nid] = role
            doc["nodes"].append({"id": nid, "role": role, "title": t, "sub": sub, "group": tuple(g for g in stack if g in doc["groups"]),
                                 "attrs": attrs})
            continue
        if ">" not in line and " -- " not in line:
            fail(n, f"ligne non comprise : « {line[:50]} »")
        path, _, label = line.partition(" : ")
        parts = re.split(r"\s*(~>|>|\s--\s)\s*", path.strip())
        ends = [[x.strip() for x in p.split(",")] for p in parts[::2]]
        for i, op in enumerate(parts[1::2]):
            for a in ends[i]:
                for b in ends[i + 1]:
                    doc["links"].append({"a": a, "b": b, "dashed": op == "~>", "line": "--" in op, "n": n, "attrs": attrs,
                                         "label": label.strip() or None if i == len(parts) // 2 - 1 else None})
                    doc["body"].append(("link", doc["links"][-1]))
    if stack:
        raise SpecError(f"cadre non fermé : {stack[-1]}")
    for l in doc["links"]:
        for e in (l["a"], l["b"]):
            if e not in ids:
                fail(l["n"], f"« {e} » n'est pas déclaré (connus : {', '.join(ids)})")
    for nid, _ in doc["notes"]:
        if nid is not None and nid not in ids:
            raise SpecError(f"note : « {nid} » n'est pas déclaré")
    return doc


# ================================================================== outils communs
def _wrap(s, limit):
    """Coupe un titre trop long en deux lignes équilibrées, sans isoler un « ? »."""
    s = s.replace("\\n", "\n")
    if "\n" in s or len(s) <= limit:
        return s
    words = re.sub(r" ([?!:;])", "\u00a0\\1", s).split(" ")
    if len(words) < 2:
        return s
    cut = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
    return (" ".join(words[:cut]) + "\n" + " ".join(words[cut:])).replace("\u00a0", " ")


def _diagram(doc):
    o = [key(a) for a in doc["opts"]]
    date = next((a[5:] for a in doc["opts"] if key(a).startswith("date ")), None)
    return Diagram(doc["title"], lang="en" if "en" in o else "fr", subtitle=doc["sub"],
                   style="classique" if "classique" in o else "croquis", header="sans titre" not in o,
                   date=False if "sans date" in o else date)


def _legend(d, doc, roles, links, colors=()):
    """Légende déduite des rôles et des traits utilisés, dès 4 couleurs ou un trait à expliquer."""
    en = d.lang == "en"
    names, custom = {}, {key(k): v for k, v in doc["legend"].items()}
    for r in roles:
        color = _color(doc["kind"], r)
        label = ROLES["service" if r == "ia" and doc["kind"] in ("architecture", "infra") else r][3 if en else 2]
        names.setdefault(color, [])
        if label not in names[color]:
            names[color].append(label)
    names.update({c: [custom[c]] for c in colors if c in custom and c not in names})      # bloc recoloré, nommé en légende
    items = [(c, custom.get(c) or ", ".join(names[c])) for c in ORDER if c in names]
    if "ia" in roles:
        items = [(c, n + (" (✦ = AI model)" if en else " (✦ = modèle IA)") if c == _color(doc["kind"], "ia") and c not in custom else n) for c, n in items]
    lines = {}
    for color, dashed, what in links:
        if color != "noir" or dashed:
            lines.setdefault((color, dashed), []).append(what)
    for (color, dashed), what in lines.items():
        label = custom.get(f"~{color}" if dashed else f">{color}") or custom.get(f"~> {color}") or custom.get(f"> {color}") \
            or (color not in names and custom.get(color)) or ((color, not dashed) not in lines and custom.get(f"~{color}"))
        if not label:
            known = [w for w in dict.fromkeys(what) if w]
            if not known:
                continue
            label = []                # début commun des libellés : « sauvegarde hebdo », « sauvegarde nuit »
            for words in zip(*[w.split() for w in known]):
                if len(set(words)) > 1:
                    break
                label.append(words[0])
            label = " ".join(label) or ("backup" if en else "sauvegarde") * (color == "orange") or ", ".join(known[:2])
        items.append(("ligne", color, dashed, label))
    if len(names) > 3 or any(i[0] == "ligne" for i in items) or custom:
        d.legend(items)


def _color(kind, role):
    return "violet" if kind == "infra" and role in ("service", "ia") else ROLES[role][0]


# ================================================================== graphes (workflow, architecture, infra, cycle)
def _graph(doc):
    kind = doc["kind"]
    opts = [key(o) for o in doc["opts"]]
    flow = "down" if kind == "workflow" else "right"
    if "vertical" in opts:
        flow = "down"
    if "horizontal" in opts:
        flow = "right"
    nodes, links = [dict(n) for n in doc["nodes"]], [dict(l) for l in doc["links"]]
    if not nodes:
        raise SpecError("aucun bloc")
    en = "en" in opts
    if kind == "cycle":                              # point de départ, double cercle de fin
        outgoing = {l["a"] for l in links}
        for n in [n for n in nodes if n["role"] == "initial"][:1]:
            nodes.insert(0, {"id": "·début", "role": "·start", "group": (), "attrs": []})
            links.insert(0, {"a": "·début", "b": n["id"], "dashed": False, "label": None, "attrs": []})
        for n in [n for n in nodes if n["role"] == "termine" and n["id"] not in outgoing]:
            nodes.append({"id": "·fin " + n["id"], "role": "·end", "group": (), "attrs": []})
            links.append({"a": n["id"], "b": "·fin " + n["id"], "dashed": False, "label": None, "attrs": []})
    items = []
    for n in nodes:
        n["badge"] = n.get("badge")
        n["dashed"] = n["role"] == "manque"
        if n["role"] in ("·start", "·end"):
            s = 18 if n["role"] == "·start" else 26
            items.append(layout.Item(n["id"], s, s, "dot", (), n["role"]))
            continue
        n["color"], n["shape"] = _color(kind, n["role"]), ROLES[n["role"]][1]
        for a in n["attrs"]:
            first, _, rest = a.partition(" ")
            if key(a) in ("prevu", "planned"):
                n["dashed"] = n["planned"] = True
            elif key(first) in COLORS and rest:
                n["badge"] = (rest, key(first))
            elif key(first) in COLORS:
                n["color"] = key(first)
            elif key(a) in ("rect", "ellipse", "cylinder", "diamond"):
                n["shape"] = key(a)
            else:
                raise SpecError(f"attribut inconnu « {a} » sur {n['id']} (prévu, une couleur, ou « couleur texte » pour un badge)")
        n["title"] = _wrap(n["title"], 12 if n["shape"] == "diamond" else 24)
        if n["role"] == "ia" and not n["title"].startswith("✦"):
            n["title"] = "✦ " + n["title"]
        w, h = Diagram.size_for(n["title"], n["sub"], n["shape"])
        items.append(layout.Item(n["id"], w, h, n["shape"], n["group"], n["role"], 40 if n["badge"] else 0))
    for i, (target, text) in enumerate(doc["notes"]):   # post-it : bloc relié par une ligne de rappel
        text = "\n".join(_wrap(t, 26) for t in text.split("\n"))
        nid = f"·note{i}"
        nodes.append({"id": nid, "role": "·note", "title": text, "attrs": []})
        items.append(layout.Item(nid, text_width(text, SUBT) + 32, text_height(text, SUBT) + 28, "rect", (), "note"))
        if target:
            links.append({"a": nid, "b": target, "dashed": False, "label": None, "attrs": [], "leader": True})
    lks = []
    for l in links:
        l["label"] = l["label"] and _wrap(l["label"], 20)
        lw = text_width(l["label"], SUBT) if l["label"] else 0
        lks.append(layout.Link(l["a"], l["b"], lw, weight=0.6 if l.get("leader") else 1.0))
    if kind == "cycle" and "horizontal" not in opts:    # plus de cinq états à la suite : illisible en largeur
        layout.find_back([i.id for i in items], layout.flatten(lks, items), ["·début"])
        if len(layout.main_path(items, lks, [i.id for i in items if i.kind == "·end"])) > 6:
            flow = "down"
    ratio = 0.7 if "a4" in opts else 16 / 9 if "diapo" in opts or "slide" in opts else None
    best = None
    for plan in layout.solve(items, lks, flow, ratio, axis=kind in ("workflow", "cycle")):
        drawn = _draw(doc, nodes, links, lks, plan, en)
        if best is None or drawn[1] < best[1]:
            best = drawn
        if best[1] == 0:
            break
    return best[0]


def _draw(doc, nodes, links, lks, plan, en):
    """Dessine un placement ; renvoie (Diagram, gêne) : la gêne compte les libellés mal posés."""
    d = _diagram(doc)
    placed = {}
    for n in nodes:
        cx, cy = plan.center[n["id"]]
        if n["role"] == "·start":
            placed[n["id"]] = d.start(cx, cy)
        elif n["role"] == "·end":
            placed[n["id"]] = d.end(cx, cy)
        elif n["role"] == "·note":
            it = plan.items[n["id"]]
            placed[n["id"]] = d.note(n["title"], cx - it.w / 2, cy - it.h / 2)
        else:
            placed[n["id"]] = b = d.block(n["title"], n["sub"], n["color"], cx, cy, shape=n["shape"], dashed=n["dashed"],
                                          w=plan.width.get(n["id"]))
            if n["badge"]:
                d.badge(b, *n["badge"])
    lines, styles = [], []
    for k, (l, lk) in enumerate(zip(links, lks)):
        pts = plan.points.get(k)
        if not pts:
            continue
        lines.append((k, pts))
    solid = [(n.left, n.top, n.right, getattr(n, "badge_bottom", n.bottom)) for n in placed.values()]
    segs = [(k, s) for k, p in lines for s in zip(p, p[1:])]
    trouble, heads = 0, []
    order = sorted(doc["groups"], key=lambda g: -len(doc["groups"][g]["parents"]))
    for g in order:                                  # nom du cadre : le premier coin libre
        members = [placed[n["id"]] for n in nodes if g in n.get("group", ())]
        inner = [placed[h] for h in order if doc["groups"][h]["parents"][-1:] == (g,) and h in placed]
        if not members:
            continue
        name = doc["groups"][g]["name"]
        x0, y0, x1, y1 = plan.frame[g]
        w, h = text_width(name, SUBT), text_height(name, SUBT)
        spots = {pos: (x0 + 16 if sx < 0 else x1 - 16 - w, y0 + 12 if sy < 0 else y1 + layout.HEAD - layout.PAD - 12 - h)
                 for pos, (sx, sy) in CORNERS.items() if sy < 0 or not any(g in (l["a"], l["b"]) for l in links)}
        pos = next((p for p, (x, y) in spots.items() if not any(_touch(s, (x, y, x + w, y + h)) for _, s in segs)), None)
        trouble += pos is None
        pos = pos or "top-left"
        placed[g] = d.container(name, inner + members, label_pos=pos)
        x, y = spots[pos]
        heads.append((x, y, x + w, y + h))
    borders = []
    for g in order:
        if g in placed:
            c = placed[g]
            borders += [((c.left, c.top), (c.right, c.top)), ((c.left, c.bottom), (c.right, c.bottom)),
                        ((c.left, c.top), (c.left, c.bottom)), ((c.right, c.top), (c.right, c.bottom))]
    labels = []
    loop = {"workflow": ("boucle", "loop"), "cycle": ("retour", "back")}.get(doc["kind"], ("retour", "back"))[1 if en else 0]
    for k, pts in lines:
        l, lk = links[k], lks[k]
        if l.get("leader"):
            a, b = pts[0], pts[-1]
            d._el("line", *a, max(abs(p[0] - a[0]) for p in pts), max(abs(p[1] - a[1]) for p in pts),
                  points=[[round(x - a[0], 2), round(y - a[1], 2)] for x, y in pts], strokeColor=FRAME, strokeStyle="dotted")
            continue
        color, dashed, what = "noir", l["dashed"], l["label"]
        given = [key(a) for a in l["attrs"]]
        if lk.back and doc["kind"] in ("workflow", "cycle") and not given:
            color, dashed, what = "bleu", True, loop
        for a, k0 in zip(l["attrs"], given):
            if k0 in ("prevu", "planned"):
                color, dashed, what = "gris", True, "planned" if en else "prévu"
            elif k0 in LINKS:
                color = k0
            elif k0 in ("pointille", "dashed"):
                dashed = True
            else:
                raise SpecError(f"attribut de lien inconnu « {a} » ({', '.join(LINKS)}, pointillé, prévu)")
        styles.append((color, dashed, what))
        spec = d.arrow(placed[l["a"]], placed[l["b"]], sides=("right", "left"), color=color, dashed=dashed, spread=False,
                       head=not l.get("line"))
        spec["path"] = pts
        if l["label"]:
            text = l["label"]
            w, h = text_width(text, SUBT), text_height(text, SUBT)
            choix = next((n for n in nodes if n["id"] == l["a"]), {}).get("role") == "choix"
            cost, x, y = _label_spot(pts, w, h, solid + heads, labels, segs, borders, k, choix)
            trouble += cost > 20
            labels.append((x, y, x + w, y + h))
            col = LINKS[color] if color != "noir" else SUB
            d.text(text, x, y, SUBT, col, align="left")
    roles = ["erreur" if n["role"] == "fin" and n["color"] == "rouge" else n["role"] for n in nodes if not n["role"].startswith("·")]
    if any(n.get("planned") for n in nodes) and not any(s[2] in ("prévu", "planned") for s in styles):
        styles.append(("gris", True, "planned" if en else "prévu"))
    _legend(d, doc, roles, styles, [n["color"] for n in nodes if not n["role"].startswith("·")])
    return d, trouble


def _touch(seg, box, m=3):
    """Segment horizontal ou vertical contre un rectangle élargi de m."""
    (ax, ay), (bx, by) = seg
    return min(ax, bx) < box[2] + m and max(ax, bx) > box[0] - m and min(ay, by) < box[3] + m and max(ay, by) > box[1] - m


def _label_spot(pts, w, h, solid, labels, segs, borders, k, near):
    """Place d'un libellé à côté de son trait : (gêne, x, y) de la position la moins gênante."""
    best = None
    parts = list(zip(pts, pts[1:]))
    longest = max(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in parts)
    for i, ((ax, ay), (bx, by)) in enumerate(parts):
        size = abs(ax - bx) + abs(ay - by)
        base = (4 * i if near else 0) + 6 * (1 - size / longest)
        if ay == by:
            lo, hi = min(ax, bx), max(ax, bx)
            tip = 22 if i == len(parts) - 1 else 0     # laisser la pointe de flèche dégagée
            if tip and bx > ax:
                hi -= tip
            elif tip:
                lo += tip
            mid, n = (lo + hi - w) / 2, max(0, int((hi - lo - w - 8) / 16))
            spots = [(base + 8 * (hi - lo < w) + 0.12 * abs(j) + side, mid + 8 * j, y) for j in range(-n, n + 1)
                     for side, y in ((0, ay - h - 6), (1.5, ay + 8))]
            cuts = [lo, *sorted(c[0] for c, e in borders if c[0] == e[0] and lo < c[0] < hi and c[1] < ay < e[1]), hi]
            spots += [(base + side - 0.1, (a + b - w) / 2, y) for a, b in zip(cuts, cuts[1:]) if b - a > w + 12
                      for side, y in ((0, ay - h - 6), (1.5, ay + 8))]     # centré entre deux bords de cadre
        else:
            lo, hi = min(ay, by), max(ay, by)
            if i == len(parts) - 1 and hi - lo > 50:      # au-dessus de la pointe
                lo, hi = (lo, hi - 18) if by > ay else (lo + 18, hi)
            mid, n = (lo + hi - h) / 2, max(0, int((hi - lo - h - 4) / 16))
            spots = [(base + 0.12 * abs(j) + side, x, mid + 8 * j) for j in range(-n, n + 1)
                     for side, x in ((0, ax + 15), (0.7, ax - w - 15))]
            cuts = [lo, *sorted(c[1] for c, e in borders if c[1] == e[1] and lo < c[1] < hi and c[0] < ax < e[0]), hi]
            spots += [(base + side - 0.1, x, (a + b - h) / 2) for a, b in zip(cuts, cuts[1:]) if b - a > h + 12
                      for side, x in ((0, ax + 15), (0.7, ax - w - 15))]
        for cost, x, y in spots:
            box = (x, y, x + w, y + h)
            for s in solid:
                if x < s[2] + 5 and x + w > s[0] - 5 and y < s[3] + 3 and y + h > s[1] - 3:
                    cost += 100
            for s in labels:
                if x < s[2] + 6 and x + w > s[0] - 6 and y < s[3] + 2 and y + h > s[1] - 2:
                    cost += 100
            for j, s in segs:
                if _touch(s, box, 2 if j == k else 8):
                    cost += 60
            for s in borders:
                if _touch(s, box, 3):
                    cost += 25
                elif _touch(s, box, 9):                  # collé au bord d'un cadre
                    cost += 2
            if best is None or cost < best[0]:
                best = (cost, x, y)
    return best


# ================================================================== séquence
def _sequence(doc):
    d = _diagram(doc)
    names = [n["id"] for n in doc["nodes"]]
    if len(names) < 2:
        raise SpecError("une séquence demande au moins deux participants")
    idx = {n: i for i, n in enumerate(names)}
    rows, y, open_, frames = [], 214, [], []
    for b in doc["body"]:                            # hauteur de chaque message
        if b[0] == "open":
            y += 18
            open_.append({"kind": b[1], "cond": b[2], "y1": y, "who": set(), "seps": []})
            y += 26
        elif b[0] == "else" and open_:
            open_[-1]["seps"].append((y + 20, b[1]))
            y += 46
        elif b[0] == "close" and open_:
            f = open_.pop()
            y += 18
            f["y2"] = y
            y += 8
            frames.append(f)
            if open_:
                open_[-1]["who"] |= f["who"]
        elif b[0] == "link":
            l = b[1]
            lines = (l["label"] or "").count("\\n") + 1
            y += 56 + 20 * (lines - 1)
            rows.append((l, y))
            if l["a"] == l["b"]:
                y += 24
            for f in open_[-1:]:
                f["who"] |= {idx[l["a"]], idx[l["b"]]}
    gap = [0] * (len(names) + 1)                     # gap[i] : écart minimal entre les lignes de vie i-1 et i
    for l, _ in rows:
        a, b = sorted((idx[l["a"]], idx[l["b"]]))
        w = text_width((l["label"] or "").replace("\\n", "\n"), SUBT)
        gap[min(a + 1, len(names))] = max(gap[min(a + 1, len(names))], w + (78 if l["a"] == l["b"] else 58))
    for f in frames:
        i = min(f["who"], default=0)
        f["w"] = text_width(f["kind"], SMALL) + (text_width(f"[{f['cond']}]", SMALL) + 12 if f["cond"] else 0) + 36
        gap[i] = max(gap[i], f["w"] + 34)
    box = max([Diagram.size_for(n["title"])[0] for n in doc["nodes"] if n["role"] != "acteur"], default=160)
    half = [30 if n["role"] == "acteur" else box / 2 for n in doc["nodes"]]
    xs = [0]
    for i in range(1, len(names)):
        xs.append(xs[-1] + max(gap[i], half[i - 1] + half[i] + 48))
    people = []
    for n, x in zip(doc["nodes"], xs):
        if n["role"] == "acteur":
            people.append(d.actor(n["title"], x, 120))
        else:
            color = {"donnees": "violet", "stockage": "violet", "debut": "gris", "service": "blanc", "externe": "blanc"}.get(n["role"], "blanc")
            people.append(d.block(n["title"], None, color, x, 156, w=box))
            n["color"] = color
    bottom = y + 40
    d.lifelines(people, bottom)
    bars = _activations([(idx[l["a"]], idx[l["b"]], l["dashed"], yy) for l, yy in rows], [n["role"] for n in doc["nodes"]],
                        [y for f in frames if f["seps"] for y in [sy for sy, _ in f["seps"]] + [f["y2"]]])
    for i, y1, y2 in bars:
        d.activation(people[i], y1 - 14, y2 + 14)

    def edge(i, yy):
        return 7 if any(j == i and y1 <= yy <= y2 for j, y1, y2 in bars) else 0
    for f in frames:
        if f["who"]:
            i, j = min(f["who"]), max(f["who"])
            f["node"] = d.frame(f["kind"], f["cond"], people[i], people[j], f["y1"], f["y2"])
            for sy, cond in f["seps"]:
                d.separator(f["node"].left, sy, f["node"].w)
                if cond:
                    d.text(f"[{cond}]", f["node"].left + 12, sy + 6, SMALL, SUB, align="left")
    for l, yy in rows:
        a, b = idx[l["a"]], idx[l["b"]]
        label = (l["label"] or "").replace("\\n", "\n")
        col = SUB if l["dashed"] else INK
        if a == b:
            x = xs[a] + edge(a, yy)
            s = d.arrow((x, yy), (x, yy + 24), dashed=l["dashed"], spread=False)
            s["path"] = [(x, yy), (x + 34, yy), (x + 34, yy + 24), (x + 2, yy + 24)]
            d.text(label, x + 42, yy + 2, SUBT, col, align="left")
            continue
        s = 1 if b > a else -1
        x1, x2 = xs[a] + s * edge(a, yy), xs[b] - s * edge(b, yy)
        d.arrow((x1, yy), (x2, yy), dashed=l["dashed"], spread=False)
        if label:
            d.text(label, min(x1, x2) + 16, yy - 6 - text_height(label, SUBT), SUBT, col, align="left")
    en = d.lang == "en"
    items, seen = [], set()
    for n in doc["nodes"]:
        c = n.get("color")
        if c and c not in seen:
            seen.add(c)
            fr = {"blanc": "composant", "violet": "stockage", "gris": "déclencheur"}[c]
            items.append((c, {"composant": "component", "stockage": "storage", "déclencheur": "trigger"}[fr] if en else fr))
    if any(l["dashed"] for l, _ in rows):
        items += [("ligne", "noir", False, "call" if en else "appel"), ("ligne", "noir", True, "reply" if en else "réponse")]
    if len(items) > 1:
        d.legend(items)
    return d


def _activations(msgs, roles, breaks=()):
    """Barres d'activation : du premier appel reçu au dernier échange qui en découle, s'il y a au moins
    deux messages envoyés. `breaks` : hauteurs (branche d'un alt) qu'une barre ne franchit pas."""
    bars = []
    for p, role in enumerate(roles):
        if role in ("acteur", "stockage", "donnees"):
            continue
        mine = [m for m in msgs if p in m[:2]]
        start, sent = None, 0
        for i, (a, b, reply, y) in enumerate(mine):
            if start is None and b == p and a != p and not reply:
                start, sent = y, 0
            if start is None:
                continue
            sent += a == p
            after = mine[i + 1] if i + 1 < len(mine) else None
            if not after or after[1] == p and after[0] != p and (not after[2] or b == p and reply) \
                    or b == p and reply and after[0] != p or any(y < k < after[3] for k in breaks):
                if sent > 1:
                    bars.append((p, start, y))
                start = None
    return bars


# ================================================================== structure
def _structure(doc):
    d = _diagram(doc)
    rows = [b for b in doc["body"] if b[0] == "zone"]
    if not rows:
        raise SpecError("aucune zone")
    cycle = ["gris", "bleu", "violet", "jaune", "vert", "rouge"]
    colors, parsed = {}, []
    for b in doc["body"]:
        if b[0] == "zone":
            _, color, name, items = b
            color = color or colors.get(name) or cycle[len(colors) % len(cycle)]
            colors.setdefault(name, color)
            leaves = []
            for it in items:
                m = re.match(r"(.*?)\s*\((\d{2,3}) ?px\)$", it)
                leaves.append((m.group(1), int(m.group(2))) if m else it)
            parsed.append(("zone", name, color, leaves))
        else:
            parsed.append(b)
    texts = [i[0] if isinstance(i, tuple) else i for b in parsed if b[0] == "zone" for i in b[3]]
    width = max([360] + [text_width(t, SUBT, MONO) + 88 for t in texts] + [text_width(b[1], TITLE) + 88 for b in parsed if b[0] == "zone"])
    x, top, y, open_ = 0, 80, 80, []
    first = True
    for b in parsed:
        if b[0] == "colonne":
            if not first:
                x += width + 168
            y = top
            d.text(b[1], x, y, 24)
            y += 50
        elif b[0] == "open":
            open_.append((b[2], []))
            y += 44
        elif b[0] == "zone":
            z = d.zone(b[1], b[2], b[3], x, y, w=width)
            for o in open_:
                o[1].append(z)
            y = z.bottom + 18
        elif b[0] == "close":
            name, zones = open_.pop()
            if zones:
                c = d.container(name, zones, pad=24, mono=True)
                for o in open_:
                    o[1].append(c)
                y = c.bottom + 32
        elif b[0] == "texte":
            d.text(b[1], x, y - 14, SMALL, FRAME, mono=True)
            y += 24
        first = False
    return d


# ================================================================== matrice
def _matrix(doc):
    d = _diagram(doc)
    en = d.lang == "en"
    rows = [b for b in doc["body"] if b[0] == "row"]
    if not rows:
        raise SpecError("aucune ligne : « statut Nom = actuel | détail > cible | détail »")
    gone = "Removed" if en else "Retiré"
    same = "Unchanged" if en else "Inchangé"
    cells = [(st, name, cur, tgt or ((gone, None) if st == "retire" else (same, None))) for _, st, name, cur, tgt in rows]
    w = max(Diagram.size_for(*c)[0] for _, _, a, b in cells for c in (a, b))
    lab = max(text_width(n, TITLE) for _, n, _, _ in cells)
    xa = lab + 56 + w / 2
    xb = xa + w + 130
    heads = doc["cols"] or (["Today", "Target"] if en else ["Aujourd'hui", "Cible"])
    d.text(heads[0], xa, 130, TITLE)
    d.text(heads[1], xb, 130, TITLE)
    for i, (st, name, cur, tgt) in enumerate(cells):
        cy, color = 220 + i * 112, STATUS[st][0]
        d.text(name, 0, cy - 12.5, TITLE, align="left")
        a = d.block(*cur, "gris", xa, cy, w=w, h=76)
        b = d.block(*tgt, color, xb, cy, w=w, h=76, dashed=st == "retire")
        d.arrow(a, b, color="gris", dashed=st == "retire")
    used = [s for s in STATUS if any(c[0] == s for c in cells)]
    d.legend([("gris", heads[0].lower())] + [(STATUS[s][0], STATUS[s][2 if en else 1] + (" (dashed)" if en else " (pointillés)") * (s == "retire"))
                                             for s in used])
    return d


def build(text) -> Diagram:
    doc = parse(text)
    return {"sequence": _sequence, "structure": _structure, "matrice": _matrix}.get(doc["kind"], _graph)(doc)
