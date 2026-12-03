from kit import Diagram
d = Diagram("Alertes : cycle de vérification")
X, XR = 460, 820                     # colonne principale, colonne des branches
s = Diagram.size_for
alarm = d.block("Alarme", "toutes les 10 min", "gris", X, 160, shape="ellipse")
pause = d.block("En pause ?", None, "jaune", X, alarm.bottom + 70 + s("En pause ?", None, "diamond")[1] / 2, shape="diamond")
skip = d.block("Cycle ignoré", "relances auto seulement", "gris", XR, pause.cy)
fetch = d.block("Récupération", "page de recherche", "bleu", X, pause.bottom + 70 + 38)
tri = d.block("✦ Tri IA", "pertinence", "bleu", X, fetch.bottom + 60 + 38)
new = d.block("Nouvelles ?", None, "jaune", X, tri.bottom + 70 + 50, shape="diamond")
notif = d.block("Notification", "annonce la plus récente", "bleu", XR, new.cy)
left = d.block("Alertes\nrestantes ?", None, "jaune", X, new.bottom + 110 + 68, shape="diamond")
done = d.block("Terminé", "badge mis à jour", "vert", X, left.bottom + 70 + 53, shape="ellipse")

d.arrow(alarm, pause)
d.arrow(pause, skip, label="oui")
d.arrow(pause, fetch, label="non")
d.arrow(fetch, tri)
d.arrow(tri, new)
d.arrow(new, notif, label="oui")
d.arrow(new, left, label="non")
d.arrow(notif, left, sides=("bottom", "right"))
d.arrow(left, done, label="non")
d.arrow(left, fetch, sides=("left", "left"), via=[(170, left.cy), (170, fetch.cy)],
        color="bleu", dashed=True, label="oui · suivante")
d.legend([("gris", "déclencheur, ignoré"), ("bleu", "étape (✦ = modèle IA)"), ("jaune", "décision"),
          ("vert", "fin"), ("ligne", "bleu", True, "boucle")])
d.save()
