from kit import Diagram
d = Diagram("Outillage : actuel → cible")
rows = [("Consignes", ("README global", "+ notes éparses"), ("README aligné", "un seul fichier"), "jaune", False),
        ("Tests", ("Tests à la main", "avant release"), ("Tests auto", "à chaque commit"), "bleu", False),
        ("Sauvegarde", ("Script maison", "chaque nuit"), ("Inchangé", "même script"), "vert", False),
        ("Hors socle", ("Deux outils", "peu utilisés"), ("Retirés", "réinstallés au besoin"), "rouge", True)]
W = max(Diagram.size_for(*c)[0] for r in rows for c in (r[1], r[2]))
XL, XA, XB, Y0, DY = 0, 360, 720, 220, 120
d.text("Aujourd'hui", XA, 130, 20)
d.text("Cible", XB, 130, 20)
for i, (lab, cur, tgt, color, removed) in enumerate(rows):
    cy = Y0 + i * DY
    d.text(lab, XL, cy - 12.5, 20, align="left")
    a = d.block(*cur, "gris", XA, cy, w=W)
    b = d.block(*tgt, color, XB, cy, w=W, dashed=removed)
    d.arrow(a, b, color="gris", dashed=removed)
d.legend([("gris", "aujourd'hui"), ("vert", "gardé"), ("jaune", "modifié"), ("bleu", "nouveau"),
          ("rouge", "retiré (pointillés)")])
d.save()
