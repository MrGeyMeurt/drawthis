"""Tests de la description texte et du placement automatique, sans navigateur : python -m unittest discover tests"""
import os
import random
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["DRAWTHIS_CACHE"] = str(ROOT / "tests" / "absent")   # largeurs livrées, pas celles de la machine

import render  # noqa: E402
import spec  # noqa: E402

WORKFLOW = """workflow Alertes : cycle
début alarme = Alarme | toutes les 10 min
choix pause = Alertes en pause ?
étape recup = Récupération
fin fini = Terminé
alarme > pause
pause > fini : oui
pause > recup : non
recup > alarme : suivante"""


def scene(text):
    return spec.build(text).scene()


def texts(data):
    return [e["text"] for e in data["elements"] if e["type"] == "text"]


def fills(data):
    """{premier texte du bloc: couleur de fond}."""
    out = {}
    for e in data["elements"]:
        if e["type"] in render.SHAPES and e["groupIds"] and e["backgroundColor"] != "transparent":
            t = next((x["text"] for x in data["elements"] if x["type"] == "text" and x["groupIds"] == e["groupIds"]), None)
            out.setdefault(t, e["backgroundColor"])
    return out


class Lecture(unittest.TestCase):
    def refuse(self, text, message):
        with self.assertRaises(spec.SpecError) as c:
            scene(text)
        self.assertIn(message, str(c.exception))

    def test_erreurs_claires(self):
        self.refuse("diagramme X\nétape a = A", "première ligne")
        self.refuse("workflow X\nétape a = A\na > b", "ligne 3 : « b » n'est pas déclaré")
        self.refuse("workflow X\ntruc a = A", "rôle inconnu « truc »")
        self.refuse("workflow X\nétape a = A\nétape a = B", "déjà pris")
        self.refuse("infra X\ncadre z = Zone {\nservice a = A", "cadre non fermé")
        self.refuse("workflow X\nétape a = A {violette}", "attribut inconnu")

    def test_accents_et_alias(self):
        a = scene("séquence S\nacteur u = U\ncomposant b = B\nu > b : x")
        b = scene("sequence S\nactor u = U\ncomposant b = B\nu > b : x")
        self.assertEqual(texts(a), texts(b))

    def test_plusieurs_liens_par_ligne(self):
        doc = spec.parse("workflow X\nétape a = A\nétape b = B\nétape c = C\nfin d = D\na, b > c > d : fini")
        self.assertEqual([(l["a"], l["b"], l["label"]) for l in doc["links"]],
                         [("a", "c", None), ("b", "c", None), ("c", "d", "fini")])

    def test_reconnait_une_description(self):
        self.assertTrue(spec.is_spec(WORKFLOW))
        self.assertTrue(spec.is_spec("# commentaire\n\nSéquence Titre"))
        self.assertFalse(spec.is_spec("from kit import Diagram\nd = Diagram('x')"))


class Charte(unittest.TestCase):
    def test_couleurs_boucle_et_legende(self):
        data = scene(WORKFLOW)
        f = fills(data)
        self.assertEqual((f["Alarme"], f["Récupération"], f["Terminé"]), ("#e9ecef", "#a5d8ff", "#b2f2bb"))
        self.assertEqual(f["Alertes\nen pause ?"], "#ffec99")          # question coupée, « ? » jamais seul
        back = [e for e in data["elements"] if e["type"] == "arrow" and e["strokeStyle"] == "dashed"]
        self.assertEqual([e["strokeColor"] for e in back], ["#1971c2"])
        self.assertLessEqual({"déclencheur", "étape", "décision", "fin", "boucle"}, set(texts(data)))

    def test_infra_service_violet_et_reseaux(self):
        data = scene("infra H\nappareil pc = PC\ncadre srv = Serveur {\nservice a = A\ndisque d = SSD {rouge non chiffré}\n}\n"
                     "pc ~> srv : VPN {bleu}")
        f = fills(data)
        self.assertEqual((f["A"], f["SSD"], f["non chiffré"]), ("#d0bfff", "#a5d8ff", "#ffc9c9"))
        self.assertEqual(texts(data).count("VPN"), 2)                   # sur le lien et en légende

    def test_bloc_recolore_nomme_en_legende(self):
        t = texts(scene("cycle Article\ninitial a = Brouillon\nterminé b = Publié\nterminé c = Abandonné {rouge}\n"
                        "légende rouge = abandon\na > b\na > c"))
        self.assertIn("abandon", t)

    def test_options(self):
        t = texts(scene("workflow Order {en, sans date}\ndébut a = A\nfin b = B\na > b\nb > a"))
        self.assertIn("loop", t)
        self.assertFalse(any(s.startswith("Updated") for s in t))
        self.assertNotIn("T", texts(scene("workflow T {sans titre}\nétape a = A")))
        self.assertEqual(scene("cycle T {classique}\nactif a = A")["x-diagram"]["style"], "classique")

    def test_cycle_points_de_debut_et_de_fin(self):
        data = scene("cycle T\ninitial a = A\nactif b = B\nterminé c = C\na > b > c\nb > a")
        dots = [e for e in data["elements"] if e["type"] == "ellipse"]
        self.assertEqual(len(dots), 3)                                  # point plein + double cercle


class Placement(unittest.TestCase):
    def test_identique_d_une_fois_sur_l_autre(self):
        self.assertEqual(scene(WORKFLOW), scene(WORKFLOW))

    def test_aller_retour_en_traits_paralleles(self):
        data = scene("cycle T\nactif a = En cours\nattente b = En attente\na > b : suspendre\nb > a : reprendre")
        arrows = [e for e in data["elements"] if e["type"] == "arrow"]
        self.assertEqual([len(e["points"]) for e in arrows], [2, 2])
        self.assertEqual(render.validate(data), ([], []))

    def test_aucun_intrus_dans_un_cadre(self):
        data = scene("architecture T\nclient w = Web\ncadre Serveur {\nservice a = API\ndonnées d = Base\n}\nexterne x = Externe\n"
                     "w > a > d\na > x")
        frame = next(e for e in data["elements"] if e["type"] == "rectangle" and e["strokeStyle"] == "dashed")
        inside = [t["text"] for t in data["elements"] if t["type"] == "text"
                  and frame["x"] < t["x"] < frame["x"] + frame["width"] and frame["y"] < t["y"] < frame["y"] + frame["height"]]
        self.assertEqual(set(inside), {"API", "Base", "Serveur"})

    def middle(self, text):
        """{premier texte du bloc: centre}."""
        out, data = {}, scene(text)
        for e in data["elements"]:
            if e["type"] in render.SHAPES and e["groupIds"]:
                t = next((x["text"] for x in data["elements"] if x["type"] == "text" and x["groupIds"] == e["groupIds"]), None)
                out.setdefault(t, (e["x"] + e["width"] / 2, e["y"] + e["height"] / 2))
        return out

    def test_donnees_partagees_entre_les_deux_services(self):
        at = self.middle("""architecture Transcriptions
client c = Client
service api = API
données s3 = Audio
données pg = Jobs
données file = File
service w = Worker
externe mail = Postmark
c > api : envoie un fichier
api > s3 : dépose l'audio
api > pg : crée le job
api > file : ajoute le job
w > file : retire le job
w > s3 : lit l'audio
w > pg : écrit le texte
w > mail : envoie le texte""")
        middle = [at[t][0] for t in ("Audio", "Jobs", "File")]
        self.assertTrue(at["API"][0] < min(middle) and max(middle) < at["Worker"][0], at)

    def test_flux_principal_d_un_cycle_sur_une_ligne(self):
        at = self.middle("""cycle Ticket
initial a = Nouveau
actif b = Assigné
actif c = En cours
attente d = En attente
actif e = Résolu
terminé f = Fermé
a > b : assigner
b > c : commencer
c > d : demander une précision
d > c : réponse reçue
c > e : résoudre
e > f : confirmer
e > c : rouvrir""")
        self.assertEqual(1, len({round(at[t][1]) for t in ("Nouveau", "Assigné", "En cours", "Résolu", "Fermé")}), at)

    def test_lien_depuis_un_cadre_suit_le_flux(self):
        at = self.middle("""workflow Note de frais
début a = Dépôt
choix m = Plus de 500 € ?
cadre v = Validation {
étape d = Directeur
étape r = Responsable
}
choix ok = Acceptée ?
fin refus = Refusée
fin fini = Virement
a > m
m > d : oui
m > r : non
v > ok
ok > refus : non
ok > fini : oui""")
        ys = [at[t][1] for t in ("Dépôt", "Directeur", "Acceptée ?", "Virement")]
        self.assertEqual(sorted(ys), ys, at)

    def test_long_cycle_en_hauteur_et_un_point_par_etat_final(self):
        states = ["initial a = Créé"] + [f"actif {i} = Étape {i}" for i in "bcdef"] + ["terminé g = Livré", "terminé h = Retourné"]
        data = scene("\n".join(["cycle Colis", *states, "a > b > c > d > e > f > g", "f > h"]))
        self.assertGreater(data["elements"][-1]["y"] - data["elements"][0]["y"], 500)
        dots = [e for e in data["elements"] if e["type"] == "ellipse" and e["backgroundColor"] != "transparent"]
        self.assertEqual(3, len(dots))                   # un départ, deux arrivées

    def test_trait_sans_fleche(self):
        arrows = [e for e in scene("infra R\npasserelle s = Switch\nappareil p = PC\ns -- p")["elements"] if e["type"] == "arrow"]
        self.assertEqual([None], [e["endArrowhead"] for e in arrows])

    def test_nom_de_cadre_jamais_barre_par_une_fleche(self):
        data = scene("architecture T\ncadre serveur = Serveur {\nservice api = API | FastAPI\ndonnées base = Base\ndonnées file = File\n"
                     "service notif = Notifications | Celery\n}\ncadre externes = Services externes {\nexterne gcal = Google Calendar\n"
                     "externe sms = Service SMS | Twilio\n}\napi > base : lit et écrit\napi > file : pousse\nnotif > file : consomme\n"
                     "notif > sms : envoie les SMS\napi > gcal : synchronise")
        self.assertEqual(render.validate(data), ([], []))

    def test_exemples_de_la_documentation(self):
        """Les descriptions montrées dans SKILL.md se dessinent sans avertissement."""
        block = re.search(r"<<'FIN'\n(.*?)\nFIN", (ROOT / "SKILL.md").read_text(encoding="utf-8"), re.S).group(1)
        self.assertEqual(render.validate(scene(block)), ([], []))

    def test_schemas_tires_au_hasard(self):
        """Quel que soit le graphe : ni erreur, ni bloc chevauché, ni texte posé sur un trait."""
        for seed in range(40):
            r = random.Random(seed)
            n = r.randint(4, 12)
            lines = ["workflow Essai" if seed % 2 else "architecture Essai"]
            role = "étape" if seed % 2 else "service"
            for i in range(n):
                if not seed % 2 and i == n // 2:
                    lines.append("cadre Zone {")
                lines.append(f"{role} n{i} = Bloc numéro {i}")
            if not seed % 2:
                lines.append("}")
            pairs = {(r.randint(max(0, k - 3), k - 1), k) for k in range(1, n)} | {tuple(r.sample(range(n), 2)) for _ in range(2)}
            lines += [f"n{a} > n{b}" + (" : libellé" if r.random() < 0.4 else "") for a, b in sorted(pairs)]
            with self.subTest(seed):
                errors, warnings = render.validate(scene("\n".join(lines)))
                self.assertEqual(errors + [w for w in warnings if "se croisent" not in w], [])


class Sequence(unittest.TestCase):
    def test_reponse_cadre_et_activation(self):
        data = scene("séquence T\nacteur u = U\ncomposant api = API\nstockage b = Base\nu > api : GET\nloop chaque page {\n"
                     "api > b : SELECT\nb ~> api : lignes\n}\napi ~> u : JSON")
        arrows = [e for e in data["elements"] if e["type"] == "arrow"]
        self.assertEqual([e["strokeStyle"] for e in arrows], ["solid", "solid", "dashed", "dashed"])
        self.assertIn("[chaque page]", texts(data))
        bars = [e for e in data["elements"] if e["type"] == "rectangle" and e["width"] == 14]
        self.assertEqual(len(bars), 1)                                  # l'API seulement
        self.assertEqual(render.validate(data), ([], []))


class Structure(unittest.TestCase):
    def test_matrice(self):
        data = scene("matrice T\nretiré Suivi = Tableur\ngardé Tests = Manuels | avant release")
        self.assertLessEqual({"Retiré", "Inchangé", "Aujourd'hui", "Cible"}, set(texts(data)))
        self.assertEqual(render.validate(data), ([], []))

    def test_zones_de_meme_largeur(self):
        data = scene("structure T\ncadre fichier {\nzone A = court\nzone B = une feuille nettement plus longue que l'autre\n}")
        zones = [e["width"] for e in data["elements"] if e["type"] == "rectangle" and e["groupIds"] and e["width"] > 350]
        self.assertEqual(len(set(zones[::2])), 1)


if __name__ == "__main__":
    unittest.main()
