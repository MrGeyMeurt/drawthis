"""Tests du placement dans kit.py, sans navigateur : python -m unittest discover tests"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["DRAWTHIS_CACHE"] = str(ROOT / "tests" / "absent")   # largeurs livrées, pas celles de la machine

from kit import Diagram  # noqa: E402
from render import segments, validate  # noqa: E402


def scene(d):
    with tempfile.TemporaryDirectory() as tmp:
        return json.loads(d.save(Path(tmp) / "s.excalidraw").read_text(encoding="utf-8"))


def texts(data):
    return {e["text"]: e for e in data["elements"] if e["type"] == "text"}


class Date(unittest.TestCase):
    def textes(self, **kw):
        d = Diagram("Titre", subtitle="Sous-titre", **kw)
        d.block("A", None, "bleu", 0, 0)
        return list(texts(scene(d)))

    def test_date_false_garde_titre_et_sous_titre(self):
        self.assertEqual(self.textes(date=False), ["A", "Titre", "Sous-titre"])

    def test_date_par_defaut_et_imposee(self):
        self.assertTrue(self.textes()[-1].startswith("Mis à jour le "))
        self.assertEqual(self.textes(date="1er janv. 2026")[-1], "Mis à jour le 1er janv. 2026")


class NomDuCadre(unittest.TestCase):
    def test_quatre_coins(self):
        for pos in ("top-left", "top-right", "bottom-left", "bottom-right"):
            with self.subTest(pos):
                d = Diagram("T")
                b = d.block("A", None, "bleu", 0, 0, w=300)
                c = d.container("Cadre", [b], label_pos=pos)
                t = texts(scene(d))["Cadre"]
                haut, gauche = t["y"] + t["height"] / 2 < c.cy, t["x"] + t["width"] / 2 < c.cx
                self.assertEqual((haut, gauche), (pos.startswith("top"), pos.endswith("left")))
                self.assertTrue(c.left < t["x"] and t["x"] + t["width"] < c.right)
                self.assertTrue(c.top < t["y"] and t["y"] + t["height"] < c.bottom)
                self.assertTrue(t["y"] + t["height"] <= b.top or t["y"] >= b.bottom)   # pas sur le bloc

    def test_position_inconnue(self):
        with self.assertRaises(ValueError):
            Diagram("T").container("Cadre", box=(0, 0, 200, 200), label_pos="haut")


class PointDuBord(unittest.TestCase):
    def test_formes(self):
        d = Diagram("T")
        dec = d.block("Choix ?", None, "jaune", 0, 0, shape="diamond")
        self.assertEqual(d.point(dec, "bottom-right"), (dec.w / 4, dec.h / 4))
        ell = d.block("Début", None, "gris", 0, 0, shape="ellipse")
        x, y = d.point(ell, "top-left")
        self.assertAlmostEqual((x / (ell.w / 2)) ** 2 + (y / (ell.h / 2)) ** 2, 1)
        self.assertTrue(x < 0 and y < 0)
        rect = d.block("A", None, "bleu", 0, 0)
        self.assertEqual(d.point(rect, "top-right"), (rect.right, rect.top))
        cyl = d.block("Base", None, "violet", 0, 0, shape="cylinder")
        x, y = d.point(cyl, "bottom-left")
        self.assertAlmostEqual((x / (cyl.w / 2)) ** 2 + ((y - cyl.bottom + 16) / 16) ** 2, 1)

    def test_bords_simples(self):
        d = Diagram("T")
        b = d.block("A", None, "bleu", 0, 0)
        self.assertEqual(d.point(b, "right"), b.side_point("right"))


class OrdreDesArrivees(unittest.TestCase):
    def test_coudes_sans_croisement(self):
        # B est plus bas mais part de plus loin : l'ordre par hauteur ferait couper la flèche de A
        d = Diagram("T")
        cible = d.block("Cible", None, "vert", 900, 0)
        d.arrow(d.block("A", None, "bleu", 350, 300), cible, sides=("right", "left"))
        d.arrow(d.block("B", None, "bleu", -500, 450), cible, sides=("right", "left"))
        self.assertEqual(validate(scene(d)), ([], []))

    def test_via_reste_a_angle_droit(self):
        d = Diagram("T")
        cible = d.block("Cible", None, "vert", 600, 0)
        a, b = d.block("A", None, "bleu", 200, 0), d.block("B", None, "bleu", 600, 300)
        d.arrow(a, cible, sides=("right", "left"))
        d.arrow(b, cible, sides=("left", "left"), via=[(400, b.cy), (400, cible.cy)])
        data = scene(d)
        retour = [e for e in data["elements"] if e["type"] == "arrow"][1]
        for (x1, y1), (x2, y2) in segments(retour):
            self.assertTrue(abs(x1 - x2) < 0.1 or abs(y1 - y2) < 0.1, retour["points"])
        self.assertEqual(validate(data), ([], []))


if __name__ == "__main__":
    unittest.main()
