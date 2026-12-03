from kit import Diagram
d = Diagram("Recherche d'annonces")
user = d.actor("Utilisateur", 230, 120)
nav, api, base = d.participants(["Navigateur", "API", "Base"], y=128, x0=360, gap=110,
                                colors=["blanc", "blanc", "violet"])
d.lifelines([user, nav, api, base], 860)
d.message(user, nav, 300, "lance la recherche")
d.activation(api, 350, 640)
d.message(nav, api, 380, "GET /annonces", dx=7)
d.frame("loop", "chaque page", api, base, 420, 570)
d.message(api, base, 490, "SELECT page", dx=7)
d.message(base, api, 540, "lignes", reply=True, dx=7)
d.message(api, nav, 620, "JSON", reply=True, dx=7)
d.frame("opt", "nouvelles annonces", user, nav, 670, 780)
d.message(nav, user, 740, "notification")
d.legend([("gris", "acteur"), ("blanc", "composant"), ("violet", "stockage"),
          ("ligne", "noir", False, "appel"), ("ligne", "noir", True, "réponse")])
d.save()
