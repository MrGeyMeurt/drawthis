"""Schémas de référence : un changement ne déplace aucun schéma existant et ne ralentit pas le skill. Sans navigateur.
Changement voulu : python tests/test_references.py --write, puis relire ce qui a bougé dans references.json."""
import json
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["DRAWTHIS_CACHE"] = str(ROOT / "tests" / "absent")   # largeurs livrées, pas celles de la machine

import render  # noqa: E402
import spec  # noqa: E402

STORE = ROOT / "tests" / "references.json"
SPECS = sorted((ROOT / "tests" / "references").glob("*.txt"))
SOURCES = SPECS + sorted((ROOT / "examples").glob("*.gen.py"))
HIDDEN = {"id", "seed", "groupIds", "boundElements", "containerId", "startBinding", "endBinding", "originalText"}
USUAL = {"angle": 0, "fillStyle": "solid", "opacity": 100, "roughness": 1, "strokeWidth": 1, "strokeStyle": "solid", "roundness": None,
         "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "isDeleted": False, "locked": False, "fontFamily": 5,
         "verticalAlign": "top", "lineHeight": 1.25, "autoResize": True, "startArrowhead": None, "endArrowhead": "arrow"}
DATE = ("Mis à jour le ", "Updated ")
MAX_SECONDS, MAX_SKILL = 1, 13_500


def rounded(v):
    if isinstance(v, list):
        return [rounded(x) for x in v]
    return round(v) if isinstance(v, float) else v


def drawn(data):
    """Ce qui se voit d'un schéma : ses éléments, sans identifiants, valeurs habituelles ni date du jour."""
    return [{k: v if k in USUAL else rounded(v) for k, v in e.items() if k not in HIDDEN and not (k in USUAL and v == USUAL[k])}
            for e in data["elements"] if not str(e.get("text", "")).startswith(DATE)]


def same(a, b):
    """Égaux, à 1 px près."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(same, a, b))
    if type(a) is type(b) is int:
        return abs(a - b) <= 1
    return a == b


def dump(scenes):
    """Un élément par ligne, pour un diff lisible."""
    return "{\n" + ",\n".join(f"{json.dumps(name)}: [\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in els) + "\n]"
                              for name, els in scenes.items()) + "\n}\n"


class References(unittest.TestCase):
    def test_aucun_schema_ne_bouge(self):
        stored = json.loads(STORE.read_text(encoding="utf-8"))
        self.assertEqual(sorted(stored), sorted(f.name for f in SOURCES), "schéma ajouté ou retiré : relancer avec --write")
        for f in SOURCES:
            with self.subTest(f.name):
                before, now = stored[f.name], drawn(render.load_scene(f)[0])
                for a, b in zip(before, now):
                    if not same(a, b):
                        self.fail(f"{f.name} a bougé.\n  avant : {a}\n  après : {b}")
                self.assertEqual(len(before), len(now), "nombre d'éléments")

    def test_descriptions_sans_avertissement(self):
        for f in SPECS:
            with self.subTest(f.name):
                self.assertEqual(render.validate(render.load_scene(f)[0]), ([], []))


class Plafonds(unittest.TestCase):
    def test_placement_rapide(self):
        for f in SPECS:
            text, times = f.read_text(encoding="utf-8"), []
            for _ in range(3):
                start = time.perf_counter()
                spec.build(text).scene()
                times.append(time.perf_counter() - start)
            self.assertLess(min(times), MAX_SECONDS, f.name)

    def test_skill_court(self):
        """SKILL.md est relu à chaque schéma : le détail d'un type rare va dans references/."""
        self.assertLessEqual(len((ROOT / "SKILL.md").read_text(encoding="utf-8").encode()), MAX_SKILL)


if __name__ == "__main__":
    if "--write" in sys.argv:
        STORE.write_bytes(dump({f.name: drawn(render.load_scene(f)[0]) for f in SOURCES}).encode())      # octets : même fin de ligne sous Windows
    else:
        unittest.main()
