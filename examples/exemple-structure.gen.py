from kit import Diagram
d = Diagram("Image Docker de l'API : actuelle → cible", style="classique",
            subtitle="De haut en bas : ordre des couches")
W, XA, XB, Y0, GAP = 472, 0, 640, 80, 18   # même largeur de zone dans les deux colonnes


def stack(zones, cx, top):
    out = []
    for title, color, items in zones:
        out.append(d.zone(title, color, items, cx, top, w=W))
        top = out[-1].bottom + GAP
    return out


d.text("Aujourd'hui", XA, Y0 - 50, 24)
d.text("Cible : multi-stage", XB, Y0 - 50, 24)

d.container("image livrée", stack([
    ("Image de base", "gris", ["node:20 (Debian complète)"]),
    ("Outils de build", "jaune", ["python3 · make · g++"]),
    ("Dépendances", "violet", [("node_modules/ prod", 60), ("node_modules/ dev", 120)]),
    ("Code", "bleu", ["src/ · tests/", "dist/"]),
], XA, Y0 + 44), pad=24, mono=True)

build = d.container("étape build · jetée à la fin", stack([
    ("Image de base", "gris", ["node:20"]),
    ("Outils de build", "jaune", ["python3 · make · g++"]),
    ("Dépendances", "violet", ["npm ci → prod + dev"]),
    ("Code", "bleu", ["npm run build → dist/"]),
], XB, Y0 + 44), pad=24, mono=True)
d.text("COPY --from=build  dist/  node_modules/ (prod)", XB, build.bottom + 18, 14, "#868e96", mono=True)
d.container("image livrée", stack([
    ("Image de base", "gris", ["node:20-slim"]),
    ("Dépendances", "violet", [("node_modules/ prod", 60)]),
    ("Code", "bleu", ["dist/"]),
], XB, build.bottom + 100), pad=24, mono=True)
d.save()
