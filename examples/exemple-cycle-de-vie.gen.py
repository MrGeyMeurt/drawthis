from kit import Diagram
d = Diagram("Alerte : états")
st = d.start(30, 230)
draft = d.block("Brouillon", None, "gris", 170, 230)
active = d.block("Active", "vérifiée toutes les 10 min", "bleu", 470, 230)
paused = d.block("En pause", "aucune requête", "jaune", 860, 230)
err = d.block("Erreur", "3 × 403", "rouge", 470, 440, w=active.w)   # même largeur : flèches aller/retour droites
arch = d.block("Archivée", None, "vert", 860, 440)
fin = d.end(1060, 440)

d.arrow(st, draft, sides=("right", "left"))
d.arrow(draft, active, label="activer")
d.arrow(active, paused, sides=("right", "left"), label="mettre en pause")
r = d.arrow(paused, active, sides=("left", "right"), label="reprendre")
r["label_at"] = (630, 262)
d.arrow(active, err, sides=("bottom", "top"), label="échec")
d.arrow(err, active, sides=("top", "bottom"), color="bleu", dashed=True, label="nouvel essai")
d.arrow(paused, arch, label="archiver")
d.arrow(arch, fin, sides=("right", "left"))
d.legend([("gris", "état initial"), ("bleu", "actif"), ("jaune", "en attente"), ("rouge", "erreur"),
          ("vert", "terminé")])
d.save()
