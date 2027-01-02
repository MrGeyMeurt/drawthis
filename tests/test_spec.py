"""Tests de la description texte et du placement automatique, sans navigateur : python -m unittest discover tests"""
import colorsys
import os
import random
import re
import sys
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["DRAWTHIS_CACHE"] = str(ROOT / "tests" / "absent")   # largeurs livrées, pas celles de la machine

import kit  # noqa: E402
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
recup > alarme : suivante
plan {
alarme .
pause  fini
recup  .
}"""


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
        self.refuse("workflow X\nétape a = A {violette}\nplan {\na\n}", "attribut inconnu")
        self.refuse("workflow X {sans legend}\nétape a = A", "option inconnue « sans legend »")
        self.refuse("workflow X {date}\nétape a = A", "option inconnue « date »")
        self.refuse("workflow X {diapo, a4}\nétape a = A", "un seul support")
        self.refuse("workflow X {sans légende}\nétape a = A\nlégende bleu = tâche", "ligne 3 : « légende … » sans effet")

    def test_accents_et_alias(self):
        a = scene("séquence S\nacteur u = U\ncomposant b = B\nu > b : x")
        b = scene("sequence S\nactor u = U\ncomposant b = B\nu > b : x")
        self.assertEqual(texts(a), texts(b))

    def test_plusieurs_liens_par_ligne(self):
        doc = spec.parse("workflow X\nétape a = A\nétape b = B\nétape c = C\nfin d = D\na, b > c > d : fini")
        self.assertEqual([(l["a"], l["b"], l["label"]) for l in doc["links"]],
                         [("a", "c", None), ("b", "c", None), ("c", "d", "fini")])

    def test_attribut_lu_ou_qu_il_soit(self):
        """Avant le détail, après l'identifiant ou avant le libellé d'un lien : comme en fin de ligne."""
        def read(block, link="b > c : refus"):
            doc = spec.parse(f"workflow T\n{block}\nfin c = C\n{link}")
            return doc["nodes"][0], doc["links"][0]
        end = read("fin b = Annulée | 3 refus {rouge, prévu}")
        for line in ("fin b = Annulée {rouge, prévu} | 3 refus", "fin b = Annulée{rouge}| 3 refus {prévu}", "fin b {rouge} {prévu} = Annulée | 3 refus"):
            self.assertEqual(read(line), end, line)
        self.assertEqual(read("fin b = B {vert payé, puis rendu} | 3 refus"), read("fin b = B | 3 refus {vert payé, puis rendu}"))
        self.assertEqual(read("fin b = B", "b > c {rouge} : refus"), read("fin b = B", "b > c : refus {rouge}"))
        self.refuse("workflow T\nfin b = B {vert payé} | 3 refus {rose}\nplan {\nb\n}", "attribut inconnu « rose »")

    def test_accolades_du_texte_gardees(self):
        doc = spec.parse("workflow T\nétape b = GET /{id} | lit /{vert}/x et {nom}, trié\nfin c = C\nb > c : PUT /{id} puis lit")
        self.assertEqual([doc["nodes"][0][k] for k in ("title", "sub", "attrs")], ["GET /{id}", "lit /{vert}/x et {nom}, trié", []])
        self.assertEqual(doc["links"][0]["label"], "PUT /{id} puis lit")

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
                     "pc ~> srv : VPN {bleu}\nplan {\npc a d\n}")
        f = fills(data)
        self.assertEqual((f["A"], f["SSD"], f["non chiffré"]), ("#d0bfff", "#a5d8ff", "#ffc9c9"))
        self.assertEqual(texts(data).count("VPN"), 2)                   # sur le lien et en légende

    def test_bloc_recolore_nomme_en_legende(self):
        t = texts(scene("cycle Article\ninitial a = Brouillon\nterminé b = Publié\nterminé c = Abandonné {rouge}\n"
                        "légende rouge = abandon\na > b\na > c\nplan {\na b\nc .\n}"))
        self.assertIn("abandon", t)

    def test_options(self):
        t = texts(scene("workflow Order {en, sans date}\ndébut a = A\nfin b = B\na > b\nb > a\nplan {\na\nb\n}"))
        self.assertIn("loop", t)
        self.assertFalse(any(s.startswith("Updated") for s in t))
        self.assertNotIn("T", texts(scene("workflow T {sans titre}\nétape a = A\nplan {\na\n}")))
        self.assertEqual(scene("cycle T {classique}\nactif a = A\nplan {\na\n}")["x-diagram"]["style"], "classique")
        self.assertIn("Updated Dec 3, 2026", texts(scene("workflow T {en, date Dec 3, 2026}\nétape a = A\nplan {\na\n}")))

    def test_sans_legende(self):
        """Tous les types qui en ont une ; la date, elle, reste."""
        for text, name in ((WORKFLOW, "étape"), ("matrice T\ngardé A = b", "gardé"),
                           ("séquence T\nacteur u = U\ncomposant a = A\nstockage b = B\nu > a : x\na > b : y\nb ~> a : z", "appel")):
            head, body = text.split("\n", 1)
            self.assertIn(name, texts(scene(text)))
            data = scene(f"{head} {{sans légende}}\n{body}")
            self.assertNotIn(name, texts(data))
            self.assertTrue(texts(data)[-1].startswith("Mis à jour le "))
            self.assertEqual(render.validate(data), ([], []))


class Palette(unittest.TestCase):
    """Couleurs d'une charte à la place de celles d'origine."""
    ERREUR = WORKFLOW.replace("fin fini = Terminé", "fin fini = Terminé\nerreur ko = Panne").replace("recup  .", "recup  ko").replace(
        "pause > recup : non", "pause > recup : non\nrecup > ko")
    ARCHI = "architecture T\nclient c = Client\nservice a = API\ndonnées d = Base\nc > a > d\nplan {\nc a d\n}"

    def brand(self, text, palette):
        return scene(text.replace("\n", f"\npalette {palette}\n", 1))

    def test_blocs_liens_et_zones_recolores(self):
        data = self.brand(WORKFLOW, "bleu=#3b5bdb")
        fond, trait, zone, leaf = kit.brand("#3b5bdb")
        self.assertEqual(fills(data)["Récupération"], fond)
        self.assertEqual(fills(data)["Terminé"], "#b2f2bb")                   # non cité : couleur d'origine
        self.assertEqual([e["strokeColor"] for e in data["elements"] if e.get("text") == "suivante"], [trait])     # libellé de la boucle
        self.assertEqual(render.validate(data), ([], []))
        st = self.brand("structure T\ncadre c {\nzone bleu A = a\n}", "bleu=#3b5bdb")
        self.assertLessEqual({zone, leaf}, {e["backgroundColor"] for e in st["elements"]})
        self.assertEqual(render.validate(st), ([], []))

    def test_chaque_nom_et_sa_legende(self):
        """Les 5 noms remplaçables changent le dessin et la légende avec lui."""
        text = "infra T\nservice a = A {bleu}\nservice b = B {violet}\nservice c = C {vert}\nservice d = D {gris}\na > b : VPN {orange}\n" + "".join(f"légende {c} = {c}\n" for c in ("bleu", "violet", "vert", "gris")) + "plan {\na b\nc d\n}"
        codes = {"bleu": "#0b7285", "violet": "#c2255c", "vert": "#5c940d", "gris": "#7c5e3c", "orange": "#5f3dc4"}
        els = self.brand(text, " ".join(f"{n}={c}" for n, c in codes.items()))["elements"]
        squares = [e["backgroundColor"] for e in els if e["type"] == "rectangle" and e["width"] == e["height"] == 24]
        self.assertEqual(sorted(squares), sorted(kit.brand(codes[n])[0] for n in ("bleu", "violet", "vert", "gris")))
        line = kit.brand(codes["orange"])[1]
        self.assertEqual({e["type"] for e in els if e["strokeColor"] == line}, {"arrow", "line", "text"})      # lien, légende, libellé

    def test_ligne_retiree_schema_d_origine(self):
        self.assertNotEqual(self.brand(WORKFLOW, "bleu=#3b5bdb vert=#0b7285"), scene(WORKFLOW))
        self.assertEqual(scene(WORKFLOW.replace("\n", "\n\n", 1)), scene(WORKFLOW))
        self.assertEqual(self.brand(WORKFLOW, ""), scene(WORKFLOW))              # dernière couleur retirée de la ligne

    def test_refus(self):
        for palette in ("rouge=#3b5bdb", "jaune=#3b5bdb", "noir=#3b5bdb", "rose=#c2255c", "bleu=#3b5", "bleu=indigo", "bleu=", "vert=#0b7285 {bleu}="):
            with self.assertRaises(spec.SpecError, msg=palette) as c:
                self.brand(WORKFLOW, palette.removesuffix("="))
            self.assertIn(f"ligne 2 : palette : « {palette.split()[-1]}", str(c.exception))
        with self.assertRaisesRegex(spec.SpecError, "ligne 2 : « bleu » déjà dans la palette"):
            self.brand(WORKFLOW, "bleu=#3b5bdb bleu=#0b7285")
        with self.assertRaises(ValueError):                                      # pareil depuis un générateur Python
            kit.Diagram("T", palette={"rouge": "#3b5bdb"})

    def test_ancien_generateur_qui_ajoute_une_couleur(self):
        d = kit.Diagram("T")
        with unittest.mock.patch.dict(kit.COLORS, rose=("#fcc2d7", "#c2255c")):
            self.assertEqual(d.block("A", None, "rose", 0, 0).cx, 0)

    def test_bloc_nomme_palette(self):
        """Un lien depuis un bloc de ce nom reste un lien."""
        for link in ("palette > a : pèse {bleu}", "palette ~> a", "palette -- a", "palette, a > b"):
            data = scene(f"infra T\nappareil palette = Palette\nservice a = A\nservice b = B\n{link}\nplan {{\npalette a b\n}}")
            self.assertTrue([e for e in data["elements"] if e["type"] == "arrow"], link)

    def test_toujours_lisible(self):
        """Du noir au jaune vif : sous-titre lisible sur le fond, trait et libellé lisibles sur blanc."""
        for c in "#000000 #ffffff #0a1a2f #1a1a1a #3b5bdb #0b7285 #c2255c #d50032 #ff6f61 #ff7a00 #ffd400 #4fc3f7 #00875a #cfe8ff #5e35b1 #b8860b".split():
            fond, trait, zone, leaf = kit.brand(c)
            for bg in (fond, zone, leaf):
                self.assertGreaterEqual(kit.contrast(kit.SUB, bg), 4.5, c)
            self.assertGreaterEqual(kit.contrast(trait, "#ffffff"), 3, c)

    def test_badge_vert_garde_son_sens(self):
        f = fills(self.brand("infra H\nservice a = A {vert chiffré}\nappareil b = B {vert}\nplan {\na b\n}", "vert=#c2255c violet=#0b7285"))
        self.assertEqual((f["chiffré"], f["B"]), ("#b2f2bb", kit.brand("#c2255c")[0]))

    def test_couleurs_trop_proches_seulement_si_les_deux_sont_la(self):
        near = lambda text, palette: [w for w in render.validate(self.brand(text, palette))[1] if "trop proches" in w]
        self.assertEqual(near(self.ERREUR, "bleu=#d50032"), ["couleurs trop proches : blocs bleu et rouge ; retirer bleu de la palette"])
        self.assertEqual(near(self.ARCHI, "bleu=#d50032"), [])                   # ni erreur ni décision
        self.assertIn("bleu et violet", near(self.ARCHI, "bleu=#0a66c2 violet=#1e88e5")[0])
        self.assertIn("bleu et vert", near(WORKFLOW, "bleu=#00875a")[0])
        self.assertEqual(near(WORKFLOW, "bleu=#0b7285"), [])                     # sarcelle et vert se distinguent
        badge = "infra H\nservice a = A {%s}\nappareil b = B\na > b\nplan {\na b\n}"
        self.assertIn("rouge et violet", near(badge % "rouge non chiffré", "violet=#d50032")[0])
        self.assertEqual(near(badge % "vert chiffré", "violet=#00875a"), [])     # un badge vert reste un bon point
        nets = "infra H\nappareil a = A\nservice b = B\nservice c = C\na > b : VPN {bleu}\na > c : LAN {orange}\nplan {\na b\n. c\n}"
        self.assertIn("liens bleu et orange", near(nets, "bleu=#0a66c2 orange=#0b6bcb")[0])
        self.assertIn("liens bleu et noir", near(nets.replace("{orange}", ""), "bleu=#0a1a2f")[0])
        self.assertEqual(near(WORKFLOW, "bleu=#0a1a2f"), [])                     # la boucle est en pointillés, les autres liens non
        self.assertIn("bleu et violet", near(self.ARCHI, "bleu=#3b5bdb violet=#748ffc")[0])      # traits différents, fonds pareils
        parts = "structure T\ncadre c {\nzone bleu A = a\nzone violet B = b\n}"
        self.assertIn("zones bleu et violet", near(parts, "bleu=#5e35b1 violet=#b39ddb")[0])
        self.assertIn("zones bleu et gris", near(parts.replace("violet", "gris"), "bleu=#0f172a")[0])
        self.assertEqual(near(parts.replace("violet", "gris"), "bleu=#5e35b1"), [])
        self.assertIn("bleu et rouge", near("infra T\nservice a = A {bleu en service}\nservice b = B {rouge en panne}\na > b\nplan {\na b\n}", "bleu=#d50032")[0])
        one = "infra T\nappareil a = A\nservice b = B\na > b\nplan {\na b\n}"
        self.assertEqual(near(one, "bleu=#3b5bdb violet=#3b5bdb"), [])           # même code, mais pas de bleu ici
        self.assertEqual(near(WORKFLOW, "bleu=#e8590c"), [])                     # l'orange des liens, mais pas de lien orange
        every = "infra T\n" + "\n".join(f"service {c} = {c} {{{c}}}" for c in ("gris", "blanc", "bleu", "violet", "jaune", "vert", "rouge"))
        every += "\ngris > blanc\nblanc > bleu {bleu}\nbleu > violet {orange}\njaune > vert {rouge}\nvert > rouge {vert}\nplan {\ngris blanc bleu violet\njaune vert rouge .\n}"
        self.assertEqual(near(every, "orange=#e8590c"), [])                      # aucune paire d'origine n'est signalée

    def test_palette_sans_effet(self):
        """Une charte qui ne change rien se dit, avec la couleur où la mettre."""
        seq = "séquence T\nacteur u = U\ncomposant a = A\nstockage b = B\nu > a : x\na > b : y"
        for text, palette, message in ((seq, "bleu=#3b5bdb", ["palette sans effet : rien en bleu dans ce schéma ; mettre la charte sur violet"]),
                                       (seq.replace("\nstockage b = B", "").replace("\na > b : y", ""), "violet=#3b5bdb",
                                        ["palette sans effet : rien en violet dans ce schéma ; retirer la ligne"]),
                                       (seq, "bleu=#3b5bdb violet=#0b7285", [])):
            self.assertEqual(render.validate(self.brand(text, palette))[1], message)


class ParZone(unittest.TestCase):
    """{par zone} : la couleur dit à quel cadre est le bloc."""
    TEXT = ("infra T {par zone}\ncadre a = Salon {\ncadre srv = Serveur {\nservice x = X {prévu}\n}\ndisque d = D\nmanque m = M\n}\n"
            "cadre b = Bureau {\nservice y = Y\nservice z = Z {vert}\npasserelle p = P\n}\nappareil h = Hors cadre\nx > y\n"
            "plan {\nx y p\nd z .\nm . h\n}")

    def test_familles(self):
        data = scene(self.TEXT)
        (cadre, blocs, donnees), (cadre2, blocs2, _) = kit.ZONES[:2]
        frames = [(e["backgroundColor"], e["strokeColor"]) for e in data["elements"] if e["type"] == "rectangle" and e["strokeStyle"] == "dashed" and e["width"] > 24 and not e["groupIds"]]
        self.assertEqual(sorted(frames), sorted([cadre, cadre2, ("#ffffff", cadre[1])]))      # le cadre intérieur reste blanc
        got = fills(data)
        self.assertEqual([got[t] for t in "XDMYZP"], [blocs[0], donnees[0], kit.COLORS["rouge"][0], blocs2[0], kit.COLORS["vert"][0], "#ffffff"])
        self.assertEqual(got["Hors cadre"], kit.COLORS["gris"][0])
        self.assertEqual([t for t in texts(data) if t in ("service", "appareil", "passerelle")], [])      # pas de rôle en légende
        self.assertIn("prévu", texts(data))
        self.assertEqual(render.validate(data), ([], []))

    def test_teintes_voisines_et_lisibles(self):
        """Ce qui rend l'ensemble agréable : fond et blocs de teintes proches, bord du cadre plus clair, texte lisible."""
        def hue(c):
            return colorsys.rgb_to_hsv(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0] * 360
        for (fill, edge), *inside in kit.ZONES:
            self.assertGreaterEqual(kit.contrast(kit.INK, fill), 7)
            for bg, line in inside:
                gap = abs(hue(edge) - hue(line))
                self.assertLess(min(gap, 360 - gap), 60, (edge, line))
                self.assertLess(kit.contrast(edge, "#ffffff"), kit.contrast(line, "#ffffff"), (edge, line))
                self.assertGreaterEqual(kit.contrast(kit.SUB, bg), 4.5, bg)

    def test_refus(self):
        many = "".join(f"cadre c{i} = C{i} {{\nservice s{i} = S\n}}\n" for i in range(7)) + "plan {\n" + " ".join(f"s{i}" for i in range(7)) + "\n}"
        for text in (WORKFLOW.replace("cycle\n", "cycle {par zone}\n", 1), "architecture T {par zone}\nservice x = X\nplan {\nx\n}", "architecture T {par zone}\n" + many,
                     self.TEXT.replace("\n", "\npalette bleu=#3b5bdb\n", 1), "séquence T {par zone}\nacteur u = U\ncomposant a = A\nu > a : x"):
            with self.assertRaisesRegex(spec.SpecError, "par zone", msg=text):
                spec.build(text)
        with self.assertRaisesRegex(spec.SpecError, "ligne 2.*par zone"):
            spec.build("architecture T\ncadre a = A {vert} {\nservice x = X\n}\nplan {\nx\n}")
        self.assertIn("Config {prod}", texts(scene("architecture T\ncadre a = Config {prod} {\nservice x = X\n}\nplan {\nx\n}")))      # accolades dans un nom


class Support(unittest.TestCase):
    """Taille du texte une fois le schéma posé sur une diapo, une page A4 ou un README."""

    def warn(self, opts, *rows, padding=40):
        head = WORKFLOW.split("plan {")[0].replace("\n", f" {{{opts}}}\n", 1)
        return render.validate(scene(head + "\n".join(["plan {", *rows, "}"])), padding)[1]

    def test_diapo_en_colonne_signalee_repliee_acceptee(self):
        w = self.warn("diapo, sans titre, sans date", "alarme .", "pause  .", "recup  .", ".      fini")
        self.assertEqual(len(w), 1, w)
        self.assertRegex(w[0], r"^diapo : texte affiché à \d+ px, 22 au moins ; le schéma fait \d+ × \d+, viser 1280 × 625 au plus$")
        self.assertEqual(self.warn("diapo, sans titre, sans date", "alarme pause recup", ".      fini  ."), [])

    def test_a4_et_readme(self):
        column, row = ("alarme .", "pause  fini", "recup  ."), ("alarme . pause . recup", ".  fini .  . .")
        self.assertEqual(self.warn("a4", *column) + self.warn("readme", *column) + self.warn("readme", *row), [])
        self.assertIn("viser 1102 × 1600 au plus", self.warn("a4", *row, padding=100)[0])

    def test_maximum_annonce_accepte(self):
        """Taille arrondie : un schéma à la taille conseillée passe, 10 % plus large non."""
        def box(support, w, h):
            e = {"id": "a", "type": "rectangle", "x": 0, "y": 0, "width": w - 80, "height": h - 80}
            return render.validate({"elements": [e], "x-diagram": {"support": support}})[1]
        for support, w, h in (("diapo", 1280, 625), ("a4", 1102, 1600), ("readme", 1328, 5000)):
            self.assertEqual(box(support, w, h), [])
            self.assertIn(f"viser {w}", box(support, w * 1.1, h)[0])

    def test_marges_comprises(self):
        row = "alarme pause recup fini",
        self.assertEqual([len(self.warn("a4", *row, padding=p)) for p in (0, 200)], [0, 1])

    def test_rien_sans_support(self):
        self.assertEqual(self.warn("sans titre", "alarme .", "pause  fini", "recup  ."), [])
        self.assertNotIn("support", scene(WORKFLOW)["x-diagram"])


class Plan(unittest.TestCase):
    """Le plan écrit dans la description, et ce qui est refusé."""

    def refuse(self, text, words):
        with self.assertRaises(spec.SpecError) as e:
            spec.build(text)
        for w in words:
            self.assertIn(w, str(e.exception))

    def test_plan_absent_ou_incomplet(self):
        head = "architecture T\nservice a = A\nservice b = B\na > b"
        self.refuse(head, ["plan manquant"])
        self.refuse(head + "\nplan {\na .\n}", ["il manque b"])
        self.refuse(head + "\nplan {\na b c\n}", ["c", "non déclaré"])
        self.refuse(head + "\nplan {\na a\nb a\n}", ["« a »", "rectangle"])

    def test_intrus_dans_un_cadre_refuse(self):
        self.refuse("infra T\ncadre pc = Portable {\ndisque a = A\nservice b = B\n}\nappareil papier = Copie papier\n"
                    "plan {\na papier\nb .\n. b\n}", ["rectangle"])
        self.refuse("infra T\ncadre pc = Portable {\ndisque a = A\nservice b = B\n}\nappareil papier = Copie papier\n"
                    "plan {\na papier\n. b\n}", ["papier", "Portable"])

    def test_cadres_qui_se_chevauchent_refuses(self):
        self.refuse("infra T\ncadre p = P {\nservice a = A\nservice b = B\n}\ncadre q = Q {\nservice c = C\nservice d = D\n}\n"
                    "plan {\na . c\n. d .\n. . b\n}", ["c, d", "P"])
        self.refuse("infra T\ncadre p = P {\nservice a = A\nservice b = B\n}\ncadre q = Q {\nservice c = C\nservice d = D\n}\n"
                    "plan {\n. c .\na . b\n. d .\n}", ["P", "Q", "chevauchent"])

    def test_lien_vers_son_propre_cadre_refuse(self):
        self.refuse("infra T\ncadre p = P {\nservice a = A\nservice b = B\n}\na > p\nplan {\na b\n}", ["cadre", "contient"])


class Placement(unittest.TestCase):
    def test_identique_d_une_fois_sur_l_autre(self):
        self.assertEqual(scene(WORKFLOW), scene(WORKFLOW))

    def boxes(self, text):
        """{titre du bloc: (gauche, haut, droite, bas)}, la scène étant sans avertissement."""
        out, data = {}, scene(text)
        self.assertEqual(render.validate(data), ([], []))
        for e in data["elements"]:
            if e["type"] in render.SHAPES and e["groupIds"]:
                t = next((x["text"] for x in data["elements"] if x["type"] == "text" and x["groupIds"] == e["groupIds"]), None)
                out.setdefault(t, (e["x"], e["y"], e["x"] + e["width"], e["y"] + e["height"]))
        self.arrows = [e for e in data["elements"] if e["type"] == "arrow"]
        self.data = data
        return out

    def test_aller_retour_en_traits_paralleles(self):
        self.boxes("cycle T\nactif a = En cours\nattente b = En attente\na > b : suspendre\nb > a : reprendre\nplan {\na b\n}")
        self.assertEqual([len(e["points"]) for e in self.arrows], [2, 2])

    def test_blocs_voisins_alignes_au_plus_pres_de_leur_texte(self):
        at = self.boxes("architecture T\nclient a = A\nservice b = Un titre bien plus long | avec son détail\nservice c = C\nservice d = D\n"
                        "a > b\nc > d\nplan {\na b\nc d\n}")
        a, b, c, d = at["A"], at["Un titre bien plus long"], at["C"], at["D"]
        self.assertEqual((a[0] + a[2], b[0] + b[2]), (c[0] + c[2], d[0] + d[2]))          # centrés l'un sous l'autre
        self.assertEqual([x[2] - x[0] for x in (a, c, d)], [spec.MIN_W] * 3)              # pas élargis par leur voisin
        self.assertEqual({len(e["points"]) for e in self.arrows}, {2})
        self.assertEqual([round(x[3] - x[1]) for x in (a, b, c, d)], [76, 76, 56, 56])   # même hauteur par rangée

    def test_largeurs_proches_rendues_egales(self):
        """Presque pareil se voit : une seule largeur, sauf pour un texte nettement plus long."""
        items = [spec.layout.Item(str(w), w, 76) for w in (120, 150, 158, 176, 260)]
        spec.layout.even_widths(items, 40)
        self.assertEqual([i.w for i in items], [120, 176, 176, 176, 260])

    def test_bloc_etire_cale_sur_ses_voisins(self):
        at = self.boxes("architecture T\nservice h = Bus\nservice a = Encodage des fichiers\nservice b = B\na > h\nb > h\nplan {\nh h\na b\n}")
        self.assertEqual((at["Bus"][0], at["Bus"][2]), (at["Encodage des fichiers"][0], at["B"][2]))

    def test_bloc_etire_reste_dans_ses_cases(self):
        """Relié à une seule de ses colonnes, plus étroite que son texte : il s'élargit à l'opposé de son voisin."""
        at = self.boxes("cycle T\nactif a = A\nactif b = Bloc | géré par une équipe entière\nactif c = C\nactif d = D\nb > c\nplan {\na b b b\n. c . d\n}")
        self.assertGreater(at["Bloc"][0], at["A"][2])

    def test_ecart_compte_depuis_le_bord_du_bloc(self):
        """Un voisin plus large dans la colonne n'allonge pas la flèche des autres rangées."""
        text = "architecture T\nservice a = A\nservice b = B\nservice c = Titre assez long\nservice d = Titre assez long aussi\na > b : lit les données\n"
        length = []
        for plan in ("plan {\na b\n}", "plan {\na b\nc d\n}"):
            self.boxes((text if "c" in plan else text.replace("service c = Titre assez long\nservice d = Titre assez long aussi\n", "")) + plan)
            length.append(self.arrows[0]["width"])
        self.assertAlmostEqual(length[0], length[1], delta=1)

    def test_blocs_etires_relies_la_ou_ils_s_etirent_le_moins(self):
        at = self.boxes("architecture T\nservice x = X\nservice d = D\nservice h = H\nservice e = E\nservice f = F\nx > d\nh > d\nh > e\nh > f\n"
                        "plan {\nx d . .\n. d h e\n. d h f\n}")
        self.assertAlmostEqual(at["D"][3], at["E"][3], delta=1)                            # pas plus bas que la première rangée de H
        at = self.boxes("architecture T\nclient a = A\nclient b = B\nclient c = C\nservice h = H\nservice k = K\nservice x = X\nservice y = Y\n"
                        "a > h\nb > h\nc > h\nh > k\nk > x\nk > y\nplan {\na b c\nh h h\nk k k\nx . y\n}")
        mid = [e["x"] for e in self.arrows if abs(e["x"] - (at["B"][0] + at["B"][2]) / 2) < 2]
        self.assertEqual(len(mid), 2)                                                      # à égalité : au milieu

    def test_ecarts_egaux_malgre_des_largeurs_differentes(self):
        at = self.boxes("infra T\nservice a = Home Assistant complet\nservice b = B\nservice c = C\ndisque d = Disque des sauvegardes\n"
                        "appareil e = E\nd > e\nplan {\na b c\n. . d\n. . e\n}")
        a, b, c = at["Home Assistant complet"], at["B"], at["C"]
        self.assertAlmostEqual(b[0] - a[2], c[0] - b[2], delta=1)

    def test_ecarts_egaux_aussi_en_hauteur(self):
        """Un disque plus haut dans la colonne d'à côté n'espace pas les blocs sans lien de la première colonne."""
        at = self.boxes("infra T\ncadre B {\nservice a = A\nservice b = B1\nservice c = C\nservice d = D\n}\ndisque e = E | un | deux\ndisque f = F\n"
                        "appareil g = G\nf > g\nplan {\na e .\nb . .\nc . .\nd f g\n}")
        col = [at[t] for t in ("A", "B1", "C", "D")]
        gaps = [y[1] - x[3] for x, y in zip(col, col[1:])]
        self.assertAlmostEqual(min(gaps), max(gaps), delta=1)

    def test_fleches_de_part_et_d_autre_d_un_cadre_alignees(self):
        """Elles s'arrêtent à ses bords : rien à éviter dedans."""
        self.boxes("infra T\nappareil a = A\ncadre B {\nservice x = X\nservice y = Y\n}\ndisque d = D\na > B\nB > d\n"
                   "plan {\na x d\na y d\n}")
        self.assertAlmostEqual(self.arrows[0]["y"], self.arrows[1]["y"], delta=1)

    def test_libelle_coupe_sans_point_median_en_bout_de_ligne(self):
        self.assertEqual(spec._wrap("SFTP · sous-compte", 10), "SFTP\nsous-compte")
        self.assertEqual(spec._wrap("SFTP · clé", 30), "SFTP · clé")

    def test_detour_plutot_qu_un_croisement(self):
        """« w > r » fait le tour par le bord libre au lieu de couper « h > q »."""
        self.boxes("workflow T\nchoix c = C ?\nchoix b = B ?\nétape s = S\nchoix p = P ?\nétape h = H\nétape q = Q\nétape w = W\nfin r = R\n"
                   "c > r : oui\nc > b : non\nb > s : oui\ns > r\nb > p : non\np > h : oui\nh > q\nq ~> r : plus tard\np > w : non\nw > r\n"
                   "plan {\nc . . r\nb s . .\np h q .\nw . . .\n}")

    def test_fin_repetee_dans_le_plan_ne_bloque_pas_les_fleches(self):
        """Une ellipse n'est jamais étirée : seul le milieu de ses cases est occupé."""
        self.boxes("workflow T\nchoix a = A ?\nchoix b = B ?\nchoix c = C ?\nfin r = R\na > r : oui\na > b : non\nb > r : oui\nb > c : non\nc > r : oui\n"
                   "plan {\na r\nb r\nc r\n}")
        self.assertEqual(sorted(len(e["points"]) for e in self.arrows), [2, 2, 2, 3, 3])      # b > r droit, les deux autres un seul coude

    def test_libelles_face_a_face_separes(self):
        """« envoie » à droite d'une flèche, « nouvelle photo » à gauche de la suivante : pas une seule phrase."""
        self.boxes("architecture T\nservice s = API\nexterne m = Mail\nia v = Vision\ns > m : envoie\ns > v : nouvelle photo\n"
                   "v ~> s : texte lu\nplan {\nm v\ns s\n}")
        t = {e["text"]: e for e in self.data["elements"] if e["type"] == "text"}
        self.assertGreater(t["nouvelle photo"]["x"] - t["envoie"]["x"] - t["envoie"]["width"], 15)

    def test_bloc_partage_etire_garde_les_fleches_droites(self):
        at = self.boxes("architecture T\nclient a = Capteurs\nclient b = Vannes\nservice hub = Broker\nservice c = Collecte\nservice d = Alertes\n"
                        "a > hub\nhub > b\nhub > c\nd > hub\nplan {\na hub c\nb hub d\n}")
        self.assertEqual({len(e["points"]) for e in self.arrows}, {2})
        self.assertEqual((at["Broker"][1], at["Broker"][3]), (at["Capteurs"][1], at["Vannes"][3]))

    def test_branches_reunies_sur_un_seul_tronc(self):
        self.boxes("workflow T\nchoix q = Express ?\nétape a = Rapide\nétape b = Normal\nchoix r = Livré ?\nfin z = Relance\nq > a : oui\nq > b : non\na, b > r\nr > z : non\n"
                   "plan {\nq a\nb .\nr z\n}")
        self.assertEqual(4, sum(e["endArrowhead"] == "arrow" for e in self.arrows))      # une seule pointe sur « Livré ? »

    def test_aller_retour_avec_une_decision(self):
        """Décision et étape reliées dans les deux sens : deux traits distincts, à la même distance du losange qu'un trait seul."""
        b = self.boxes("workflow T\nchoix c = Rendu ?\nétape r = Relance\nfin f = Fini\nc > f : oui\nc > r : non\nr > c : revérifier\n"
                   "plan {\nc r\nf .\n}")
        flat = [e["y"] for e in self.arrows if e["height"] < 1]
        self.assertEqual(len(flat), 2)
        self.assertGreater(abs(flat[0] - flat[1]), 15)
        self.assertGreater(min(e["x"] + min(p[0] for p in e["points"]) for e in self.arrows if e["height"] < 1), b["Rendu ?"][2] + 5)

    def test_point_de_fin_pres_de_son_etat(self):
        """Le double cercle reste à côté de son bloc, même dans une colonne large."""
        self.boxes("cycle T\ninitial d = Déposé avec un long nom\nactif e = En cours\nterminé x = Abandonné\nd > e\ne > x\n"
                   "plan {\nd . e\n. x .\n}")
        self.assertLess(max(e["width"] + e["height"] for e in self.arrows if e["points"][0][1] == e["points"][-1][1] and e["x"] < 0 or len(e["points"]) == 2 and e["width"] < 200), 100)

    def test_point_de_fin_en_face_du_milieu_d_un_bloc_etire(self):
        at = self.boxes("cycle T\ninitial a = A\nactif b = Relu par plusieurs personnes\nterminé r = Rejeté\na > r\nb > r\na > b : soumis\nplan {\nr r\na b\n}")
        dot = next(e for e in self.arrows if len(e["points"]) == 2 and e["y"] <= at["Rejeté"][1])
        self.assertAlmostEqual(dot["x"], (at["Rejeté"][0] + at["Rejeté"][2]) / 2, delta=1)

    def test_bloc_partage_en_barre_etroite(self):
        """Seul dans sa colonne et étiré en hauteur, un bloc garde la largeur de son texte."""
        b = self.boxes("architecture T\nclient a = Client au nom long\nclient b = Autre client\nservice s = API\ndonnées d = Base\n"
                       "a > s\nb > s\ns > d\nplan {\na s d\nb s .\n}")
        self.assertLess(b["API"][2] - b["API"][0], b["Autre client"][2] - b["Autre client"][0])
        self.assertGreater(b["API"][3] - b["API"][1], b["Autre client"][3] - b["Autre client"][1])

    def test_prevu_en_legende_comme_un_bloc(self):
        """« prévu » : une case en pointillés, pas un trait."""
        self.boxes("infra T\nservice a = A\nappareil b = B {prévu}\na -- b\nplan {\na b\n}")
        t = next(e for e in self.data["elements"] if e.get("text") == "prévu")
        self.assertTrue([e for e in self.data["elements"] if e["type"] == "rectangle" and e["width"] == 24
                         and e["strokeStyle"] == "dashed" and abs(e["x"] + 34 - t["x"]) < 1])

    def test_pairs_a_egale_distance(self):
        """Trois sources l'une sous l'autre : mêmes écarts, même si une flèche verticale passe à côté."""
        b = self.boxes("architecture T\nclient a = A\nclient b = B\nclient c = C\nservice x = X\nservice y = Y\nservice z = Z\n"
                       "a > x\nx > y\nb > y\nplan {\na x\nb y\nc z\n}")
        self.assertAlmostEqual(b["B"][1] - b["A"][3], b["C"][1] - b["B"][3], delta=1)

    def test_etape_d_une_boucle_non_etiree(self):
        """Une étape de boucle répétée sur deux rangées garde la taille d'un bloc ordinaire."""
        b = self.boxes("workflow T\nétape p = Proposition\nchoix c = Accepte ?\nétape r = Révision\nfin f = Signé\n"
                       "p > c\nc > f : oui\nc > r : négocie\nr > p\nplan {\np r\nc r\nf .\n}")
        self.assertAlmostEqual(b["Révision"][3] - b["Révision"][1], b["Proposition"][3] - b["Proposition"][1], delta=1)

    def test_bloc_etire_de_sa_premiere_a_sa_derniere_fleche(self):
        """Un bloc partagé ne dépasse pas les flèches qu'il reçoit."""
        b = self.boxes("architecture T\nservice s = S\nclient a = A\nclient b = B\nclient c = C\nclient d = D\n"
                       "a > s\nb > s\nplan {\na s .\nb s .\nc s d\n}")
        self.assertLess(b["S"][3], b["C"][3])

    def test_chaque_decision_garde_son_libelle(self):
        """Trois décisions vers la même fin : un tronc, mais « non » écrit à la sortie de chacune."""
        self.boxes("workflow T\nchoix a = Un ?\nchoix b = Deux ?\nchoix c = Trois ?\nfin x = Refus {rouge}\nfin y = Accord\n"
                   "a > b > c > y : oui\na, b, c > x : non\nplan {\na .\nb x\nc .\ny .\n}")
        self.assertEqual(3, texts(self.data).count("non"))

    def test_ecarts_reguliers_dans_une_grille_sans_lien(self):
        at = self.boxes("infra T\ncadre p = Perso {\n" + "\n".join(f"service {i} = Machine {i}" for i in "abcdef") + "\n}\nplan {\na b c\nd e f\n}")
        row = [at[f"Machine {i}"] for i in "abc"]
        self.assertAlmostEqual(row[1][0] - row[0][2], row[2][0] - row[1][2])
        self.assertLess(row[1][0] - row[0][2], 40)

    def test_cadres_noms_libelles_et_badges(self):
        """Schéma d'infra chargé : cadres voisins, blocs sans lien, badges avec virgule, légende d'un trait plein."""
        at = self.boxes("""infra Sauvegardes
légende >noir = câble
cadre pc = Portable {
disque plan = Plan critique | 7 dossiers {vert quotidien}
service outil = Outil | chiffre
disque films = Films {rouge un seul disque, aucune copie}
disque jeux = Jeux {jaune prévu}
service mdp = Mots de passe
}
cadre loin = Hébergeur {
stockage box = Boîte distante | dépôt chiffré
stockage snap = Instantanés {vert anti-effacement}
}
externe sonde = Sonde | quotidienne
appareil moi = Moi | e-mail
appareil papier = Copie papier | hors du PC
manque hors = Copie hors ligne | manquante
cadre ext = Disques externes {
stockage m = Photos
stockage t = Voyages
stockage x = Archives
}
cadre nas = NAS {
service ha = Domotique | sauvegarde chiffrée
}
plan > outil
outil ~> box : clé dédiée {orange}
box ~> snap : 05:00 UTC {orange}
outil ~> sonde : hook {bleu}
sonde ~> moi : 3 j sans succès, erreur {bleu}
mdp ~> papier : copie à la main {gris}
ha ~> box : sous-compte {orange}
plan {
plan   outil  box     sonde
films  jeux   snap    moi
.      mdp    papier  hors
m      t      x       ha
}""")
        self.assertIn("un seul disque, aucune copie", texts(self.data))
        self.assertIn("câble", texts(self.data))
        self.assertNotIn("prévu", [t for t in texts(self.data)][-6:])       # un trait gris n'est pas « prévu »
        frame = next(e for e in self.data["elements"] if e["type"] == "rectangle" and not e["groupIds"])
        self.assertGreater(at["Copie papier"][0], frame["x"] + frame["width"])

    def test_points_d_un_cycle_hors_du_plan(self):
        data = scene("cycle Colis\ninitial a = Créé\nactif b = En route\nterminé c = Livré\nterminé d = Retourné\na > b > c\nb > d\n"
                     "plan {\na b c\n. . d\n}")
        dots = [e for e in data["elements"] if e["type"] == "ellipse" and e["backgroundColor"] != "transparent"]
        self.assertEqual(3, len(dots))                   # un départ, deux arrivées
        self.assertEqual(render.validate(data), ([], []))

    def test_trait_sans_fleche(self):
        self.boxes("infra R\npasserelle s = Switch\nappareil p = PC\ns -- p\nplan {\ns p\n}")
        self.assertEqual([None], [e["endArrowhead"] for e in self.arrows])

    def test_post_it_a_sa_place(self):
        at = self.boxes("workflow T\nétape a = A\nétape b = B\nnote n > b = À revoir\na > b\nplan {\na .\nb n\n}")
        self.assertGreater(at["À revoir"][0], at["B"][2])

    def test_exemples_de_la_documentation(self):
        """Les descriptions montrées dans SKILL.md se dessinent sans avertissement."""
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for block in (re.search(r"<<'FIN'\n(.*?)\nFIN", text, re.S).group(1),
                      re.search(r"```\n(architecture .*?)\n```", text, re.S).group(1)):
            self.assertEqual(render.validate(scene(block)), ([], []))

    def test_schemas_tires_au_hasard(self):
        """Quels que soient le graphe et le plan : ni erreur, ni bloc chevauché, ni flèche à travers un bloc."""
        for seed in range(60):
            r = random.Random(seed)
            cols, rows = r.randint(2, 5), r.randint(2, 5)
            cells = [(c, y) for y in range(rows) for c in range(cols) if r.random() < 0.6][:14] or [(0, 0)]
            grid = [["."] * cols for _ in range(rows)]
            for k, (c, y) in enumerate(cells):
                grid[y][c] = f"n{k}"
                if c + 1 < cols and (c + 1, y) not in cells and r.random() < 0.3:
                    grid[y][c + 1] = f"n{k}"             # bloc étendu
            kind, role = r.choice([("workflow", "étape"), ("architecture", "données"), ("infra", "service"), ("cycle", "terminé")])
            lines = [f"{kind} Essai"]
            lines += [f"{role} n{k} = Bloc {'numéro ' * r.randint(0, 2)}{k}" + " {vert ok}" * (r.random() < 0.2) for k in range(len(cells))]
            n = len(cells)
            pairs = {tuple(r.sample(range(n), 2)) for _ in range(r.randint(0, n))} if n > 1 else ()
            lines += [f"n{a} > n{b}" + (" : libellé" if r.random() < 0.4 else "") for a, b in sorted(pairs)]
            lines += ["plan {"] + [" ".join(row) for row in grid] + ["}"]
            with self.subTest(seed):
                errors, warnings = render.validate(scene("\n".join(lines)))
                self.assertEqual(errors + [w for w in warnings if "chevauchement" in w or "traverse" in w or "trop large" in w], [])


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


    def test_cadres_imbriques_decales(self):
        """Un cadre déborde de ceux qu'il contient, des deux côtés, et du texte de son dernier participant."""
        data = scene("séquence T\nacteur u = U\ncomposant a = A\nstockage b = B\nu > a : x\nloop x {\na > b : lit\n"
                     "alt une condition nettement plus longue {\na > b : écrit\nsinon une autre condition, encore plus longue que la première\nb > b : vérifie toutes les contraintes\n}\n}")
        inner, outer = sorted((e for e in data["elements"] if e["type"] == "rectangle" and e["strokeStyle"] == "dashed"), key=lambda e: e["width"])
        self.assertGreaterEqual(inner["x"] - outer["x"], 10)
        self.assertGreaterEqual(outer["x"] + outer["width"] - inner["x"] - inner["width"], 10)
        t = next(e for e in data["elements"] if e.get("text") == "vérifie toutes les contraintes")
        self.assertLess(t["x"] + t["width"], inner["x"] + inner["width"])
        self.assertEqual(render.validate(data), ([], []))

    def test_activation_continue_a_travers_un_alt(self):
        data = scene("séquence T\nacteur u = U\ncomposant a = A\nstockage b = B\nu > a : x\na > b : lit\nalt vide {\na > b : crée\nsinon rempli\n"
                     "a > b : écrit\n}\na ~> u : fini")
        bar, = [e for e in data["elements"] if e["type"] == "rectangle" and e["width"] == 14]
        ys = [e["y"] for e in data["elements"] if e["type"] == "arrow"]
        self.assertTrue(bar["y"] <= min(ys) and max(ys) <= bar["y"] + bar["height"])

    def test_post_it_a_cote_de_sa_ligne_de_vie(self):
        data = scene("séquence T\ncomposant a = A\ncomposant b = B\na > b : un\nnote n > a = ici\nb > a : deux")
        t = next(e for e in data["elements"] if e.get("text") == "ici")
        one, two = [e["y"] for e in data["elements"] if e["type"] == "arrow"]
        a, b = [e["x"] for e in data["elements"] if e["type"] == "line"]
        self.assertTrue(one < t["y"] < two and a < t["x"] and t["x"] + t["width"] < b)


class RienIgnore(unittest.TestCase):
    """Ce qui est écrit est dessiné, ou refusé avec sa ligne : jamais avalé en silence."""
    def test_tout_est_dessine(self):
        for text in ("séquence Titre\nsous-titre = contexte\nacteur u = Usager | mobile\ncomposant a = API | en Go\nstockage b = Base | SQLite\n"
                     "légende violet = données\nu > a : appelle\nnote n > a = rappel\nloop tours {\na > a : calcule\na > b : lit\n}\nnote m = réserve",
                     "matrice Titre\nsous-titre = contexte\ncolonnes = Avant > Après\nlégende jaune = changé\nmodifié Doc = README | épars > Site | en ligne\n"
                     "note n = total",
                     "structure Titre\nsous-titre = contexte\ncolonne Gauche\ncadre boîte {\nzone gris Socle = feuille ; autre\n}\ntexte entre deux\nnote n = total"):
            words = re.findall(r"\w{3,}", re.sub(r"(?m)^(séquence|matrice|structure|sous-titre =|acteur \w|composant \w|stockage \w|légende \w+ =|colonnes =|colonne|"
                                                 r"modifié|cadre|zone gris|texte|note)", "", text))
            drawn = " ".join(texts(scene(text)))
            self.assertEqual([w for w in words if w not in drawn], [], text.split()[0])
            self.assertEqual(render.validate(scene(text)), ([], []))

    def test_le_reste_est_refuse(self):
        seq, mat, st = "séquence T\nacteur u = U\ncomposant a = A\nu > a : x\n", "matrice T\ngardé A = b\n", "structure T\nzone A = b\n"
        for text in (seq + "cadre c = C {\n}", seq + "service s = S {rouge}", seq + "u > a : y {bleu}", seq + "colonnes = a > b", seq + "légende rouge = x",
                     mat + "service s = S", mat + "a > b", mat + "cadre c {\n}", mat + "colonnes = seule", mat + "légende rouge = x", mat + "gardé C = d {rouge}",
                     mat + "gardé C = d {vert} | e > f", seq + "u > a : y {bleu} puis z",
                     mat + "note n > A = x", st + "service s = S", st + "a > b", st + "légende bleu = x", st + "zone B = c {bleu}",
                     WORKFLOW + "\nnote n = x {rouge}", WORKFLOW + "\ncolonnes = a > b"):
            with self.assertRaises(spec.SpecError, msg=text):
                spec.build(text)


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
