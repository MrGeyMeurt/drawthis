"""
Placement et tracé automatiques d'un graphe (workflow, architecture, infra, cycle de vie).

Entrée : des blocs (taille connue), des liens, des cadres imbriqués et un sens de lecture.
1. `place` cherche des dispositions sur une grille : liens courts et droits, sens de lecture respecté,
   aucun intrus dans un cadre.
2. `Router` trace chaque lien à angle droit entre les blocs (plus court chemin, peu de coudes, peu de
   croisements), puis écarte les traits qui partagent un couloir.
3. `solve` calcule les coordonnées réelles des meilleures dispositions et garde la mieux notée.
Résultat identique d'une exécution à l'autre (tirages à graine fixe). Bibliothèque standard uniquement.
"""
from __future__ import annotations

import heapq
import itertools
import math
import random

ARROW_GAP = 8                 # distance flèche / forme (kit GAP)
PAD, HEAD = 30, 44            # marge d'un cadre, et marge du côté de son nom
STEP = 20                     # écart entre deux traits dans un même couloir
R, D, L, U = 0, 1, 2, 3       # directions : droite, bas, gauche, haut
MOVE = {R: (1, 0), D: (0, 1), L: (-1, 0), U: (0, -1)}


class Item:
    """Bloc à placer. group : tuple des cadres qui l'entourent, du plus grand au plus petit."""

    def __init__(self, id, w, h, shape="rect", group=(), kind="", below=0):
        self.id, self.w, self.h, self.shape, self.group = id, w, h, shape, tuple(group)
        self.kind, self.below = kind, below      # below : place prise sous le bloc (badge)

    @property
    def pointy(self):
        return self.shape in ("diamond", "ellipse", "dot")


class Link:
    """Lien a → b (identifiants de bloc ou de cadre). lw : largeur du libellé en px (0 sans libellé)."""

    def __init__(self, a, b, lw=0, back=False, weight=1.0):
        self.a, self.b, self.lw, self.back, self.weight = a, b, lw, back, weight
        self.src = self


def flatten(links, items):
    """Liens entre blocs : un lien vers un cadre devient un lien vers chacun de ses blocs (src = lien d'origine)."""
    inside = {}
    for i in items:
        for g in i.group:
            inside.setdefault(g, []).append(i.id)
    out = []
    for l in links:
        for a, b in itertools.product(inside.get(l.a, [l.a]), inside.get(l.b, [l.b])):
            out.append(l if (a, b) == (l.a, l.b) else Link(a, b, weight=l.weight))
            out[-1].src = l
    return out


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
                l.back = l.src.back = True
            elif l.b not in state:
                visit(l.b)
        state[i] = 2

    for i in sorted(ids, key=lambda i: (i not in first, entering[i] > 0)):
        if i not in state:
            visit(i)


# ================================================================== 1. disposition sur la grille
def _ranks(ids, links):
    rank = {i: 0 for i in ids}
    fwd = [l for l in links if not l.back and l.a in rank and l.b in rank]
    for _ in ids:
        moved = False
        for l in fwd:
            if rank[l.b] < rank[l.a] + 1:
                rank[l.b], moved = rank[l.a] + 1, True
        if not moved:
            break
    return rank


def main_path(ids, links, last=()):
    """Liens du plus long chemin sans boucle (vers un bloc de `last` s'il y en a) : l'axe du schéma."""
    links = flatten(links, ids)
    ids = [i.id for i in ids]
    rank = _ranks(ids, links)
    best = {i: (0, None) for i in ids}
    for i in sorted(ids, key=lambda i: rank[i]):
        for l in links:
            if not l.back and l.a == i and l.b in best and best[i][0] + 1 > best[l.b][0]:
                best[l.b] = (best[i][0] + 1, l)
    i = max([i for i in ids if i in last] or ids, key=lambda i: best[i][0])
    out = []
    while best[i][1]:
        out.append(best[i][1].src)
        i = best[i][1].a
    return out


class Placer:
    """Recuit simulé sur la grille (u = le long du sens de lecture, v = en travers)."""

    def __init__(self, items, links, seed, side_cost, max_v, axis=()):
        self.items = {i.id: i for i in items}
        self.ids = [i.id for i in items]
        self.rnd = random.Random(seed)
        self.side_cost, self.max_v = side_cost, max_v
        self.axis = {id(l) for l in axis}
        self.groups = {}
        for i in items:
            for depth, g in enumerate(i.group):
                self.groups.setdefault(g, [set(), i.group[:depth]])[0].add(i.id)
        self.links = [l for l in links if l.a != l.b]
        self.of = {i: [] for i in self.ids}
        for k, l in enumerate(self.links):
            for e in (l.a, l.b):
                for i in (self.groups[e][0] if e in self.groups else (e,)):
                    if k not in self.of[i]:
                        self.of[i].append(k)
        self.order = {i: k for k, i in enumerate(self.ids)}
        near = {i: frozenset((l.b, 0) if l.a == i else (l.a, 1) for l in self.links if i in (l.a, l.b)) for i in self.ids}
        self.twins = [(i, j) for i, j in itertools.combinations(self.ids, 2) if near[i] == near[j]
                      and self.items[i].group == self.items[j].group and self.items[i].kind == self.items[j].kind]
        self.alone = [i for i in self.ids if not near[i] and not self.items[i].group]
        self.idle = [(i, j) for i, j in zip(self.ids, self.ids[1:]) if self.items[i].group == self.items[j].group != ()
                     and not (near[i] and near[j])]
        flat = flatten(self.links, items)
        after = {i: [l.src.back for l in flat if l.a == i] for i in self.ids}
        fed = {l.b for l in flat}
        self.entry = [i for i in self.ids if self.items[i].kind in ("client", "appareil") and after[i] and i not in fed]
        self.homeward = {id(l) for l in self.links if after.get(l.b) and all(after[l.b])}   # vers le départ d'une boucle
        users = {i: {l.a for l in flat if l.b == i} for i in self.ids if not after[i]}
        self.shared = {id(l) for l in self.links if len(users.get(l.b, ())) > 1}   # données utilisées par plusieurs blocs
        rank, used, self.pos = _ranks(self.ids, flat), {}, {}
        first = {}
        for i in self.ids:       # blocs d'un même cadre voisins dès le départ
            first.setdefault(self.items[i].group[:1], len(first))
        for i in sorted(self.ids, key=lambda i: (first[self.items[i].group[:1]], self.order[i])):
            u = rank[i]
            v = used.get(u, 0)
            used[u] = v + 1
            self.pos[i] = (u, v)

    def at(self, e):
        if e in self.pos:
            return self.pos[e]
        ps = [self.pos[i] for i in self.groups[e][0]]
        return (min(p[0] for p in ps) + max(p[0] for p in ps)) / 2, (min(p[1] for p in ps) + max(p[1] for p in ps)) / 2

    def link_cost(self, l, taken):
        (ua, va), (ub, vb) = self.at(l.a), self.at(l.b)
        du, dv = ub - ua, vb - va
        adu, adv = abs(du), abs(dv)
        cost = adu + adv
        if (not adv or not adu) and cost > 1:           # tout droit, mais des blocs peuvent gêner
            steps = int(cost)
            for k in range(1, steps):
                if (ua + du * k / steps, va + dv * k / steps) in taken:
                    cost += 3.5
        if adu and adv:
            cost += 1.2
        if dv < 0:
            cost += 0.2
        if l.back:
            return (cost * 0.5 + (1 if du < 0 or not du and adv == 1 else 3)) * l.weight
        if dv and id(l) in self.axis:                    # le flux principal reste sur une ligne
            cost += 6 * min(adv, 1)
        if du < 0:
            cost += 0.5 if id(l) in self.homeward or id(l) in self.shared else 5
        elif du == 0:
            a = self.items.get(l.a)
            cost += 0.1 if a is not None and a.shape == "diamond" else self.side_cost
        return cost * l.weight

    def group_cost(self):
        cost, boxes = 0, {}
        for g, (members, _) in self.groups.items():
            ps = [self.pos[i] for i in members]
            u0, u1 = min(p[0] for p in ps), max(p[0] for p in ps)
            v0, v1 = min(p[1] for p in ps), max(p[1] for p in ps)
            boxes[g] = (u0, u1, v0, v1)
            cost += 0.35 * ((u1 - u0 + 1) * (v1 - v0 + 1) - len(ps)) + 0.25 * (u1 - u0 + v1 - v0)
            for i, (u, v) in self.pos.items():
                if i not in members and u0 <= u <= u1 and v0 <= v <= v1:
                    cost += 12
        for (g, a), (h, b) in itertools.combinations(boxes.items(), 2):
            if g not in self.groups[h][1] and h not in self.groups[g][1] and \
                    a[0] <= b[1] and b[0] <= a[1] and a[2] <= b[3] and b[2] <= a[3]:
                cost += 12
        return cost

    def cross_cost(self):
        segs = [(self.at(l.a), self.at(l.b)) for l in self.links]
        return 4 * sum(_cross(*s, *t) for s, t in itertools.combinations(segs, 2))

    def tidy_cost(self):
        """Ordre d'écriture respecté et colonnes homogènes : départage des dispositions équivalentes."""
        cost = sum(3 for i, j in self.twins if self.pos[i][0] != self.pos[j][0])   # jumeaux : même colonne
        for i in self.alone:                             # bloc sans lien ni cadre : en marge, à la fin
            cost += sum(0.4 * (max(p[k] for p in self.pos.values()) - self.pos[i][k]) for k in (0, 1))
        if self.entry:                                   # clients et appareils : à l'entrée du schéma
            first = min(p[0] for p in self.pos.values())
            cost += sum(0.6 * (self.pos[i][0] - first) for i in self.entry)
        for i, j in self.idle:                           # bloc sans lien dans un cadre : à côté de son voisin d'écriture
            cost += 0.8 * (abs(self.pos[i][0] - self.pos[j][0]) + abs(self.pos[i][1] - self.pos[j][1]) - 1)
        for i, (u, v) in self.pos.items():
            cost += 0.02 * (u + v)
            it = self.items[i]
            for j in self.ids[self.order[i] + 1:]:
                uj, vj = self.pos[j]
                if self.items[j].group == it.group:
                    if uj == u and vj < v or vj == v and uj < u:
                        cost += 0.12
                    if not self.axis and self.items[j].kind == it.kind and uj != u and vj != v:
                        cost += 0.12
        return cost

    def total(self, limit=1e9):
        """Note de la disposition. Au-delà de `limit`, elle sera refusée : inutile de compter les croisements."""
        taken = set(self.pos.values())
        cost = sum(self.link_cost(l, taken) for l in self.links)
        if cost <= limit:
            cost += (self.group_cost() if self.groups else 0) + self.tidy_cost() + 12 * _hole(taken)
        return cost + self.cross_cost() if cost <= limit else cost

    def run(self, steps):
        rnd, ids = self.rnd, self.ids
        cur = self.total()
        best, best_pos = cur, dict(self.pos)
        if len(ids) < 2:
            return best, best_pos
        for n in range(steps):
            temp = 2.5 * (1 - n / steps) ** 2 + 0.03
            before = dict(self.pos)
            i = rnd.choice(ids)
            kind = rnd.random()
            if kind < 0.25:                          # échange
                j = rnd.choice(ids)
                self.pos[i], self.pos[j] = self.pos[j], self.pos[i]
            elif kind < 0.4 and self.items[i].group:  # tout un cadre se décale
                g = rnd.choice(self.items[i].group)
                du, dv = rnd.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
                for j in self.groups[g][0]:
                    self.pos[j] = (self.pos[j][0] + du, self.pos[j][1] + dv)
            else:                                    # vers une case voisine d'un bloc lié, ou à côté
                near = [e for k in self.of[i] for e in (self.links[k].a, self.links[k].b) if e != i and e in self.pos]
                u, v = self.pos[rnd.choice(near)] if near and rnd.random() < 0.7 else self.pos[i]
                self.pos[i] = (u + rnd.randint(-1, 1), v + rnd.randint(-1, 1))
            vs = [p[1] for p in self.pos.values()]
            if self.pos == before or len(set(self.pos.values())) < len(ids) or max(vs) - min(vs) >= self.max_v:
                self.pos = before
                continue
            limit = cur - temp * math.log(1 - rnd.random())     # seuil d'acceptation du recuit
            new = self.total(limit)
            if new <= limit:
                cur = new
                if new < best - 1e-9:
                    best, best_pos = new, dict(self.pos)
            else:
                self.pos = before
        best, best_pos = self._polish(best, best_pos)
        us = {u: k for k, u in enumerate(sorted({p[0] for p in best_pos.values()}))}   # sans rang vide
        vs = {v: k for k, v in enumerate(sorted({p[1] for p in best_pos.values()}))}
        return best, {i: (us[u], vs[v]) for i, (u, v) in best_pos.items()}

    def _polish(self, best, best_pos):
        """Descente finale : échanges et petits pas tant que la note baisse."""
        self.pos = dict(best_pos)
        for _ in range(4):
            start = best
            for i in self.ids:
                tries = [(j, None) for j in self.ids[self.order[i] + 1:]] + \
                    [(None, m) for m in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                for j, m in tries:
                    pi = self.pos[i]
                    if j:
                        pj = self.pos[j]
                        self.pos[i], self.pos[j] = pj, pi
                    else:
                        q = (pi[0] + m[0], pi[1] + m[1])
                        if q in self.pos.values():
                            continue
                        self.pos[i] = q
                    vs = [p[1] for p in self.pos.values()]
                    new = self.total(best) if max(vs) - min(vs) < self.max_v else 1e9
                    if new < best - 1e-9:
                        best = new
                    else:
                        self.pos[i] = pi
                        if j:
                            self.pos[j] = pj
            if best == start:
                break
        return best, dict(self.pos)


def _hole(taken):
    """Part de la grille prise par son plus grand rectangle de cases vides."""
    us, vs = [p[0] for p in taken], [p[1] for p in taken]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    n, best = v1 - v0 + 1, 0
    deep = [0] * n                                       # cases vides à la suite, jusqu'au rang courant
    for u in range(u0, u1 + 1):
        deep = [0 if (u, v0 + k) in taken else deep[k] + 1 for k in range(n)]
        for k in range(n):
            low = deep[k]
            for j in range(k, n):
                low = min(low, deep[j])
                if not low:
                    break
                best = max(best, low * (j - k + 1))
    return best / (n * (u1 - u0 + 1))


def _cross(a, b, c, d):
    """Vrai si les segments ab et cd se coupent ailleurs qu'à leurs bouts."""
    if a == c or a == d or b == c or b == d:
        return False
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = a, b, c, d
    ux, uy = bx - ax, by - ay
    if (ux * (cy - ay) - uy * (cx - ax)) * (ux * (dy - ay) - uy * (dx - ax)) >= 0:
        return False
    ux, uy = dx - cx, dy - cy
    return (ux * (ay - cy) - uy * (ax - cx)) * (ux * (by - cy) - uy * (bx - cx)) < 0


# ================================================================== 2. tracé sur la grille
class Router:
    """Points de tracé : (2c+1, 2r+1) = centre d'une case, indices pairs = couloirs entre les cases."""

    def __init__(self, cells, items, links, groups, flow):
        self.cells, self.items, self.links, self.groups, self.flow = cells, items, links, groups, flow
        self.nx = 2 * max(c for c, _ in cells.values()) + 3
        self.ny = 2 * max(r for _, r in cells.values()) + 3
        self.busy = {(2 * c + 1, 2 * r + 1): i for i, (c, r) in cells.items()}
        self.paths = {}
        self.box = {g: (min(cells[i][0] for i in m), max(cells[i][0] for i in m),
                        min(cells[i][1] for i in m), max(cells[i][1] for i in m)) for g, (m, _) in groups.items()}

    def _ends(self, e, back, arriving, twin=()):
        """Points de départ possibles : {(point, direction de sortie): coût}."""
        prefer = {"down": (D, U), "right": (R, L)}[self.flow][1 if arriving else 0]
        out = {}
        if e in self.cells:
            c, r = self.cells[e]
            it = self.items[e]
            for d in MOVE:
                cost = 0 if d == prefer or it.shape == "diamond" and not arriving and (d + 2) % 4 != prefer else 0.6
                if back:         # boucle : par la gauche (vertical) ou par le haut (horizontal)
                    cost = 0 if d == (L if self.flow == "down" else U) else 0.8
                cost += self.used.get((e, d), 0) * (6 if it.pointy else 1.2)
                if d in twin and not it.pointy:
                    cost = 0
                out[(2 * c + 1, 2 * r + 1), d] = cost
            return out
        c0, c1, r0, r1 = self.box[e]
        for c in range(2 * c0 + 1, 2 * c1 + 2):
            mid = abs(c - (c0 + c1 + 1)) * 0.15
            out[(c, 2 * r0 + 1), U], out[(c, 2 * r1 + 1), D] = 0.6 + mid, 0.6 + mid
        for r in range(2 * r0 + 1, 2 * r1 + 2):
            mid = abs(r - (r0 + r1 + 1)) * 0.15
            out[(2 * c0 + 1, r), L], out[(2 * c1 + 1, r), R] = 0.3 + mid, 0.3 + mid
        return out

    def _load(self, skip):
        """Occupation par les autres liens : points traversés (avec orientation) et côtés de bloc utilisés."""
        self.used, self.through = {}, {}
        for k, p in self.paths.items():
            if k == skip:
                continue
            for e, (q, n) in ((self.links[k].a, (p[0], p[1])), (self.links[k].b, (p[-1], p[-2]))):
                d = next(d for d, m in MOVE.items() if (q[0] + m[0], q[1] + m[1]) == n)
                self.used[e, d] = self.used.get((e, d), 0) + 1
            for q, n in zip(p, p[1:]):
                horiz = q[1] == n[1]
                for z in (q, n):
                    self.through.setdefault(z, {}).setdefault(horiz, set()).add(k)

    def _find(self, k):
        l = self.links[k]
        self._load(k)
        twin, twin_a, twin_b = set(), (), ()             # lien inverse déjà tracé tout droit : le longer
        for j, o in enumerate(self.links):
            if (o.a, o.b) == (l.b, l.a) and j in self.paths and len(corners(self.paths[j])) == 2:
                p = self.paths[j]
                d = next(d for d, m in MOVE.items() if (p[0][0] + m[0], p[0][1] + m[1]) == p[1])
                twin, twin_a, twin_b = set(p), ((d + 2) % 4,), (d,)
        starts, goals = self._ends(l.a, l.back, False, twin_a), {}
        for (p, d), c in self._ends(l.b, l.back, True, twin_b).items():
            goals[p, (d + 2) % 4] = c
        ends = {l.a, l.b}
        inside = [self.box[e] for e in ends if e in self.box]

        def blocked(p):
            x, y = p
            if not (0 <= x < self.nx and 0 <= y < self.ny):
                return True
            if p in self.busy:
                return True
            return any(2 * c0 < x < 2 * c1 + 2 and 2 * r0 < y < 2 * r1 + 2 for c0, c1, r0, r1 in inside)

        heap, seen, n = [], {}, itertools.count()
        for (p, d), c in starts.items():
            heapq.heappush(heap, (c, next(n), p, d, (p,)))
        while heap:
            cost, _, p, d, path = heapq.heappop(heap)
            if p is None:
                return cost, list(path)
            if len(path) > 1:
                if seen.get((p, d), 1e9) <= cost:
                    continue
                seen[p, d] = cost
            for d2, (mx, my) in MOVE.items():
                if len(path) == 1 and d2 != d or (d2 + 2) % 4 == d:
                    continue
                q = (p[0] + mx, p[1] + my)
                c = cost + (0.5 if mx else 0.45) + (0 if d2 == d else 1.1)
                horiz = d2 in (R, L)
                if (q, d2) in goals:
                    heapq.heappush(heap, (c + goals[q, d2], next(n), None, d2, path + (q,)))
                if blocked(q):
                    continue
                t = self.through.get(q)
                if t and q not in twin:
                    c += 2.2 * len(t.get(not horiz, ())) + 0.8 * len(t.get(horiz, ()))
                edge = 0.35 if q[0] in (0, self.nx - 1) or q[1] in (0, self.ny - 1) else 0
                heapq.heappush(heap, (c + edge, next(n), q, d2, path + (q,)))
        return 50, None

    def run(self):
        def far(k):
            l = self.links[k]
            pa, pb = (self.cells.get(e) or (self.box[e][0], self.box[e][2]) for e in (l.a, l.b))
            return l.back, abs(pa[0] - pb[0]) + abs(pa[1] - pb[1]), k
        cost = {}
        order = sorted(range(len(self.links)), key=far)
        for _ in range(3):                            # retracer en connaissant les autres liens
            before = dict(self.paths)
            for k in order:
                cost[k], p = self._find(k)
                if p:
                    self.paths[k] = p
                else:
                    self.paths.pop(k, None)
            if self.paths == before:
                break
        return sum(cost.values())


def corners(path):
    out = [path[0]]
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            out.append(b)
    return out + [path[-1]]


# ================================================================== 3. coordonnées
class Plan:
    """Disposition chiffrée : centre de chaque bloc et points de chaque lien, en pixels."""

    def __init__(self, cells, items, links, groups, flow):
        self.items, self.links, self.groups, self.flow = items, links, groups, flow
        self.router = Router(cells, items, links, groups, flow)
        self.cells = cells
        self.cost = self.router.run()
        self.segs = {k: self._segments(k, p) for k, p in self.router.paths.items()}
        self._offsets()
        self._coords()
        self._order_tracks()
        self.points = {k: self._points(k) for k in self.segs}

    # segments : [horizontal ?, ligne, début, fin], ligne = indice de la grille de tracé
    def _segments(self, k, path):
        c = corners(path)
        return [[a[1] == b[1], a[1] if a[1] == b[1] else a[0],
                 *((a[0], b[0]) if a[1] == b[1] else (a[1], b[1]))] for a, b in zip(c, c[1:])]

    def _fixed(self, k, n):
        """Segment accroché à un losange, une ellipse… : il part du milieu du côté, sans décalage."""
        l, last = self.links[k], len(self.segs[k]) - 1
        return any(e in self.items and self.items[e].pointy for e, i in ((l.a, 0), (l.b, last)) if i == n)

    def _offsets(self):
        """Regroupe les segments qui se recouvrent sur une même ligne ; chaque groupe sera écarté."""
        lines = {}
        for k, segs in self.segs.items():
            for n, (h, line, s, e) in enumerate(segs):
                lines.setdefault((h, line), []).append((min(s, e), max(s, e), k, n))
        self.clusters, self.off, self.tracks = [], {}, {}
        for (h, line), lst in lines.items():
            lst.sort()
            cluster, end = [], None
            for s, e, k, n in lst:
                point = (s, line) if h else (line, s)
                touch = end is not None and (s < end or s == end and point not in self.router.busy)
                if not touch and cluster:
                    self._cluster(h, line, cluster)
                    cluster, end = [], None
                cluster.append((k, n))
                end = e if end is None else max(end, e)
            self._cluster(h, line, cluster)

    def _cluster(self, h, line, cluster):
        for key in cluster:
            self.off[key] = 0.0
        if len(cluster) < 2:
            return
        self.clusters.append((h, line, cluster))
        if line % 2 == 0:
            self.tracks[h, line] = max(self.tracks.get((h, line), 1), len(cluster))

    def _coords(self):
        cells, items = self.cells, self.items
        nc, nr = max(c for c, _ in cells.values()) + 1, max(r for _, r in cells.values()) + 1
        self.width = {}
        for c in range(nc):                           # même largeur pour les blocs semblables d'une colonne
            for shape in ("rect", "cylinder"):
                col = [i for i, (k, _) in cells.items() if k == c and items[i].shape == shape and items[i].kind != "note"]
                top = max((items[i].w for i in col), default=0)
                self.width.update({i: top if items[i].w > top * 0.72 else items[i].w for i in col})
        wide, up, down = [0] * nc, [0] * nr, [0] * nr
        for i, (c, r) in cells.items():
            it = items[i]
            wide[c] = max(wide[c], self.wd(i))
            up[r] = max(up[r], it.h / 2)
            down[r] = max(down[r], it.h / 2 + it.below)

        def pads(axis, start):
            """Marges de cadres à prévoir avant (start) ou après chaque colonne / rangée."""
            n = nc if axis == 0 else nr
            out = [0] * n
            memo = {}

            def depth(g):
                if g not in memo:
                    k = self.router.box[g][2 * axis + (0 if start else 1)]
                    kids = [h for h, (_, parents) in self.groups.items() if parents and parents[-1] == g
                            and self.router.box[h][2 * axis + (0 if start else 1)] == k]
                    memo[g] = (HEAD if axis and start else PAD) + max([depth(h) for h in kids], default=0)
                return memo[g]
            for g in self.groups:
                k = self.router.box[g][2 * axis + (0 if start else 1)]
                out[k] = max(out[k], depth(g))
            return out
        pl, pr, pt, pb = pads(0, True), pads(0, False), pads(1, True), pads(1, False)
        down_flow = self.flow == "down"
        gx, gy = [80 if down_flow else 96] * (nc + 1), [62 if down_flow else 58] * (nr + 1)
        dots = {c for c in range(nc) if all(items[i].shape == "dot" for i, (k, _) in cells.items() if k == c)}
        for c in dots:
            gx[c], gx[c + 1] = 56, 56
        for (h, line), n in self.tracks.items():
            g = gy if h else gx
            if 0 < line // 2 < len(g) - 1:
                g[line // 2] += (n - 1) * STEP
        for k, segs in self.segs.items():             # place pour les libellés posés sur un lien horizontal
            lw = self.links[k].lw
            if lw and len(segs) == 1 and segs[0][0]:
                c0, c1 = sorted((segs[0][2] // 2, segs[0][3] // 2))
                if c1 == c0 + 1:
                    gx[c1] = max(gx[c1], lw + (44 if pr[c0] and pl[c1] else 58))
            elif lw and len(segs) == 1:
                r0, r1 = sorted((segs[0][2] // 2, segs[0][3] // 2))
                if r1 == r0 + 1:
                    gy[r1] = max(gy[r1], 74 if down_flow else 92)
            elif lw:                                  # coudé : le libellé tient à côté du trait vertical
                for h, line, s, e in segs:
                    if not h and line % 2 == 0 and 0 < line // 2 < nc:
                        c = line // 2
                        gx[c] = max(gx[c], min(2 * lw + 44, 190) if pr[c - 1] + pl[c] else 0)
        self.cx, self.cy, self.lx, self.ly = [], [], [], []
        x = 0
        for c in range(nc):
            if c:
                x += gx[c] / 2
                self.lx.append(x)
                x += gx[c] / 2
            else:
                self.lx.append(-pl[0] - 34)
            x += pl[c]
            self.cx.append(x + wide[c] / 2)
            x += wide[c] + pr[c]
        self.lx.append(x + 34)
        y = 0
        for r in range(nr):
            if r:
                y += gy[r] / 2
                self.ly.append(y)
                y += gy[r] / 2
            else:
                self.ly.append(-pt[0] - 34)
            y += pt[r]
            self.cy.append(y + up[r])
            y += up[r] + down[r] + pb[r]
        self.ly.append(y + 34)
        self.w, self.h = x, y
        self.center = {i: (self.cx[c], self.cy[r]) for i, (c, r) in cells.items()}
        self.frame = {}
        for g in sorted(self.groups, key=lambda g: -len(self.groups[g][1])):      # du plus petit au plus grand
            boxes = [(self.center[i][0] - self.wd(i) / 2, self.center[i][1] - items[i].h / 2,
                      self.center[i][0] + self.wd(i) / 2, self.center[i][1] + items[i].h / 2 + items[i].below)
                     for i in self.groups[g][0]]
            boxes += [self.frame[h] for h, (_, p) in self.groups.items() if p and p[-1] == g]
            self.frame[g] = (min(b[0] for b in boxes) - PAD, min(b[1] for b in boxes) - HEAD,
                             max(b[2] for b in boxes) + PAD, max(b[3] for b in boxes) + PAD)

    def wd(self, i):
        return self.width.get(i, self.items[i].w)

    def _line(self, h, line, off=0.0):
        mids, gaps = (self.cy, self.ly) if h else (self.cx, self.lx)
        return (mids[line // 2] if line % 2 else gaps[line // 2]) + off

    def _points(self, k):
        segs = self.segs[k]
        coord = [self._line(h, line, self.off[k, n]) for n, (h, line, _, _) in enumerate(segs)]
        pts = []
        for n, (h, *_rest) in enumerate(segs[:-1]):
            pts.append((coord[n + 1], coord[n]) if h else (coord[n], coord[n + 1]))
        l = self.links[k]
        first, last = segs[0], segs[-1]
        a = self._port(l.a, first[0], coord[0], first[3] > first[2])
        b = self._port(l.b, last[0], coord[-1], last[3] < last[2])
        return [a, *pts, b]

    def _port(self, e, horiz, coord, plus):
        """Point d'accroche sur le bord de e, côté droite/bas si plus."""
        if e in self.items:
            it, (cx, cy) = self.items[e], self.center[e]
            half = (self.wd(e) if horiz else it.h) / 2 + ARROW_GAP
            if not horiz and plus and it.below:      # départ sous un badge
                half += it.below
            mid = cx if horiz else cy
            v = mid + half if plus else mid - half
        else:
            x0, y0, x1, y1 = self.frame[e]
            v = (x1 if plus else x0) if horiz else (y1 if plus else y0)
            v += ARROW_GAP if plus else -ARROW_GAP
        return (v, coord) if horiz else (coord, v)

    def _crossings(self, ks):
        n = 0
        segs = {k: list(zip(p, p[1:])) for k, p in self.points.items()}
        done = set()
        for k in ks:
            for j in segs:
                if j != k and (j, k) not in done:
                    done.add((k, j))
                    n += sum(_hit(s, t) for s in segs[k] for t in segs[j])
        return n

    def void(self):
        """Part du schéma prise par son plus grand rectangle vide."""
        boxes = [(x - self.wd(i) / 2, y - self.items[i].h / 2, x + self.wd(i) / 2, y + self.items[i].h / 2)
                 for i, (x, y) in self.center.items()]
        boxes += [(min(a[0], b[0]) - 10, min(a[1], b[1]) - 10, max(a[0], b[0]) + 10, max(a[1], b[1]) + 10)
                  for p in self.points.values() for a, b in zip(p, p[1:])]
        x0, y0, x1, y1 = (f(b[k] for b in boxes) for k, f in enumerate((min, min, max, max)))
        xs, best = sorted({b[k] for b in boxes for k in (0, 2)}), 0
        for n, a in enumerate(xs):
            for b in xs[n + 1:]:
                if (b - a) * (y1 - y0) > best:
                    low = y0
                    for top, bottom in sorted((t, u) for l, t, r, u in boxes if l < b and r > a) + [(y1, y1)]:
                        best = max(best, (b - a) * (top - low))
                        low = max(low, bottom)
        return best / max((x1 - x0) * (y1 - y0), 1)

    def _order_tracks(self):
        """Ordre des traits dans chaque couloir partagé : celui qui croise le moins."""
        for h, line, cluster in self.clusters:       # départ : écartement régulier
            fixed = [key for key in cluster if self._fixed(*key)]
            free = [key for key in cluster if key not in fixed]
            room = self._room(h, line, cluster)
            if fixed:
                slots = [s * STEP for s in (-1, 1, -2, 2, -3, 3)][:max(len(free), 2)]
            else:
                step = min(max(STEP, 30 if len(free) == 2 and line % 2 else STEP), room / max(len(free) - 1, 1))
                slots = [(i - (len(free) - 1) / 2) * step for i in range(len(free))]
            for key, s in zip(free, slots):
                self.off[key] = s
        for _ in range(2):
            for h, line, cluster in self.clusters:
                free = [key for key in cluster if not self._fixed(*key)]
                slots = [self.off[key] for key in free]
                if any(self._fixed(*key) for key in cluster) and len(free) == 1:
                    choices = [(-STEP,), (STEP,)]
                elif len(free) <= 4:
                    choices = list(itertools.permutations(slots))
                else:
                    choices = [tuple(slots), tuple(reversed(slots))]
                ks = {k for k, _ in cluster}

                def score(choice):
                    for key, s in zip(free, choice):
                        self.off[key] = s
                    self.points = {k: self._points(k) for k in self.segs}
                    length = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for k in ks
                                 for a, b in zip(self.points[k], self.points[k][1:]))
                    return self._crossings(ks) * 1000 + length
                if free:
                    score(min(choices, key=score))
        self.points = {k: self._points(k) for k in self.segs}

    def _room(self, h, line, cluster):
        """Largeur disponible pour écarter les traits : celle du plus petit bloc accroché."""
        room = 200
        for k, n in cluster:
            l, last = self.links[k], len(self.segs[k]) - 1
            for e, i in ((l.a, 0), (l.b, last)):
                if i == n and e in self.items:
                    room = min(room, (self.items[e].h if h else self.items[e].w) - 28)
        return max(room, 12)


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


def solve(items, links, flow="down", ratio=None, keep=7, axis=False):
    """Meilleures dispositions, la mieux notée d'abord. ratio : largeur / hauteur visée (None = libre)."""
    find_back([i.id for i in items], flatten([l for l in links if l.weight == 1], items),
              [i.id for i in items if i.kind in ("debut", "initial", "·start")])
    n = len(items)
    steps = 400 + 150 * n
    found = {}
    max_v = 4 if flow == "down" else 5
    main = main_path(items, links, [i.id for i in items if i.kind in ("fin", "·end")]) if axis else ()
    for seed in range(7):
        p = Placer(items, links, seed, 1.5 if flow == "down" else 0.7, max_v, main)
        cost, pos = p.run(steps)
        for flip in (False, True) if seed < 2 else (False,):
            q = pos
            if flip:
                top = max(v for _, v in pos.values())
                q = {i: (u, top - v) for i, (u, v) in pos.items()}
            key = tuple(sorted(q.items()))
            if key not in found:
                found[key] = (cost + (0.3 if flip else 0), q, p.groups)
    by_id = {i.id: i for i in items}
    plans = []
    for cost, pos, groups in sorted(found.values(), key=lambda t: t[0])[:keep]:
        cells = {i: ((v, u) if flow == "down" else (u, v)) for i, (u, v) in pos.items()}
        plan = Plan(cells, by_id, links, groups, flow)
        r = plan.w / max(plan.h, 1)
        want = ratio or (0.95 if flow == "down" else 1.7)
        bent = sum(cells[l.a][0 if flow == "down" else 1] != cells[l.b][0 if flow == "down" else 1] for l in main
                   if l.a in cells and l.b in cells)
        plan.score = plan.cost + cost * 0.6 + 3 * bent + 6 * plan._crossings(plan.points) + \
            3 * abs(math.log(r / want)) + 5 * max(math.log(r / 2.6), 0) + 20 * (len(links) - len(plan.points)) + 20 * plan.void()
        plans.append(plan)
    plans.sort(key=lambda p: p.score)
    return plans
