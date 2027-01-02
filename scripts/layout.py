"""
Géométrie d'un graphe (workflow, architecture, infra, cycle de vie) à partir de son plan.

Le plan est une grille écrite par l'auteur de la description, comme `grid-template-areas` en CSS :

    switch  carte  jelly  .
    .       carte  smb    data
    ondul   nut    ha     sys

Un mot = un bloc, « . » = case vide, un mot répété sur des cases voisines = un bloc qui s'y étend.
La composition (qui est à côté de qui) vient du plan ; ce module en tire une image régulière :
1. `read_plan` lit la grille et refuse ce qui rendrait le schéma faux (bloc étranger dans un cadre…) ;
2. `Router` trace chaque lien à angle droit (plus court chemin, peu de coudes, peu de croisements) ;
   les liens de même origine ou de même arrivée partagent un tronc ;
3. `Plan` calcule les pixels : blocs semblables de même taille, serrés dans un groupe et aérés entre
   groupes, blocs étirés quand cela garde les flèches droites, traits d'un même couloir écartés.
Bibliothèque standard uniquement.
"""
from __future__ import annotations

import heapq
import itertools

ARROW_GAP = 8                 # distance flèche / forme (kit GAP)
PAIR = 11                     # aller-retour sur une pointe : écart de chaque trait à l'axe
EDGE = 40                     # place laissée au-delà de la première et de la dernière flèche d'un bloc étiré
PAD, HEAD = 26, 46            # marge d'un cadre, et marge du côté de son nom
NEAR, APART = 26, 40          # écart entre deux blocs voisins sans lien, entre un cadre et ce qui l'entoure
REACH = 60                    # longueur minimale d'une flèche entre deux blocs
STEP = 20                     # écart entre deux traits dans un même couloir
R, D, L, U = 0, 1, 2, 3       # directions : droite, bas, gauche, haut
MOVE = {R: (1, 0), D: (0, 1), L: (-1, 0), U: (0, -1)}


class PlanError(ValueError):
    pass


class Item:
    """Bloc à placer. group : tuple des cadres qui l'entourent, du plus grand au plus petit."""

    def __init__(self, id, w, h, shape="rect", group=(), kind="", below=0):
        self.id, self.w, self.h, self.shape, self.group = id, w, h, shape, tuple(group)
        self.kind, self.below = kind, below      # below : place prise sous le bloc (badge)

    @property
    def pointy(self):
        return self.shape in ("diamond", "ellipse", "dot")


class Link:
    """Lien a → b (bloc ou cadre). lw, lh : taille du libellé ; style : deux liens de même style peuvent
    partager un tronc ; back : boucle, tracée par l'extérieur ; narrow : taille du libellé coupé plus court,
    retenue (upright) quand il longe un trait vertical entre deux colonnes."""

    def __init__(self, a, b, lw=0, lh=0, style=None, narrow=None, text=None):
        self.a, self.b, self.lw, self.lh, self.style, self.text, self.back = a, b, lw, lh, style, text, False
        self.narrow, self.upright = narrow, False


def even_widths(items, near):
    """Largeurs proches rendues égales : le moins de largeurs différentes, puis le moins de vide, sans jamais
    élargir un bloc de plus de near."""
    ws = sorted({i.w for i in items})
    best = [(0, 0, {})]                              # largeurs différentes, vide ajouté, largeur → largeur retenue
    for j, top in enumerate(ws, 1):
        best.append(min(((n + 1, void + sum(top - w for w in ws[i:j]), {**to, **dict.fromkeys(ws[i:j], top)})
                         for i, (n, void, to) in enumerate(best) if top - ws[i] <= near), key=lambda b: b[:2]))
    for i in items:
        i.w = best[-1][2][i.w]


def even_heights(items, areas):
    """Blocs semblables d'une même rangée : même hauteur (une ligne de texte de plus ou de moins)."""
    high = {i.id: max(j.h for j in items if j.shape == i.shape and areas[j.id][2:] == areas[i.id][2:] and j.h <= i.h * 1.4)
            for i in items if i.shape in ("rect", "cylinder")}
    for i in items:
        i.h = high.get(i.id, i.h)


def find_back(ids, links, first=()):
    """Marque les liens qui remontent le flux (boucles), par parcours en profondeur : blocs `first`,
    puis entrées du flux, puis ordre d'écriture."""
    out = {i: [] for i in ids}
    entering = {i: 0 for i in ids}
    for l in links:
        if l.a in out and l.b in out and l.a != l.b:
            out[l.a].append(l)
            entering[l.b] += 1
    state = {}

    def visit(i):
        state[i] = 1
        for l in out[i]:
            if state.get(l.b) == 1:
                l.back = True
            elif l.b not in state:
                visit(l.b)
        state[i] = 2

    for i in sorted(ids, key=lambda i: (i not in first, entering[i] > 0)):
        if i not in state:
            visit(i)


# ================================================================== 1. lecture du plan
def read_plan(rows, ids):
    """{bloc: (c0, c1, r0, r1)} à partir des lignes du plan."""
    cells = {}
    for r, row in enumerate(rows):
        for c, name in enumerate(row):
            if name != ".":
                cells.setdefault(name, []).append((c, r))
    unknown = [n for n in cells if n not in ids]
    if unknown:
        raise PlanError(f"plan : {', '.join(unknown)} : bloc non déclaré")
    missing = [i for i in ids if i not in cells]
    if missing:
        raise PlanError(f"plan : il manque {', '.join(missing)}")
    areas = {}
    for name, at in cells.items():
        cs, rs = [c for c, _ in at], [r for _, r in at]
        c0, c1, r0, r1 = min(cs), max(cs), min(rs), max(rs)
        if len(at) != (c1 - c0 + 1) * (r1 - r0 + 1):
            raise PlanError(f"plan : les cases de « {name} » ne forment pas un rectangle")
        areas[name] = (c0, c1, r0, r1)
    for k in (0, 2):                              # colonnes et lignes vides : retirées
        used = sorted({t for a in areas.values() for t in range(a[k], a[k + 1] + 1)})
        at = {t: n for n, t in enumerate(used)}
        areas = {i: (*a[:k], at[a[k]], at[a[k + 1]], *a[k + 2:]) for i, a in areas.items()}
    return {i: areas[i] for i in ids}


def tighten(areas, links, pointy=()):
    """Blocs étendus sans raison, réduits : losange ou ellipse, au milieu de ses cases ; bloc sans aucun lien, à la
    première ; étape d'une boucle de côté (une arrivée, un départ, du même côté), à celle qui fait face à son arrivée."""
    out = dict(areas)
    for i, a in areas.items():
        if i in pointy:                              # losange, ellipse : jamais étirés, seul le milieu est occupé
            for k in (0, 2):
                cut = (a[k + 1] - a[k]) // 2
                a = (*a[:k], a[k] + cut, a[k + 1] - cut, *a[k + 2:])
            out[i] = a
        mine = [l for l in links if i in (l.a, l.b)]
        if not mine:
            out[i] = (a[0], a[0], a[2], a[2])
        came, left = [l.a for l in mine if l.b == i], [l.b for l in mine if l.a == i]
        if len(came) != 1 or len(left) != 1 or came[0] not in areas or left[0] not in areas:
            continue
        p, q = areas[came[0]], areas[left[0]]
        for k, o in ((0, 2), (2, 0)):                # k : sens de l'étirement, o : l'autre
            faced = max(a[k], p[k]), min(a[k + 1], p[k + 1])
            if a[k] < a[k + 1] and faced[0] <= faced[1] and (q[k] > faced[1] or q[k + 1] < faced[0]) and \
                    (max(p[o + 1], q[o + 1]) < a[o] or min(p[o], q[o]) > a[o + 1]):
                out[i] = (*a[:k], *faced, *a[k + 2:])
    return out


def _overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1] and a[2] <= b[3] and b[2] <= a[3]


def frames(items, links, areas, names):
    """{cadre: (membres, parents, zone)}, après avoir refusé un étranger dans un cadre et un lien d'un bloc à son cadre."""
    out = {}
    for i in items:
        for depth, g in enumerate(i.group):
            out.setdefault(g, [set(), i.group[:depth]])[0].add(i.id)
    for g, v in out.items():
        a = [areas[i] for i in v[0]]
        v.append((min(x[0] for x in a), max(x[1] for x in a), min(x[2] for x in a), max(x[3] for x in a)))
    strangers = [(g, [i.id for i in items if i.id not in v[0] and _overlap(areas[i.id], v[2])]) for g, v in out.items()]
    if any(s for _, s in strangers):
        raise PlanError("plan : " + " ; ".join(
            f"{', '.join(s)} dans le rectangle du cadre « {names.get(g, g)} », qui ne doit contenir que {', '.join(sorted(out[g][0]))}"
            for g, s in strangers if s))
    for l in links:
        for g, e in ((l.a, l.b), (l.b, l.a)):
            if g in out and (e in out[g][0] or e in out and g in out[e][1]):
                raise PlanError(f"lien entre « {e} » et le cadre « {names.get(g, g)} » qui le contient : relier deux blocs, ou retirer ce lien")
    for (g, a), (h, b) in itertools.combinations(out.items(), 2):
        if g not in b[1] and h not in a[1] and _overlap(a[2], b[2]):
            raise PlanError(f"plan : les cadres « {names.get(g, g)} » et « {names.get(h, h)} » se chevauchent")
    return out


# ================================================================== 2. tracé sur la grille
class Router:
    """Points de tracé : (2c+1, 2r+1) = centre d'une case, indices pairs = couloirs entre les cases."""

    def __init__(self, areas, items, links, groups):
        self.items, self.links, self.groups = items, links, groups
        self.box = {**areas, **{g: v[2] for g, v in groups.items()}}
        self.nx = 2 * max(a[1] for a in areas.values()) + 3
        self.ny = 2 * max(a[3] for a in areas.values()) + 3
        self.tall = self.ny >= self.nx
        self.busy = {(x, y): i for i, (c0, c1, r0, r1) in areas.items()
                     for x in range(2 * c0 + 1, 2 * c1 + 2) for y in range(2 * r0 + 1, 2 * r1 + 2)}
        self.stretch = {i: (self._pulled(i, 0), self._pulled(i, 1)) for i in areas}
        self.hull = {(i, axis): self._needed(i, axis) for i in areas for axis in (0, 1) if self.stretch[i][axis]}
        self.trunk = self._trunks()
        self.paths = {}

    def mid(self, e, axis):
        a = self.box[e]
        return a[2 * axis] + a[2 * axis + 1] + 1

    def _pulled(self, i, axis):
        """Vrai si étirer le bloc sur toutes ses cases garde des flèches droites (axis 0 : largeur, 1 : hauteur)."""
        lo, hi = self.box[i][2 * axis:2 * axis + 2]
        if lo == hi or self.items[i].pointy:
            return False
        for l in self.links:
            if i in (l.a, l.b):
                o = l.b if l.a == i else l.a
                if o in self.groups and i in self.groups[o][0]:
                    continue
                side = self.box[o][2 * (1 - axis):2 * (1 - axis) + 2]
                mine = self.box[i][2 * (1 - axis):2 * (1 - axis) + 2]
                m = self.mid(o, axis)
                if (side[1] < mine[0] or side[0] > mine[1]) and m != self.mid(i, axis) and 2 * lo < m < 2 * hi + 2:
                    return True
        return False

    def _needed(self, i, axis):
        """Lignes entre lesquelles un bloc étiré doit s'étendre, au plus court, pour faire face à tous ses voisins."""
        lo, hi = 2 * self.box[i][2 * axis] + 1, 2 * self.box[i][2 * axis + 1] + 1
        first, last = [], []
        for o in {l.b if l.a == i else l.a for l in self.links if i in (l.a, l.b)} - {i}:
            side, mine = self.box[o][2 - 2 * axis:4 - 2 * axis], self.box[i][2 - 2 * axis:4 - 2 * axis]
            m = self.mid(o, axis)
            a, b = (2 * self.box[o][2 * axis] + 1, 2 * self.box[o][2 * axis + 1] + 1) if o in self.groups or self.stretch[o][axis] else (m, m)
            if (side[1] < mine[0] or side[0] > mine[1]) and max(a, lo) <= min(b, hi):
                first.append(min(b, hi))
                last.append(max(a, lo))
        return tuple(sorted((min(first), max(last))))

    def _trunks(self):
        """Liens qui peuvent partager un tronc : même style, même départ (« a ») ou même arrivée (« b »)."""
        sets = {}
        for k, l in enumerate(self.links):
            if not l.back and l.a != l.b:
                if not (l.a in self.items and self.items[l.a].pointy):       # départ : jamais deux libellés sur un tronc
                    sets.setdefault(("a", l.a, l.style, l.text), []).append(k)
                sets.setdefault(("b", l.b, l.style), []).append(k)
        out = {}
        for key, ks in sorted(sets.items(), key=lambda t: (-len(t[1]), t[0][0])):
            free = [k for k in ks if k not in out]
            if len(free) > 1:
                out.update({k: key for k in free})
        return out

    def _ends(self, e, other, back, twin=()):
        """Points de départ possibles : {(point, direction de sortie): coût}."""
        c0, c1, r0, r1 = self.box[e]
        x0, x1, y0, y1 = 2 * c0 + 1, 2 * c1 + 1, 2 * r0 + 1, 2 * r1 + 1
        o = self.box[other]
        block = e in self.items
        toward = {R: 2 * o[0] + 1 > x1, L: 2 * o[1] + 1 < x0, D: 2 * o[2] + 1 > y1, U: 2 * o[3] + 1 < y0}
        out = {}
        for d in MOVE:
            axis = 1 if d in (R, L) else 0
            cost = 0 if toward[d] else 0.6
            if back:                                # boucle : par la gauche (plan en hauteur) ou par le haut
                cost = 0 if d == (L if self.tall else U) else 0.8
            cost += self.used.get((e, d), 0) * (6 if block and self.items[e].pointy else 0.9)
            if d in twin:
                cost = 0
            m = self.mid(e, axis)
            lo, hi = (y0, y1) if axis else (x0, x1)
            for t in range(lo, hi + 1) if not block or self.stretch[e][axis] else (m,):
                p = {R: (x1, t), L: (x0, t), D: (t, y1), U: (t, y0)}[d]
                near = self.hull.get((e, axis))
                out[p, d] = cost + (0.1 * max(near[0] - t, t - near[1], 0) + 0.01 * abs(t - m) if near else 0.12 * abs(t - m))
        return out

    def _load(self, skip):
        """Occupation par les autres liens : directions prises à chaque point traversé, et côtés utilisés."""
        self.used, self.through = {}, {}
        mates = [k for k, key in self.trunk.items() if key == self.trunk.get(skip)]
        for k, p in self.paths.items():
            if k == skip:
                continue
            for end, e, q, n in (("a", self.links[k].a, p[0], p[1]), ("b", self.links[k].b, p[-1], p[-2])):
                d = next(d for d, m in MOVE.items() if (q[0] + m[0], q[1] + m[1]) == n)
                if not (k in mates and self.trunk[k][0] == end):       # côté déjà pris par le tronc commun
                    self.used[e, d] = self.used.get((e, d), 0) + 1
            for q, n in zip(p, p[1:]):
                d = next(d for d, m in MOVE.items() if (q[0] + m[0], q[1] + m[1]) == n)
                self.through.setdefault(q, {}).setdefault(k, set()).add(d)
                self.through.setdefault(n, {}).setdefault(k, set()).add((d + 2) % 4)

    def _find(self, k):
        l = self.links[k]
        self._load(k)
        a, b = l.a, l.b
        key = self.trunk.get(k)
        flip = bool(key) and key[0] == "b"               # tronc à l'arrivée : chercher depuis l'arrivée
        mates = [p[::-1] if flip else p for j, p in self.paths.items() if j != k and key and self.trunk.get(j) == key]
        twin, twin_a, twin_b = set(), (), ()             # lien inverse déjà tracé tout droit : le longer
        for j, o in enumerate(self.links):
            if (o.a, o.b) == (l.b, l.a) and j in self.paths and len(corners(self.paths[j])) == 2:
                p = self.paths[j]
                d = next(d for d, m in MOVE.items() if (p[0][0] + m[0], p[0][1] + m[1]) == p[1])
                twin, twin_a, twin_b = set(p), ((d + 2) % 4,), (d,)
        if flip:
            a, b, twin_a, twin_b = b, a, twin_b, twin_a
        starts, goals = self._ends(a, b, l.back, twin_a), {}
        for (p, d), c in self._ends(b, a, l.back, twin_b).items():
            goals[p, (d + 2) % 4] = c
        inside = [self.box[e] for e in (a, b) if e in self.groups]
        foreign = [v[2] for g, v in self.groups.items() if g not in (a, b) and not any(
            e in v[0] or e in self.groups and g in self.groups[e][1] for e in (a, b))]

        def within(p, box):
            return 2 * box[0] < p[0] < 2 * box[1] + 2 and 2 * box[2] < p[1] < 2 * box[3] + 2

        def blocked(p):
            return not (0 <= p[0] < self.nx and 0 <= p[1] < self.ny) or p in self.busy or any(within(p, b) for b in inside)

        heap, seen, n = [], {}, itertools.count()
        for (p, d), c in starts.items():
            heapq.heappush(heap, (c, next(n), p, d, (p,)))
        while heap:
            cost, _, p, d, path = heapq.heappop(heap)
            if p is None:
                return cost, list(path[::-1] if flip else path)
            trunk = any(m[:len(path)] == list(path) for m in mates)
            if len(path) > 1:
                if seen.get((p, d, trunk), 1e9) <= cost:
                    continue
                seen[p, d, trunk] = cost
            others = {} if len(path) == 1 or p in twin else self.through.get(p, {})
            for d2, (mx, my) in MOVE.items():
                if len(path) == 1 and d2 != d or (d2 + 2) % 4 == d:
                    continue
                q = (p[0] + mx, p[1] + my)
                shared = trunk and any(m[:len(path) + 1] == [*path, q] for m in mates)
                c = cost + (0.25 if shared else 0.5) + (0 if d2 == d else 1.1)
                for j, taken in others.items():      # tout droit à travers un autre : croisement ; même couloir : recouvrement
                    if not (trunk and self.trunk.get(j) == key):
                        c += 0.8 if taken & {d2, (d + 2) % 4} else 6 if d2 == d and len(taken) == 2 and max(taken) - min(taken) == 2 else 0.4
                if (q, d2) in goals:
                    heapq.heappush(heap, (c + goals[q, d2], next(n), None, d2, path + (q,)))
                if blocked(q):
                    continue
                c += 0.35 if q[0] in (0, self.nx - 1) or q[1] in (0, self.ny - 1) else 0
                c += sum(1.2 for b in foreign if within(q, b))
                heapq.heappush(heap, (c, next(n), q, d2, path + (q,)))
        return 50, None

    def run(self):
        def far(k):
            l = self.links[k]
            return l.back, sum(abs(self.mid(l.a, x) - self.mid(l.b, x)) for x in (0, 1)), k
        order = sorted(range(len(self.links)), key=far)
        for _ in range(4):                            # retracer en connaissant les autres liens
            before = dict(self.paths)
            for k in order:
                _, p = self._find(k)
                if p:
                    self.paths[k] = p
                else:
                    self.paths.pop(k, None)
            if self.paths == before:
                break


def corners(path):
    out = [path[0]]
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            out.append(b)
    return out + [path[-1]]


# ================================================================== 3. coordonnées
class Plan:
    """Plan chiffré : centre et taille de chaque bloc, cadres et points de chaque lien, en pixels."""

    def __init__(self, items, links, rows, names=(), wide=()):
        self.wide = dict(wide)                       # largeur minimale d'un cadre, pour son nom
        self.items, self.links = {i.id: i for i in items}, links
        self.areas = tighten(read_plan(rows, [i.id for i in items]), links, {i.id for i in items if i.pointy})
        even_heights([i for i in items if i.kind != "note"], self.areas)
        self.groups = frames(items, links, self.areas, dict(names))
        self.router = Router(self.areas, self.items, links, self.groups)
        self.router.run()
        self.segs = {k: self._segments(p) for k, p in self.router.paths.items()}
        for k, segs in self.segs.items():
            tall = [line for h, line, _, _ in segs if not h]
            inside = len(segs) == 1 and any(v[2][1] == tall[0] // 2 for v in self.groups.values()) if tall else False
            if links[k].narrow and (inside and links[k].lw > 110 or
                                    tall and len(segs) > 1 and not any(h and abs(s - e) > 2 for h, _, s, e in segs)):
                links[k].lw, links[k].lh = links[k].narrow
                links[k].upright = True
        self._offsets()
        self.lines, self.span = [None, None], [None, None]
        for axis in (0, 1):
            self._tracks(axis)
        self._boxes()
        self._order_tracks()

    # segments : (horizontal ?, ligne, début, fin), ligne = indice de la grille de tracé
    @staticmethod
    def _segments(path):
        c = corners(path)
        return [(a[1] == b[1], a[1] if a[1] == b[1] else a[0], *((a[0], b[0]) if a[1] == b[1] else (a[1], b[1])))
                for a, b in zip(c, c[1:])]

    # ---------------------------------------------------------------- traits qui se recouvrent
    def _offsets(self):
        """Regroupe les segments qui se recouvrent sur une même ligne. Un tronc commun compte pour un trait."""
        lines = {}
        for k, segs in self.segs.items():
            for n, (h, line, s, e) in enumerate(segs):
                way = 0.5 if e > s else -0.5         # une flèche s'arrête au bord d'un cadre : rien à éviter dedans
                s += way * (n == 0 and self.links[k].a in self.groups)
                e -= way * (n == len(segs) - 1 and self.links[k].b in self.groups)
                lines.setdefault((h, line), []).append((min(s, e), max(s, e), k, n))
        self.clusters, self.off, self.load = [], {}, {}
        for (h, line), lst in lines.items():
            lst.sort()
            cluster, end = [], None
            for s, e, k, n in [*lst, (1e9, 1e9, None, None)]:
                point = (s, line) if h else (line, s)
                touch = end is not None and (s < end or s == end and point not in self.router.busy)
                if not touch and cluster:
                    units = {}
                    for key in cluster:
                        self.off[key] = 0.0
                        units.setdefault(self._unit(key, h, line), []).append(key)
                    if len(units) > 1:
                        self.clusters.append((h, line, list(units.values())))
                        self.load[h, line] = max(self.load.get((h, line), 1), len(units))
                    cluster, end = [], None
                cluster.append((k, n))
                end = e if end is None else max(end, e)

    def _unit(self, key, h, line):
        """Traits confondus : segments d'un même tronc qui se touchent."""
        k, n = key
        t = self.router.trunk.get(k)
        return t if t and self._on_trunk(k, n) else key

    def _on_trunk(self, k, n):
        """Vrai si le segment n du lien k touche la partie commune avec un autre lien du même tronc."""
        t, p = self.router.trunk[k], self.router.paths[k]
        p = p if t[0] == "a" else p[::-1]
        common = 0
        for j, q in self.router.paths.items():
            if j != k and self.router.trunk.get(j) == t:
                q = q if t[0] == "a" else q[::-1]
                same = next((i for i, (u, v) in enumerate(zip(p, q)) if u != v), min(len(p), len(q)))
                common = max(common, same)
        shared, c = set(p[:common]), corners(self.router.paths[k])
        (ax, ay), (bx, by) = c[n], c[n + 1]
        return common > 1 and any(min(ax, bx) <= x <= max(ax, bx) and min(ay, by) <= y <= max(ay, by) for x, y in shared)

    # ---------------------------------------------------------------- colonnes (axis 0) et lignes (axis 1)
    def _tracks(self, axis):
        """Position de chaque colonne (ou ligne) et des couloirs qui les séparent."""
        items, areas = self.items, self.areas
        n = max(a[2 * axis + 1] for a in areas.values()) + 1
        natural = {i: (it.h if axis else it.w) for i, it in items.items()}
        size = [0] * n
        single = {i: a[2 * axis] for i, a in areas.items() if a[2 * axis] == a[2 * axis + 1]}
        for i, t in single.items():
            size[t] = max(size[t], natural[i])
        size = [s or 40 for s in size]
        shared = {k for _, _, units in self.clusters for u in units for k, _ in u}
        for c0, c1, r0, r1 in (box for _, _, box in self.groups.values()) if not axis else ():
            for k, segs in self.segs.items():        # libellé d'une flèche verticale : dans le cadre, à 6 px du bord au moins
                (h, line, a, b), lw = segs[0], self.links[k].lw
                if lw and len(segs) == 1 and not h and min(a, b) <= 2 * r1 + 1 and max(a, b) > 2 * r0 and \
                        (line == 2 * c1 + 1 or k in shared and line == 2 * c0 + 1):       # trait partagé : écarté de l'axe, libellé d'un côté ou de l'autre
                    size[line // 2] = max(size[line // 2], 2 * (lw + 15 + STEP * (k in shared) + 6 - PAD))
        first, last, inner, lead = self._gaps(axis, n, size)
        large = []
        for g, (_, _, (c0, c1, r0, _)) in self.groups.items() if not axis else ():
            enters = c0 == c1 and any(not h and line == 2 * c0 + 1 and min(a, b) <= 2 * r0 <= max(a, b)
                                      for segs in self.segs.values() for h, line, a, b in segs)
            large.append((c0, c1, self.wide.get(g, 0) * (2 if enters else 1) - 2 * PAD, True))      # flèche au milieu du bord : nom à côté
        for i, a in areas.items():
            if i not in single:
                lo, hi = a[2 * axis:2 * axis + 2]
                large.append((lo, hi, natural[i], self.router.stretch[i][axis]))
        for lo, hi, need, spread in large:           # nom de cadre ou bloc étendu plus large que ses cases
            if spread:
                have = sum(size[lo:hi + 1]) + sum(inner[lo + 1:hi + 1])
                for t in range(lo, hi + 1):
                    size[t] += max(need - have, 0) / (hi - lo + 1)
                continue
            m = (lo + hi) // 2                       # bloc centré sur la ligne du milieu : autant de place des deux côtés
            for side in (range(lo, m + 1), range(hi, hi - (m - lo) - 1, -1)):
                odd = (hi - lo) % 2 == 0             # le milieu tombe dans une colonne, sinon dans un écart
                have = sum(size[t] for t in side) - odd * size[m] / 2 + sum(inner[max(t, u)] for t, u in zip(side, side[1:]))
                have += 0 if odd else lead[m + 1] if side.step > 0 else inner[m + 1] - lead[m + 1]
                size[side[0]] += max(need / 2 - have, 0)
        span, lines, x = [], [-first - 34], 0
        for t in range(n):
            if t:
                lines.append(x + lead[t])
                x += inner[t]
            span.append((x, x + size[t]))
            lines.append(x + size[t] / 2)
            x += size[t]
        self.lines[axis], self.span[axis] = lines + [x + last + 34], span

    def _low(self, g):
        """Place prise par les badges sous la dernière rangée d'un cadre."""
        members, _, box = self.groups[g]
        return max(self.items[i].below for i in members if self.areas[i][3] == box[3])

    def _pads(self, axis, n):
        """Marges de cadres après et avant chaque colonne ou ligne, rangée par rangée."""
        lanes = max(a[3 - 2 * axis] for a in self.areas.values()) + 1
        pads = [[[0] * lanes for _ in range(n)] for _ in (0, 1)]
        self.depth = {}

        def depth(g, end):
            t = self.groups[g][2][2 * axis + end]
            kids = [h for h, (_, up, box) in self.groups.items() if up and up[-1] == g and box[2 * axis + end] == t]
            self.depth[g, end] = (HEAD if axis and not end else PAD) + max([depth(h, end) for h in kids], default=0)
            return self.depth[g, end]
        for g, (_, _, box) in self.groups.items():
            for end in (0, 1):
                lane = pads[end][box[2 * axis + end]]
                for r in range(box[2 - 2 * axis], box[3 - 2 * axis] + 1):
                    lane[r] = max(lane[r], depth(g, end))
        return pads[0], pads[1], lanes

    def _gaps(self, axis, n, size):
        """(marge avant, marge après, distance entre colonnes voisines, position du couloir dans cette distance).
        Serré sans lien, assez large pour une flèche ou son libellé ; chaque rangée compte séparément,
        sauf si un trait longe le couloir."""
        before, after, lanes = self._pads(axis, n)
        full = [[False] * lanes for _ in range(n)]
        low = [[0] * lanes for _ in range(n)]
        for i, a in self.areas.items():
            for r in range(a[2 - 2 * axis], a[3 - 2 * axis] + 1):
                for t in range(a[2 * axis], a[2 * axis + 1] + 1):
                    full[t][r] = True
                low[a[2 * axis + 1]][r] = self.items[i].below * axis
        for g, (_, _, box) in self.groups.items():
            for r in range(box[2 - 2 * axis], box[3 - 2 * axis] + 1) if axis else ():
                low[box[3]][r] = max(low[box[3]][r], self._low(g))
        dots = [all(self.items[i].shape == "dot" for i, a in self.areas.items() if a[2 * axis] <= t <= a[2 * axis + 1]) for t in range(n)]
        free = [[0] * lanes for _ in range(n)]       # écart libre voulu, rangée par rangée
        along = [0] * n                              # écart voulu par les traits qui longent le couloir
        slack = [[[0] * lanes for _ in range(n)] for _ in (0, 1)]      # du bord d'un bloc à celui de sa colonne, des deux côtés
        for i, a in self.areas.items():
            if a[2 * axis] == a[2 * axis + 1]:
                t, room = a[2 * axis], (size[a[2 * axis]] - (self.items[i].h if axis else self.items[i].w)) / 2
                for r in range(a[2 - 2 * axis], a[3 - 2 * axis] + 1):
                    slack[0][t][r], slack[1][t][r] = 0 if before[t][r] else room, 0 if after[t][r] else room
        for t in range(1, n):
            for r in range(lanes):
                pad = after[t - 1][r] + before[t][r]
                if (full[t - 1][r] or after[t - 1][r]) and (full[t][r] or before[t][r]):
                    free[t][r] = APART if pad else NEAR
        for k, segs in self.segs.items():
            l = self.links[k]
            for h, line, s, e in segs:
                if h == (axis == 0):                 # la flèche traverse ces écarts
                    lo, hi = sorted((s, e))
                    crossed = [t for t in range(1, n) if lo < 2 * t < hi]
                    for t in crossed if len(crossed) == 1 and (line % 2 or len(segs) == 1) else ():
                        r = min(line // 2, lanes - 1)
                        room = after[t - 1][r] + before[t][r]
                        for g in {l.a, l.b} & set(self.groups):       # la flèche s'arrête au bord du cadre
                            box = self.groups[g][2]
                            room -= (box[2 * axis] == t) * self.depth[g, 0] + (box[2 * axis + 1] == t - 1) * self.depth[g, 1]
                        free[t][r] = max(free[t][r], (48 if dots[t] or dots[t - 1] else REACH) - room)
                        if l.lw and len(segs) == 1:
                            free[t][r] = max(free[t][r], l.lw + 70 if axis == 0 else l.lh + (34 if room else 38))
                elif line % 2 == 0 and 0 < line // 2 < n and abs(s - e) > 1:      # trait qui longe un couloir, avec son libellé
                    along[line // 2] = max(along[line // 2], 2 * NEAR, min(l.lw * 2 + 44, 180) * (axis == 0 and l.upright and len(segs) > 1))
            for h, line, s, e in {segs[-1], (*segs[0][:2], segs[0][3], segs[0][2])}:       # coude juste avant un bloc : garder la pointe
                if h == (axis == 0) and abs(s - e) == 1 and s % 2 == 0 and 0 < s // 2 < n:
                    pad = max(before[s // 2] if e > s else after[s // 2 - 1])
                    along[s // 2] = max(along[s // 2], 1, 2 * (40 - pad))
        for (h, line), count in self.load.items():
            if h == (axis == 1) and line % 2 == 0 and 0 < line // 2 < n:
                along[line // 2] = max(along[line // 2], (count + 1) * STEP)
        inner, lead = [0] * n, [0] * n
        for t in range(1, n):
            left = [a + b for a, b in zip(after[t - 1], low[t - 1])]
            inner[t] = max(NEAR, *(a + f + b - s0 - s1 for a, f, b, s0, s1 in zip(left, free[t], before[t], slack[1][t - 1], slack[0][t])))
            if along[t]:                             # couloir dégagé sur toute sa longueur
                inner[t] = max(inner[t], max(left) + along[t] + max(before[t]))
        for t in range(1, n) if not axis else ():    # libellés de flèches verticales voisines, l'un face à l'autre
            for a in self._upright(t - 1):
                for b in self._upright(t):
                    if a[0] < b[1] and b[0] < a[1]:
                        inner[t] = max(inner[t], a[3] + b[2] + 24 - (size[t - 1] + size[t]) / 2)
        even = [t for t in range(1, n) if not dots[t] and not dots[t - 1]]
        for t in sorted(even, key=lambda t: -inner[t]):       # écarts proches : le même partout
            inner[t] = max(inner[u] for u in even if inner[t] <= inner[u] <= max(inner[t] * 1.5, 2 * NEAR))
        at = {(t, r): i for i, a in self.areas.items() for t in range(a[2 * axis], a[2 * axis + 1] + 1)
              for r in range(a[2 - 2 * axis], a[3 - 2 * axis] + 1)}
        tied = {frozenset((l.a, l.b)) for l in self.links}
        for t, r in sorted(at) * 2:                  # trois pairs à la suite : à égale distance
            trio = [at.get((t + d, r)) for d in (0, 1, 2)]
            if len({(self.items[i].kind, self.items[i].group) if i else i for i in trio}) == 1 and len(set(trio)) == 3 and \
                    not {frozenset(trio[:2]), frozenset(trio[1:])} & tied and max(inner[t + 1:t + 3]) <= REACH:
                inner[t + 1] = inner[t + 2] = max(inner[t + 1:t + 3])
        for t in range(1, n):
            lead[t] = inner[t] / 2
            if along[t]:
                left = max(a + b for a, b in zip(after[t - 1], low[t - 1]))
                lead[t] = left + (inner[t] - left - max(before[t])) / 2
        return max(before[0]), max(a + b for a, b in zip(after[-1], low[-1])), inner, lead

    def _upright(self, t):
        """Flèches verticales droites de la colonne t : (de, à, place du libellé à gauche, à droite)."""
        runs = {}
        for k, segs in self.segs.items():
            (h, line, s, e), l = segs[0], self.links[k]
            if len(segs) == 1 and not h and line == 2 * t + 1:
                runs.setdefault((min(s, e), max(s, e)), []).append(l.lw + 15 if l.lw else 0)
        return [(*at, PAIR + max(w), PAIR + max(w)) if len(w) > 1 else (*at, 0, w[0]) for at, w in runs.items()]

    def _boxes(self):
        """Taille et centre des blocs, rectangle des cadres."""
        self.size, self.center = {}, {}
        for i, a in self.areas.items():
            it, dims, mid = self.items[i], [], []
            for axis, natural in ((0, it.w), (1, it.h)):
                lo, hi = a[2 * axis], a[2 * axis + 1]
                start, end = self.span[axis][lo][0], self.span[axis][hi][1]
                if lo < hi and self.router.stretch[i][axis]:
                    ends = self._reach(i, axis) or [((start + end) / 2, 0)]
                    lo, hi = min(x - w for x, w in ends), max(x + w for x, w in ends)
                    more = max(natural - (hi - lo), 0) / 2
                    first, start, end = start, max(start, lo - more), min(end, hi + more)
                    start = max(first, min(start, end - natural))        # sans déborder de ses cases
                    end = max(end, start + natural)
                    dims.append(end - start)
                    mid.append((start + end) / 2)
                else:
                    dims.append(natural)
                    mid.append(self.lines[axis][lo + hi + 1])
            self.size[i], self.center[i] = tuple(dims), tuple(mid)
        self._even_rows()
        for k, segs in self.segs.items():            # point de début ou de fin : près de son bloc
            for dot, e in ((self.links[k].a, self.links[k].b), (self.links[k].b, self.links[k].a)):
                if len(segs) == 1 and e in self.items and self.items[dot].shape == "dot" if dot in self.items else False:
                    axis = 0 if segs[0][0] else 1
                    away = self.size[e][axis] / 2 + self.size[dot][axis] / 2 + 48 + self.items[e].below * axis
                    side = 1 if self.center[dot][axis] > self.center[e][axis] else -1
                    c = list(self.center[e])         # en face du milieu de son bloc, même étiré
                    c[axis] += side * min(away, abs(self.center[dot][axis] - c[axis]))
                    self.center[dot] = tuple(c)
                    self.off[k, 0] = c[1 - axis] - self.lines[1 - axis][segs[0][1]]
        self.frame = {}
        for g in sorted(self.groups, key=lambda g: -len(self.groups[g][1])):      # du plus petit au plus grand
            c0, c1, r0, r1 = self.groups[g][2]
            kids = [self.frame[h] for h, v in self.groups.items() if v[1] and v[1][-1] == g]
            x0, x1 = self.span[0][c0][0], self.span[0][c1][1]
            y0, y1 = self.span[1][r0][0], self.span[1][r1][1] + self._low(g)
            self.frame[g] = (min([x0] + [k[0] for k in kids]) - PAD, min([y0] + [k[1] for k in kids]) - HEAD,
                             max([x1] + [k[2] for k in kids]) + PAD, max([y1] + [k[3] for k in kids]) + PAD)

    def _reach(self, i, axis):
        """(position, place de part et d'autre) de chaque flèche d'un bloc étiré : le bord du voisin qui lui fait face,
        pour que les deux tombent au même endroit."""
        out = []
        for k, segs in self.segs.items():
            for n, e, o in ((0, self.links[k].a, self.links[k].b), (-1, self.links[k].b, self.links[k].a)):
                if e == i and segs[n][0] == (axis == 1):
                    line, half = segs[n][1], EDGE
                    if o in self.items and not self.items[o].pointy and (axis or sum(self.areas[o][:2]) + 1 == line):
                        half = (self.items[o].h if axis else self.items[o].w) / 2
                    out.append((self.lines[axis][line], half))
        return out

    def _even_rows(self):
        """Mêmes écarts entre blocs voisins : cadre d'une seule rangée où aucun trait ne passe de haut en bas, puis
        blocs sans lien et alignés avec aucun autre, entre deux voisins de leur rangée ou de leur colonne."""
        for g, (members, _, (c0, c1, r, last)) in self.groups.items():
            row = sorted(members, key=lambda i: self.areas[i][0])
            if len(row) < 3 or r != last or any(g in up for _, up, _ in self.groups.values()) or \
                    any(not h and 2 * c0 < line < 2 * c1 + 2 and min(s, e) <= 2 * r + 1 <= max(s, e)
                        for segs in self.segs.values() for h, line, s, e in segs):
                continue
            x, end = self.span[0][c0][0], self.span[0][c1][1]
            free = (end - x - sum(self.size[i][0] for i in row)) / (len(row) - 1)
            for i in row:
                self.center[i] = (x + self.size[i][0] / 2, self.center[i][1])
                x += self.size[i][0] + free
        linked = {e for l in self.links for e in (l.a, l.b)}
        for axis in (0, 1):
            at = {(a[2 * axis], a[2 - 2 * axis]): i for i, a in self.areas.items() if a[0] == a[1] and a[2] == a[3]}
            loose = {i for i in at.values() if i not in linked and
                     sum(abs(c[axis] - self.center[i][axis]) < 1 for c in self.center.values()) == 1}
            for (t, r), i in sorted(at.items()):
                run = [i]                            # d'un bloc tenu en place au suivant
                while (len(run) == 1 or run[-1] in loose) and (t + len(run), r) in at and \
                        self.items[at[t + len(run), r]].group == self.items[i].group:
                    run.append(at[t + len(run), r])
                before = at.get((t - 1, r))
                if len(run) < 3 or i in loose and before and self.items[before].group == self.items[i].group:
                    continue
                size = [self.size[j][axis] + self.items[j].below * axis for j in run]
                x = self.center[i][axis] - self.size[i][axis] / 2
                gap = (self.center[run[-1]][axis] + self.size[run[-1]][axis] / 2 + self.items[run[-1]].below * axis - x - sum(size)) / (len(run) - 1)
                for j, s in zip(run, size):
                    c = list(self.center[j])
                    c[axis] = x + self.size[j][axis] / 2
                    self.center[j] = tuple(c)
                    x += s + gap

    # ---------------------------------------------------------------- points des liens
    def _points(self, k):
        segs, l = self.segs[k], self.links[k]
        coord = [self.lines[1 if h else 0][line] + self.off[k, n] for n, (h, line, _, _) in enumerate(segs)]
        pts = [(coord[n + 1], coord[n]) if h else (coord[n], coord[n + 1]) for n, (h, *_) in enumerate(segs[:-1])]
        first, last = segs[0], segs[-1]
        return [self._port(l.a, first[0], coord[0], first[3] > first[2]), *pts,
                self._port(l.b, last[0], coord[-1], last[3] < last[2])]

    def _port(self, e, horiz, coord, plus):
        """Point d'accroche sur le bord de e, côté droite/bas si plus."""
        axis = 0 if horiz else 1
        if e in self.items:
            half = self.size[e][axis] / 2
            off = max(abs(coord - self.center[e][1 - axis]) - PAIR, 0) / (self.size[e][1 - axis] / 2)
            if off < 1 and self.items[e].pointy:     # à côté de la pointe, large d'un aller-retour : sur le contour
                half *= 1 - off if self.items[e].shape == "diamond" else (1 - off * off) ** 0.5
            half += ARROW_GAP
            if not horiz and plus:                   # départ sous un badge
                half += self.items[e].below
            v = self.center[e][axis] + (half if plus else -half)
        else:
            v = self.frame[e][axis + (2 if plus else 0)] + (ARROW_GAP if plus else -ARROW_GAP)
        return (v, coord) if horiz else (coord, v)

    def _crossings(self, ks):
        segs = {k: list(zip(p, p[1:])) for k, p in self.points.items()}
        pairs = {tuple(sorted((k, j))) for k in ks for j in segs if j != k and
                 not (self.router.trunk.get(k) and self.router.trunk.get(k) == self.router.trunk.get(j))}
        return sum(_hit(s, t) for k, j in pairs for s in segs[k] for t in segs[j])

    def _order_tracks(self):
        """Écarte les traits de chaque couloir partagé, dans l'ordre qui croise le moins."""
        def fixed(unit):                             # accroché à un losange, une ellipse… : pas de décalage
            return any(e in self.items and self.items[e].pointy for k, n in unit
                       for e, i in ((self.links[k].a, 0), (self.links[k].b, len(self.segs[k]) - 1)) if i == n)
        jobs = []
        for h, line, units in self.clusters:
            free = [u for u in units if not fixed(u)]
            ends = [{(self.links[k].a, self.links[k].b) for k, _ in u} for u in units]
            if not free and len(units) == 2 and {(b, a) for a, b in ends[0]} == ends[1]:      # aller-retour
                free, slots = units, [-PAIR, PAIR]
            elif len(free) < len(units):
                slots = [s * STEP for s in (-1, 1, -2, 2, -3, 3)][:max(len(free), 2)]
            else:
                room = min([200] + [self.size[e][1 if h else 0] - 28 for u in units for k, n in u
                                    for e, i in ((self.links[k].a, 0), (self.links[k].b, len(self.segs[k]) - 1))
                                    if i == n and e in self.items])
                step = min(30 if len(free) == 2 and line % 2 else STEP, max(room, 12) / max(len(free) - 1, 1))
                slots = [(i - (len(free) - 1) / 2) * step for i in range(len(free))]
            for u, s in zip(free, slots):
                self.off.update({key: s for key in u})
            jobs.append((free, slots))
        self.points = {k: self._points(k) for k in self.segs}
        for _ in range(2):
            for free, slots in jobs:
                ks = {k for u in free for k, _ in u}
                choices = list(itertools.permutations(slots, len(free))) if len(slots) <= 5 else [slots, slots[::-1]]

                def score(choice):
                    for u, s in zip(free, choice):
                        self.off.update({key: s for key in u})
                    self.points = {k: self._points(k) for k in self.segs}
                    length = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for k in ks for a, b in zip(self.points[k], self.points[k][1:]))
                    return self._crossings(ks) * 1000 + length + 0.01 * sum(abs(s) for s in choice)
                if free:
                    score(min(choices, key=score))
        self.points = {k: self._points(k) for k in self.segs}

    def own(self, k):
        """Partie du lien k à dessiner : (points, tronc déjà dessiné au départ ?, à l'arrivée ?)."""
        t, pts = self.router.trunk.get(k), self.points[k]
        if not t:
            return pts, False, False
        flip = t[0] == "b"
        pts = pts[::-1] if flip else pts
        best = pts
        for j in self.points:
            if j < k and self.router.trunk.get(j) == t:
                best = min(best, _after(pts, self.points[j][::-1] if flip else self.points[j]), key=_length)
        cut = best is not pts
        return (best[::-1] if flip else best), cut and not flip, cut and flip


def _length(pts):
    return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(pts, pts[1:]))


def _after(p, q):
    """Ce qui reste de p une fois retiré le début commun avec q."""
    if p[0] != q[0]:
        return p
    i = 0
    while i + 1 < min(len(p), len(q)) and p[i + 1] == q[i + 1]:
        i += 1
    if i + 1 >= len(p):
        return p[-2:]
    if i + 1 >= len(q):
        return p[i:]
    a, b, c = p[i], p[i + 1], q[i + 1]
    if a[0] == b[0] == c[0] and (b[1] - a[1]) * (c[1] - a[1]) > 0 or a[1] == b[1] == c[1] and (b[0] - a[0]) * (c[0] - a[0]) > 0:
        a = min(b, c, key=lambda z: abs(z[0] - a[0]) + abs(z[1] - a[1]))       # même direction : séparation au plus proche
    return [a, *p[i + 1:]] if a != p[i + 1] else p[max(len(p) - 2, 0):] if i + 2 >= len(p) else p[i + 1:]


def _hit(s, t):
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = *s, *t
    if (ay == by) == (cy == dy):                     # parallèles : recouvrement ?
        if ay == by and abs(ay - cy) < 6:
            return min(max(ax, bx), max(cx, dx)) - max(min(ax, bx), min(cx, dx)) > 6
        if ax == bx and cx == dx and abs(ax - cx) < 6:
            return min(max(ay, by), max(cy, dy)) - max(min(ay, by), min(cy, dy)) > 6
        return False
    if ay != by:
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = (cx, cy), (dx, dy), (ax, ay), (bx, by)
    return min(ax, bx) + 2 < cx < max(ax, bx) - 2 and min(cy, dy) + 2 < ay < max(cy, dy) - 2
