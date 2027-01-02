"""
Description texte d'un schéma → dessin complet. Claude écrit le contenu et le plan (qui est à côté de
qui), ce module fait le reste : couleurs et formes de la charte, tailles, écarts et tracé des liens
(layout.py), libellés, légende, cartouche.

    workflow Alertes : cycle de vérification
    début alarme = Alarme | toutes les 10 min
    choix pause = En pause ?
    étape recup = Récupération | page de recherche
    fin fini = Terminé
    alarme > pause
    pause > fini : oui
    pause > recup : non
    recup > alarme : suivante
    plan {
    alarme  .
    pause   fini
    recup   .
    }

Syntaxe complète : SKILL.md. Bibliothèque standard uniquement.
"""
from __future__ import annotations

import re
import unicodedata

import layout
from kit import COLORS, CORNERS, FRAME, INK, LINKS, MONO, SMALL, SUB, SUBT, SUPPORTS, TITLE, ZONES, Diagram, text_height, text_width, themed

MIN_W = 120                   # largeur minimale d'un bloc : proche du texte même quand il est court (kit : 160)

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
ATTRS = {*COLORS, *LINKS, "prevu", "planned", "pointille", "dashed", "rect", "ellipse", "cylinder", "diamond"}
OPTIONS = {"en", "fr", "classique", "croquis", "sans titre", "sans date", "sans legende", "par zone", *SUPPORTS}      # et « date … » ; fr, croquis : par défaut
PLAIN = {"note", "legende", "legend", "sous-titre", "subtitle"}      # lignes sans attribut
NO_BLOCK = {"structure": "une structure n'a ni bloc ni lien : « cadre Nom { », « zone couleur Nom = feuille ; … », « colonne Titre », « texte … »",
            "matrice": "une matrice n'a ni bloc ni lien : « gardé / modifié / nouveau / retiré Nom = actuel | détail > cible | détail »"}
ORDER = ["gris", "bleu", "jaune", "violet", "blanc", "vert", "rouge"]
TINT = ("#f8f9fa", "#ffffff")       # fond des cadres, selon le niveau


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
    """Sépare « … {attr, attr} » : (ligne sans attributs, [attributs]). Un attribut connu se lit où qu'il soit ; avant la fin
    de la ligne, d'autres accolades sont du texte (« GET /stations/{id} | lecture »)."""
    out = []

    def known(a):
        return key(a.split()[0] if a.split() else "") in ATTRS

    def take(m):
        group, start = re.sub(r"\}\s*\{", ", ", m[1]).split(","), len(out)
        if m.end() < len(line) and not known(group[0]):
            return m[0]
        for a in group:
            if len(out) > start and not known(a):      # virgule dans le texte d'un badge
                out[-1] += "," + a.rstrip()
            elif a.strip():
                out.append(a.strip())
        return ""

    return re.sub(r"\s*\{([^{}]+(?:\}\s*\{[^{}]+)*)\}(?=[\s|]|$)", take, line), out


def _options(attrs):
    """Options de la première ligne."""
    out = []
    for o in filter(None, (o.strip() for a in attrs for o in a.split(","))):
        if out and key(out[-1]).startswith("date ") and re.fullmatch(r"\d{4}", o):      # « date Dec 3, 2026 »
            out[-1] += ", " + o
        elif key(o) in OPTIONS or key(o).startswith("date "):
            out.append(o)
        else:
            raise SpecError(f"première ligne : option inconnue « {o} » (possibles : en, classique, sans titre, sans date, sans légende, par zone, date …, {', '.join(SUPPORTS)})")
    if len({*map(key, out)} & {*SUPPORTS}) > 1:
        raise SpecError("première ligne : un seul support par schéma, donc un PNG pour chacun")
    return out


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
    doc = {"kind": kind, "title": title.strip(), "opts": _options(opts), "sub": None, "nodes": [], "groups": {}, "links": [], "notes": [],
           "legend": {}, "body": [], "cols": None, "plan": [], "palette": {}, "zones": {}}
    ids, stack = {}, []

    def fail(n, msg):
        raise SpecError(f"ligne {n} : {msg}")

    for n, line in lines[1:]:
        if stack[-1:] == ["plan"] and line != "}":
            doc["plan"].append(line.split())
            continue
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
            if word == "plan" and kind in GRAPHS:
                stack.append("plan")
                continue
            if word != "cadre" or kind in ("sequence", "matrice"):
                fail(n, {"sequence": "dans une séquence, un bloc ouvrant s'écrit « loop condition { », « opt … { » ou « alt … { »",
                         "matrice": "une matrice n'a pas de cadre"}.get(kind, "un bloc ouvrant s'écrit « cadre Nom { »"))
            if any(key(a.split()[0]) in ATTRS for a in _attrs(rest)[1]):
                fail(n, "un cadre n'a pas d'attribut ; pour colorer les cadres : {par zone} sur la première ligne")
            gid, eq, name = rest.partition("=")
            gid, name = (gid.strip(), name.strip()) if eq else (rest.strip(), rest.strip())
            if gid in ids:
                fail(n, f"identifiant « {gid} » déjà pris")
            doc["groups"][gid] = {"name": name, "parents": tuple(stack)}
            ids[gid] = "cadre"
            stack.append(gid)
            doc["body"].append(("open", "cadre", name))
            continue
        word, _, rest = line.partition(" ")
        if key(word) == "palette" and not re.search(">| -- ", line):      # sinon : un lien depuis un bloc « palette »
            for item in re.sub(r"\s*=\s*", "=", rest).split():
                name, _, code = item.partition("=")
                if key(name) in doc["palette"]:
                    fail(n, f"« {name} » déjà dans la palette")
                doc["palette"][key(name)] = code
            try:
                themed(doc["palette"])
            except ValueError as e:
                fail(n, e)
            continue
        line, attrs = _attrs(line)
        word, _, rest = line.partition(" ")
        w = key(word)
        if attrs and (kind not in GRAPHS or w in PLAIN):
            fail(n, f"« {{{', '.join(attrs)}}} » sans effet ici : à retirer, ou à écrire dans le texte")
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
        words = left.split()
        w = key(words[0]) if words else ""
        if eq and (">" not in left or w in ("legende", "legend", "note")):
            if w == "sous-titre" or w == "subtitle":
                doc["sub"] = right.strip()
                continue
            if w == "colonnes" or w == "columns":
                doc["cols"] = [c.strip() for c in right.split(">")]
                if kind != "matrice" or len(doc["cols"]) != 2:
                    fail(n, "« colonnes = Avant > Après » : deux noms, dans une matrice seulement")
                continue
            if w == "legende" or w == "legend":
                if kind == "structure":
                    fail(n, "une structure n'a pas de légende : le nom de chaque zone est écrit dessus")
                if "sans legende" in map(key, doc["opts"]):
                    fail(n, "« légende … » sans effet avec {sans légende} : retirer l'une ou l'autre")
                doc["legend"][" ".join(words[1:])] = right.strip()
                continue
            if w == "note":
                nid, _, target = (x.strip() for x in left.strip()[len(words[0]):].partition(">"))
                if not nid or nid in ids:
                    fail(n, "un post-it s'écrit « note id = texte » ou « note id > bloc = texte », avec un id libre")
                if target and kind in ("structure", "matrice"):
                    fail(n, "ici, un post-it s'écrit « note id = texte » : il se place sous le schéma")
                ids[nid] = "note"
                doc["notes"].append((nid, target or None, right.strip().replace("\\n", "\n")))
                doc["body"].append(("note", *doc["notes"][-1][1:]))
                continue
            if kind in ("structure", "matrice"):
                fail(n, NO_BLOCK[kind])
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
        if kind in ("structure", "matrice"):
            fail(n, NO_BLOCK[kind])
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
    for _, target, _ in doc["notes"]:
        if target is not None and target not in ids:
            raise SpecError(f"note : « {target} » n'est pas déclaré")
    if "par zone" in map(key, doc["opts"]):
        zones = [g for g, v in doc["groups"].items() if not v["parents"]]
        if kind not in ("architecture", "infra") or not 1 <= len(zones) <= len(ZONES):
            raise SpecError(f"{{par zone}} : dans une architecture ou une infra, avec 1 à {len(ZONES)} cadres de premier niveau")
        if doc["palette"]:
            raise SpecError("{par zone} a ses propres couleurs : retirer l'option ou la ligne « palette »")
        doc["zones"] = {g: i for i, g in enumerate(zones)}
    return doc


def _notes(d, notes, x, y, right=False):
    """Post-it sans place dans le dessin : côte à côte dessous, à partir de x (ou jusqu'à x)."""
    ws = [text_width(t, SUBT) + 32 for t in notes]
    x -= (sum(ws) + 24 * (len(ws) - 1)) * right
    for t, w in zip(notes, ws):
        d.note(t, x, y)
        x += w + 24


def _names(doc, items):
    """Légende d'une séquence ou d'une matrice : [(clé, élément)], avec les noms donnés par la description."""
    custom = {key(k): v for k, v in doc["legend"].items()}
    lost = [k for k in custom if k not in [c for c, _ in items]]
    if lost:
        raise SpecError(f"légende : rien en « {lost[0]} » ici (possible : {', '.join(c for c, _ in items)})")
    return [(*i[:-1], custom.get(c, i[-1])) for c, i in items]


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
    lines = " ".join(words[:cut]), " ".join(words[cut:])                       # « a · b » coupé : le point disparaît
    return "\n".join(line.strip("· ") for line in lines).replace("\u00a0", " ")


def _diagram(doc):
    o = [key(a) for a in doc["opts"]]
    date = next((a[5:] for a in doc["opts"] if key(a).startswith("date ")), None)
    return Diagram(doc["title"], lang="en" if "en" in o else "fr", subtitle=doc["sub"],
                   style="classique" if "classique" in o else "croquis", header="sans titre" not in o,
                   date=False if "sans date" in o else date, support=next((s for s in SUPPORTS if s in o), None),
                   palette=doc["palette"])


def _legend(d, doc, roles, links, colors, planned):
    """Légende déduite des rôles et des traits utilisés, dès 4 couleurs ou un trait à expliquer."""
    en = d.lang == "en"
    names, custom = {}, {key(k): v for k, v in doc["legend"].items()}
    for r, color in zip(roles, colors):
        if color != _color(doc["kind"], r):          # bloc recoloré : seul un nom donné en légende a un sens
            continue
        label = ROLES["service" if r == "ia" and doc["kind"] in ("architecture", "infra") else r][3 if en else 2]
        names.setdefault(color, [])
        if label not in names[color]:
            names[color].append(label)
    names.update({c: [custom[c]] for c in colors if c in custom and c not in names})      # bloc recoloré, nommé en légende
    items = [(c, custom.get(c) or ", ".join(names[c])) for c in ORDER if c in names]
    if "ia" in roles:
        items = [(c, n + (" (✦ = AI model)" if en else " (✦ = modèle IA)") if c == _color(doc["kind"], "ia") and c not in custom else n) for c, n in items]
    if planned:                                      # case en pointillés, comme le bloc : pas un trait
        items.append((planned, custom.get("~gris") or ("planned" if en else "prévu"), True))
    lines = {}
    for color, dashed, what in links:
        if color != "noir" or dashed or ">noir" in custom:
            lines.setdefault((color, dashed), []).append(what)
    for (color, dashed), what in lines.items():
        label = custom.get(f"~{color}" if dashed else f">{color}") or custom.get(f"~> {color}") or custom.get(f"> {color}") \
            or (color not in names and custom.get(color)) or ((color, not dashed) not in lines and custom.get(f"~{color}"))
        if not label:
            known = [w.replace("\n", " ") for w in dict.fromkeys(what) if w]
            if not known:
                continue
            label = []                # début commun des libellés : « sauvegarde hebdo », « sauvegarde nuit »
            for words in zip(*[w.split() for w in known]):
                if len(set(words)) > 1:
                    break
                label.append(words[0])
            label = " ".join(label) or ("backup" if en else "sauvegarde") * (color == "orange") or ", ".join(known[:2])
        items.append(("ligne", color, dashed, label))
    if len(names) > 3 or planned or lines and any(i[0] == "ligne" for i in items) or custom:
        d.legend(items)


def _color(kind, role):
    return "violet" if kind == "infra" and role in ("service", "ia") else ROLES[role][0]


# ================================================================== graphes (workflow, architecture, infra, cycle)
def _dots(kind, nodes, links, plan):
    """Cycle de vie : point de départ avant l'état initial, double cercle après chaque état final, dans le
    prolongement de la flèche voisine. Agrandit le plan si la case manque."""
    if kind != "cycle":
        return
    outgoing = {l["a"] for l in links}
    ends = [("·début", n["id"], "·start") for n in nodes if n["role"] == "initial"][:1] + \
           [("·fin " + n["id"], n["id"], "·end") for n in nodes if n["role"] == "termine" and n["id"] not in outgoing]
    for dot, nid, role in ends:
        at = [(c, r) for r, row in enumerate(plan) for c, x in enumerate(row) if x == nid]
        if not at:
            continue                                 # état absent du plan : signalé par read_plan
        near = next((l["b"] if role == "·start" else l["a"] for l in links if nid == l["a" if role == "·start" else "b"]), None)
        o = [(c, r) for r, row in enumerate(plan) for c, x in enumerate(row) if x == near] or [(at[0][0], at[0][1] + 1)]
        dx, dy = at[0][0] - o[0][0], at[0][1] - o[0][1]
        ways = sorted([(1, 0), (-1, 0), (0, 1), (0, -1)], key=lambda w: -(w[0] * dx + w[1] * dy) / (abs(dx) + abs(dy) or 1))
        spots = [((at[-1] if wx + wy > 0 else at[0]), wx, wy) for wx, wy in ways]
        spots = [(c + wx, r + wy, wx, wy) for (c, r), wx, wy in spots]
        c, r, wx, wy = next((p for p in spots if not (0 <= p[1] < len(plan) and 0 <= p[0] < len(plan[0])) or plan[p[1]][p[0]] == "."),
                            spots[0])
        if not (0 <= r < len(plan)) or wy and plan[r][c] != ".":                # rangée ajoutée ; un bloc étendu le reste
            r = max(r, 0) + (wy < 0 <= r)
            around = zip(plan[r - 1], plan[r]) if 0 < r < len(plan) else ()
            plan.insert(r, [a if a == b else "." for a, b in around] or ["."] * len(plan[0]))
        elif not (0 <= c < len(plan[0])) or wx and plan[r][c] != ".":
            c = max(c, 0) + (wx < 0 <= c)
            for row in plan:
                row.insert(c, row[c] if 0 < c < len(row) and row[c - 1] == row[c] else ".")
        plan[r][c] = dot
        for x, y in at:                              # bloc étendu : point au milieu de son côté
            x, y = (c, y) if wx else (x, r)
            if all(plan[v][u] in (".", dot) for u, v in ([(c, v) for v in range(min(r, y), max(r, y) + 1)] if wx else
                                                         [(u, r) for u in range(min(c, x), max(c, x) + 1)])):
                plan[y][x] = dot
        nodes.append({"id": dot, "role": role, "group": (), "attrs": []})
        a, b = (dot, nid) if role == "·start" else (nid, dot)
        links.append({"a": a, "b": b, "dashed": False, "label": None, "attrs": []})


def _graph(doc):
    kind = doc["kind"]
    nodes, links = [dict(n) for n in doc["nodes"]], [dict(l) for l in doc["links"]]
    if not nodes:
        raise SpecError("aucun bloc")
    if not doc["plan"]:
        raise SpecError("plan manquant : ajouter « plan { » suivi d'une ligne de cases par rangée (ids des blocs, « . » = case vide)")
    wide = max(len(r) for r in doc["plan"])
    plan = [r + ["."] * (wide - len(r)) for r in doc["plan"]]
    _dots(kind, nodes, links, plan)
    items = []
    for n in nodes:
        n["badge"], n["dashed"] = None, n["role"] == "manque"
        if n["role"] in ("·start", "·end"):
            s = 18 if n["role"] == "·start" else 26
            items.append(layout.Item(n["id"], s, s, "dot", (), n["role"]))
            continue
        n["color"], n["shape"] = _color(kind, n["role"]), ROLES[n["role"]][1]
        if doc["zones"] and n["color"] not in ("blanc", "rouge"):      # externe et manque gardent leur sens ; hors cadre : neutre
            n["color"] = f"·{'données' if n['shape'] == 'cylinder' else 'blocs'} {doc['zones'][n['group'][0]]}" if n["group"] else "gris"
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
        n["sub"] = n["sub"] and _wrap(n["sub"], 34)
        if n["role"] == "ia" and not n["title"].startswith("✦"):
            n["title"] = "✦ " + n["title"]
        w, h = Diagram.size_for(n["title"], n["sub"], n["shape"], MIN_W)
        items.append(layout.Item(n["id"], w, h, n["shape"], n["group"], n["role"], 36 if n["badge"] else 0))
    for shapes, near in ((("rect", "cylinder"), 40), (("diamond",), 72), (("ellipse",), 56)):      # 40 px de texte
        layout.even_widths([i for i in items if i.shape in shapes], near)
    for nid, target, text in doc["notes"]:           # post-it : bloc relié par une ligne de rappel
        text = "\n".join(_wrap(t, 26) for t in text.split("\n"))
        nodes.append({"id": nid, "role": "·note", "title": text, "attrs": []})
        items.append(layout.Item(nid, text_width(text, SUBT) + 32, text_height(text, SUBT) + 28, "rect", (), "note"))
        if target:
            links.append({"a": nid, "b": target, "dashed": False, "label": None, "attrs": [], "leader": True, "line": True})
    lks = []
    for l in links:
        l["label"] = l["label"] and _wrap(l["label"], 20)
        lw, lh = (text_width(l["label"], SUBT), text_height(l["label"], SUBT)) if l["label"] else (0, 0)
        l["narrow"] = l["label"] and _wrap(l["label"].replace("\n", " "), 11)
        style = ("rappel", len(lks)) if l.get("leader") else (l["dashed"], bool(l.get("line")), *(key(a) for a in l["attrs"]))
        lks.append(layout.Link(l["a"], l["b"], lw, lh, style,
                               l["label"] and (text_width(l["narrow"], SUBT), text_height(l["narrow"], SUBT)), l["label"]))
    layout.find_back([i.id for i in items], [k for l, k in zip(links, lks) if not l.get("leader")],
                     [i.id for i in items if i.kind in ("debut", "initial", "·start")])
    if kind not in ("workflow", "cycle"):
        for l in lks:
            l.back = False
    names = {g: v["name"] for g, v in doc["groups"].items()}
    try:
        placed = layout.Plan(items, lks, plan, names, {g: text_width(n, SUBT) + 34 for g, n in names.items()})
    except layout.PlanError as e:
        raise SpecError(str(e)) from None
    return _draw(doc, nodes, links, lks, placed)


def _style(kind, l, back, en):
    """Couleur, pointillés et nom en légende d'un lien."""
    color, dashed, what = "noir", l["dashed"], l["label"]
    given = [key(a) for a in l["attrs"]]
    if back and not given:
        color, dashed, what = "bleu", True, {"workflow": ("boucle", "loop")}.get(kind, ("retour", "back"))[1 if en else 0]
    for a, k in zip(l["attrs"], given):
        if k in ("prevu", "planned"):
            color, dashed, what = "gris", True, "planned" if en else "prévu"
        elif k in LINKS:
            color = k
        elif k in ("pointille", "dashed"):
            dashed = True
        else:
            raise SpecError(f"attribut de lien inconnu « {a} » ({', '.join(LINKS)}, pointillé, prévu)")
    return color, dashed, what


def _draw(doc, nodes, links, lks, plan):
    d = _diagram(doc)
    d.colors = {**d.colors, **{f"·{what} {i}": ZONES[i][j] for i in doc["zones"].values() for j, what in ((1, "blocs"), (2, "données"))}}
    en = d.lang == "en"
    lines = [(k, *plan.own(k)) for k in range(len(links)) if k in plan.points]
    segs = [(k, s) for k, p, *_ in lines for s in zip(p, p[1:])]
    placed, heads, borders = {}, [], []
    order = sorted(plan.groups, key=lambda g: len(plan.groups[g][1]))
    for g in order:                                  # cadres d'abord : ils passent sous les blocs
        x0, y0, x1, y1 = plan.frame[g]
        name, w, h = doc["groups"][g]["name"], text_width(doc["groups"][g]["name"], SUBT), text_height("x", SUBT)
        spots = {pos: (x0 + 16 if sx < 0 else x1 - 16 - w, y0 + 12) for pos, (sx, sy) in CORNERS.items() if sy < 0}
        pos = next((p for p, (x, y) in spots.items() if not any(_touch(s, (x, y, x + w, y + h)) for _, s in segs)), "top-left")
        parents = doc["groups"][g]["parents"]
        look = {"fill": TINT[len(parents) % 2]}
        if doc["zones"]:                             # nom en noir : illisible dans la couleur du bord, en jaune surtout
            fill, edge = ZONES[doc["zones"][(*parents, g)[0]]][0]
            look = {"fill": look["fill"] if parents else fill, "color": edge, "label_color": INK}
        placed[g] = d.container(name, box=(x0, y0, x1 - x0, y1 - y0), label_pos=pos, **look)
        heads.append((*spots[pos], spots[pos][0] + w, spots[pos][1] + h))
        borders += [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
    solid = []
    for n in nodes:
        (cx, cy), (w, h) = plan.center[n["id"]], plan.size[n["id"]]
        if n["role"] in ("·start", "·end"):
            b = (d.start if n["role"] == "·start" else d.end)(cx, cy)
        elif n["role"] == "·note":
            b = d.note(n["title"], cx - w / 2, cy - h / 2, w=w)
        else:
            b = d.block(n["title"], n["sub"], n["color"], cx, cy, shape=n["shape"], dashed=n["dashed"], w=w, h=h, min_w=0)
            if n["badge"]:
                d.badge(b, *n["badge"], gap=10)
        placed[n["id"]] = b
        solid.append((b.left, b.top, b.right, getattr(b, "badge_bottom", b.bottom)))
    labels, styles = [], []
    for k, pts, cut_a, cut_b in lines:
        l = links[k]
        if l.get("leader"):
            a = pts[0]
            d._el("line", *a, max(abs(p[0] - a[0]) for p in pts), max(abs(p[1] - a[1]) for p in pts),
                  points=[[round(x - a[0], 2), round(y - a[1], 2)] for x, y in pts], strokeColor=FRAME, strokeStyle="dotted")
            continue
        color, dashed, what = _style(doc["kind"], l, lks[k].back, en)
        styles.append((color, dashed, what))
        spec = d.arrow(pts[0] if cut_a else placed[l["a"]], pts[-1] if cut_b else placed[l["b"]], sides=("right", "left"),
                       color=color, dashed=dashed, spread=False, head=not l.get("line") and not cut_b)
        spec["path"] = pts
        if l["label"] and not cut_a:                 # départ commun : libellé déjà écrit sur le tronc
            text = l["narrow"] if lks[k].upright else l["label"]
            w, h = text_width(text, SUBT), text_height(text, SUBT)
            near = plan.items.get(l["a"]) is not None and plan.items[l["a"]].shape == "diamond"
            _, x, y = _label_spot(pts, w, h, solid + heads, labels, segs, borders, k, near)
            labels.append((x, y, x + w, y + h))
            d.text(text, x, y, SUBT, d.links[color] if color != "noir" else SUB, align="left")
    real = [n for n in nodes if not n["role"].startswith("·")]
    roles = ["erreur" if n["role"] == "fin" and n["color"] == "rouge" else n["role"] for n in real]
    planned = next((n["color"] for n in real if n.get("planned") and not n["badge"]), None)
    if doc["zones"]:                                 # la couleur dit la zone, nommée sur son cadre : pas de rôle en légende
        roles = []
    _legend(d, doc, roles, styles, [n["color"] for n in real], not any(s[:2] == ("gris", True) for s in styles) and planned)
    return d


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
        flat = ay == by
        lo, hi = sorted((ax, bx) if flat else (ay, by))
        base = (4 * i if near else 0) + 6 * (1 - (hi - lo) / longest)
        forward, size, line = bx + by > ax + ay, w if flat else h, ay if flat else ax
        if i == len(parts) - 1 and flat:             # laisser la pointe de flèche dégagée
            lo, hi = (lo, hi - 22) if forward else (lo + 22, hi)
        axis = 0 if flat else 1
        cuts = [lo, *sorted(c[axis] for c, e in borders if c[axis] == e[axis] and lo < c[axis] < hi and c[1 - axis] < line < e[1 - axis]), hi]
        best_at = max((q - p, (p + q - size) / 2) for p, q in zip(cuts, cuts[1:]))[1]      # au milieu, hors des bords de cadre
        if near and hi - lo > size + 100:            # sortie d'une décision : lisible depuis le losange
            best_at = lo + 30 if forward else hi - 30 - size
        spots = [(base + 8 * (flat and hi - lo < w) + 0.015 * abs(at - best_at) + side, *((at, to) if flat else (to, at)))
                 for at in [best_at, *(lo + 4 + 8 * j for j in range(int((hi - lo - size - 8) / 8) + 1))]
                 for side, to in (((0, line - h - 6), (1.5, line + 8)) if flat else ((0, line + 15), (0.7, line - w - 15)))]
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
    rows, y, open_, frames, memos = [], 214, [], [], []
    gap = [0] * (len(names) + 1)                     # gap[i] : écart minimal entre les lignes de vie i-1 et i
    for b in doc["body"]:                            # hauteur de chaque message
        if b[0] == "open":
            y += 18
            open_.append({"kind": b[1], "cond": b[2], "y1": y, "who": set(), "seps": [], "over": {}, "kids": []})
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
                open_[-1]["kids"].append(f)
        elif b[0] == "link":
            l = b[1]
            lines = (l["label"] or "").count("\\n") + 1
            y += 56 + 20 * (lines - 1)
            rows.append((l, y))
            if l["a"] == l["b"]:
                y += 24
            for f in open_[-1:]:
                f["who"] |= {idx[l["a"]], idx[l["b"]]}
                if l["a"] == l["b"]:
                    f["over"][idx[l["a"]]] = max(f["over"].get(idx[l["a"]], 0), 49 + text_width((l["label"] or "").replace("\\n", "\n"), SUBT))
        elif b[0] == "note" and b[1]:                # post-it à droite de sa ligne de vie, à ce moment
            i, w = idx[b[1]], text_width(b[2], SUBT) + 32
            memos.append((b[2], i, y + 24))
            y += 24 + text_height(b[2], SUBT) + 28
            gap[min(i + 1, len(names))] = max(gap[min(i + 1, len(names))], w + 50)
            for f in open_[-1:]:
                f["who"].add(i)
                f["over"][i] = max(f["over"].get(i, 0), w + 23)
    for l, _ in rows:
        a, b = sorted((idx[l["a"]], idx[l["b"]]))
        w = text_width((l["label"] or "").replace("\\n", "\n"), SUBT)
        gap[min(a + 1, len(names))] = max(gap[min(a + 1, len(names))], w + (78 if l["a"] == l["b"] else 58))
    for f in frames:                                 # du plus petit au plus grand : un cadre déborde de ceux qu'il contient
        i, j = min(f["who"], default=0), max(f["who"], default=0)
        f["lead"] = max([text_width(f["kind"], SMALL) + (text_width(f"[{f['cond']}]", SMALL) + 12 if f["cond"] else 0) + 36] +
                        [text_width(f"[{cond}]", SMALL) + 28 for _, cond in f["seps"]] +
                        [k["lead"] + 14 for k in f["kids"] if min(k["who"], default=0) == i])
        f["tail"] = max([40, f["over"].get(j, 0) + 14] + [k["tail"] + 14 for k in f["kids"] if max(k["who"], default=0) == j])
        gap[i] = max(gap[i], f["lead"] + 34)
        gap[j + 1] = max(gap[j + 1], f["tail"] + 24)
    subs = [n["sub"] and _wrap(n["sub"], 24) for n in doc["nodes"]]
    sizes = [Diagram.size_for(n["title"], s) for n, s in zip(doc["nodes"], subs) if n["role"] != "acteur"]
    box, high = max([w for w, _ in sizes], default=160), max([h for _, h in sizes], default=56)
    half = [max(30, text_width(n["title"], SUBT) / 2, text_width(s, SMALL) / 2 if s else 0) if n["role"] == "acteur" else box / 2
            for n, s in zip(doc["nodes"], subs)]
    xs = [0]
    for i in range(1, len(names)):
        xs.append(xs[-1] + max(gap[i], half[i - 1] + half[i] + 48))
    people = []
    for n, x, sub in zip(doc["nodes"], xs, subs):
        if n["role"] == "acteur":
            people.append(d.actor(n["title"], x, 120 - (text_height(sub, SMALL) if sub else 0), sub))
        else:
            color = {"donnees": "violet", "stockage": "violet", "debut": "gris", "service": "blanc", "externe": "blanc"}.get(n["role"], "blanc")
            people.append(d.block(n["title"], sub, color, x, 184 - high / 2, w=box, h=high))
            n["color"] = color
    bottom = y + 40
    d.lifelines(people, bottom)
    bars = _activations([(idx[l["a"]], idx[l["b"]], l["dashed"], yy) for l, yy in rows], [n["role"] for n in doc["nodes"]],
                        [(f["y1"], y) for f in frames if f["seps"] for y in [sy for sy, _ in f["seps"]] + [f["y2"]]])
    for i, y1, y2 in bars:
        d.activation(people[i], y1 - 14, y2 + 14)

    def edge(i, yy):
        return 7 if any(j == i and y1 <= yy <= y2 for j, y1, y2 in bars) else 0
    for f in frames:
        if f["who"]:
            i, j = min(f["who"]), max(f["who"])
            f["node"] = d.frame(f["kind"], f["cond"], people[i], people[j], f["y1"], f["y2"], margin=f["tail"], lead=f["lead"])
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
    for text, i, top in memos:
        d.note(text, xs[i] + edge(i, top) + 16, top)
    _notes(d, [text for _, target, text in doc["notes"] if not target], xs[0] - half[0], bottom + 32)
    en = d.lang == "en"
    items, seen = [], set()
    for n in doc["nodes"]:
        c = n.get("color")
        if c and c not in seen:
            seen.add(c)
            fr = {"blanc": "composant", "violet": "stockage", "gris": "déclencheur"}[c]
            items.append((c, (c, {"composant": "component", "stockage": "storage", "déclencheur": "trigger"}[fr] if en else fr)))
    if any(l["dashed"] for l, _ in rows):
        items += [(">noir", ("ligne", "noir", False, "call" if en else "appel")), ("~noir", ("ligne", "noir", True, "reply" if en else "réponse"))]
    if len(items) > 1 or doc["legend"]:
        d.legend(_names(doc, items))
    return d


def _activations(msgs, roles, breaks=()):
    """Barres d'activation : du premier appel reçu au dernier échange qui en découle, s'il y a au moins
    deux messages envoyés. `breaks` : (haut d'un alt, fin d'une branche) qu'une barre née dans l'alt ne franchit pas."""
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
                    or b == p and reply and after[0] != p or any(top < start and y < k < after[3] for top, k in breaks):
                if sent > 1:
                    bars.append((p, start, y + 14 * (a == b)))      # jusqu'au bout d'une boucle sur soi-même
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
    x, top, y, low, open_ = 0, 80, 80, 0, []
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
        low = max(low, y)
        first = False
    _notes(d, [t for *_, t in doc["notes"]], -width / 2, low + 8)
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
    d.legend(_names(doc, [("gris", ("gris", heads[0].lower()))] + [
        (STATUS[s][0], (STATUS[s][0], STATUS[s][2 if en else 1] + (" (dashed)" if en else " (pointillés)") * (s == "retire"))) for s in used]))
    _notes(d, [t for *_, t in doc["notes"]], xb + w / 2, 220 + len(cells) * 112 - 42, right=True)
    return d


def build(text) -> Diagram:
    doc = parse(text)
    d = {"sequence": _sequence, "structure": _structure, "matrice": _matrix}.get(doc["kind"], _graph)(doc)
    if "sans legende" in map(key, doc["opts"]):
        d._legend = None
    return d
