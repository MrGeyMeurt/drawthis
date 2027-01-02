"""Tests de render.py --check, sans navigateur : python -m unittest discover tests"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["DRAWTHIS_CACHE"] = str(ROOT / "tests" / "absent")   # largeurs livrées, pas celles de la machine

import json  # noqa: E402

from kit import Diagram, brand  # noqa: E402
import render  # noqa: E402
from render import load_scene, validate  # noqa: E402


def check(d):
    with tempfile.TemporaryDirectory() as tmp:
        errors, warnings = validate(json.loads(d.save(Path(tmp) / "s.excalidraw").read_text(encoding="utf-8")))
    assert not errors, errors
    return warnings


class Croisements(unittest.TestCase):
    def setUp(self):
        self.d = Diagram("Test", date="1er janv. 2026")

    def test_fleche_a_travers_un_post_it(self):
        a, b = self.d.block("A", None, "bleu", 0, 0), self.d.block("B", None, "bleu", 600, 0)
        self.d.note("remarque\nsur deux lignes", 240, -30)
        self.d.arrow(a, b)
        w = check(self.d)
        self.assertEqual(len(w), 1, w)
        self.assertIn("traverse « remarque sur deux lignes »", w[0])

    def test_deux_fleches_qui_se_croisent(self):
        self.d.arrow((0, 100), (400, 100))
        self.d.arrow((200, 0), (200, 300))
        w = check(self.d)
        self.assertEqual(len(w), 1, w)
        self.assertIn("se croisent", w[0])
        self.assertIn("(200, 100)", w[0])

    def test_ligne_de_rappel_sur_une_fleche(self):
        self.d.arrow((0, 100), (400, 100))
        self.d.leader((100, 0), (300, 200))
        w = check(self.d)
        self.assertEqual(len(w), 1, w)
        self.assertIn("ligne de rappel", w[0])

    def test_cas_permis(self):
        dec = self.d.block("Choix ?", None, "jaune", 0, 0, shape="diamond")
        n = self.d.note("cas rare", 400, 200)
        self.d.leader((n.left, n.cy), (dec.cx + dec.w / 4, dec.cy + dec.h / 4))   # vise le bord du losange
        self.d.arrow((-400, 200), (dec.cx - dec.w / 4, dec.cy + dec.h / 4))       # idem pour une flèche
        self.d.arrow((800, 0), (800, 400))
        self.d.arrow((600, 100), (800, 100))      # rejoint l'autre flèche sans la croiser
        self.assertEqual(check(self.d), [])


class Comptage(unittest.TestCase):
    def blocs(self, n):
        d = Diagram("Test", date="1er janv. 2026")
        for i in range(n):
            b = d.block(f"B{i}", None, "bleu", (i % 5) * 300, (i // 5) * 200)
            d.badge(b, "prévu", "jaune")
        for i in range(3):
            d.note("remarque\nsur deux lignes", i * 300, 900)
        return check(d)

    def test_post_it_et_badges_non_comptes(self):
        self.assertEqual(self.blocs(15), [])

    def test_trop_de_blocs(self):
        self.assertTrue(self.blocs(16)[0].startswith("16 blocs"))


class Exemples(unittest.TestCase):
    def test_aucun_avertissement(self):
        for f in sorted((ROOT / "examples").glob("*.gen.py")):
            with self.subTest(f.name):
                self.assertEqual(validate(load_scene(f)[0]), ([], []))


class Remplacement(unittest.TestCase):
    def test_sub_modifie_la_source_du_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "s.png"
            blank = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\0IEND\xaeB`\x82"
            png.write_bytes(render.png_add_text(blank, {render.GEN_KEY: "workflow T\nétape a = Avant\nfin b = B\na > b\nplan {\na\nb\n}"}))
            _, src = load_scene(png, [("étape a = Avant", "étape a = Après\nétape c = C"), ("a > b", "a > c > b"), ("a\nb", "a\nc\nb")])
            self.assertEqual(src, "workflow T\nétape a = Après\nétape c = C\nfin b = B\na > c > b\nplan {\na\nc\nb\n}")
            with self.assertRaises(SystemExit):
                load_scene(png, [("absent", "x")])

    def test_sans_legende_survit_a_une_mise_a_jour(self):
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "s.png"
            blank = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\0IEND\xaeB`\x82"
            src = "workflow T\ndébut d = D\nétape a = A\nchoix c = C ?\nfin b = B\nd > a > c > b\nplan {\nd\na\nc\nb\n}"
            for subs, shown in (([("étape a = A", "étape a = Après")], True), ([("workflow T", "workflow T {sans légende}")], False),
                                ([("étape a = A", "étape a = Après")], False)):
                png.write_bytes(render.png_add_text(blank, {render.GEN_KEY: src}))
                data, new = load_scene(png, subs)
                self.assertEqual("décision" in [e.get("text") for e in data["elements"]], shown)
                src = new.replace("étape a = Après", "étape a = A")

    def test_palette_survit_a_une_mise_a_jour(self):
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "s.png"
            blank = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\0IEND\xaeB`\x82"
            src = "workflow T\npalette bleu=#0b7285\nétape a = A\nplan {\na\n}"
            for subs, color in (([("étape a = A", "étape a = B")], brand("#0b7285")[0]), ([("palette bleu=#0b7285", "")], "#a5d8ff")):
                png.write_bytes(render.png_add_text(blank, {render.GEN_KEY: src}))
                data, _ = load_scene(png, subs)
                self.assertIn(color, [e["backgroundColor"] for e in data["elements"]])


class Support(unittest.TestCase):
    def test_marges_demandees_comptees(self):
        """--padding élargit le PNG, donc réduit le texte une fois affiché."""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "s.txt"
            src.write_text("workflow T {a4}\nétape a = A\nétape b = B\na > b\nplan {\na b\n}", encoding="utf-8")
            for padding, warned in (("40", False), ("600", True)):
                with mock.patch.object(sys, "argv", ["render.py", str(src), "--check", "--padding", padding]), \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    render.main()
                self.assertEqual("ATTENTION : a4" in out.getvalue(), warned)

    def test_support_inconnu_refuse(self):
        with self.assertRaises(ValueError):
            Diagram("T", support="A4")


class Remedes(unittest.TestCase):
    """SKILL.md renvoie aux messages du script : chacun dit quoi faire."""

    def test_pas_de_navigateur(self):
        with mock.patch.dict(os.environ), mock.patch.object(render.shutil, "which", lambda n: None), \
                mock.patch.object(render.Path, "exists", lambda p: False):
            os.environ.pop("DRAWTHIS_BROWSER", None)
            with self.assertRaisesRegex(SystemExit, "demander à l'utilisateur.*--browser"):
                render.find_browser()

    def test_bloque_par_le_sandbox(self):
        with mock.patch.object(render, "ThreadingHTTPServer", side_effect=OSError("interdit")):
            with self.assertRaisesRegex(SystemExit, "serveur local.*dangerouslyDisableSandbox"):
                render.Browser("navigateur", 0)
        muet = render.Browser.__new__(render.Browser)
        muet.wait, muet.ready, muet.done, muet.result = 0, mock.Mock(), mock.Mock(**{"wait.return_value": False}), {}
        with mock.patch.object(render.Browser, "_launch"), mock.patch.object(render.Browser, "close", return_value="sortie"):
            with self.assertRaisesRegex(SystemExit, "(?s)rien renvoyé.*dangerouslyDisableSandbox.*sortie"):
                muet.render({})

    def test_pas_d_internet(self):
        muet = render.Browser.__new__(render.Browser)
        muet.wait, muet.ready, muet.done, muet.result = 0, mock.Mock(), mock.Mock(**{"wait.return_value": True}), {"error": "esm.sh injoignable"}
        with mock.patch.object(render.Browser, "close", return_value=""):
            with self.assertRaisesRegex(SystemExit, "autoriser l'accès réseau"):
                muet.render({})

    def test_source_python_expliquee(self):
        png = (ROOT / "docs" / "diagrams" / "exemple-architecture.png").read_bytes()
        for source, explained in (("from kit import Diagram\nd = Diagram('T')", True), ("workflow T\nétape a = A", False)):
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "s.png"
                f.write_bytes(render.png_add_text(png, {render.GEN_KEY: source}))
                with mock.patch.object(sys, "argv", ["render.py", str(f), "--extract", "--out", str(Path(tmp) / "s.txt")]), \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    render.main()
                self.assertEqual("references/format-excalidraw.md" in out.getvalue(), explained)
                self.assertIn(source, out.getvalue())


class Profils(unittest.TestCase):
    def test_rendus_simultanes_ne_partagent_pas_de_profil(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(render, "cache_dir", lambda: Path(tmp)):
            a, lock_a = render.take_profile()
            b, lock_b = render.take_profile()
            self.assertNotEqual(a, b)
            lock_a.close()                       # rendu terminé : son profil resservira
            c, lock_c = render.take_profile()
            self.assertEqual(a, c)
            lock_b.close()
            lock_c.close()


if __name__ == "__main__":
    unittest.main()
