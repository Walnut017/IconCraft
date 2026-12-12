import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from importlib.util import find_spec

from iconcraft.catalog import Catalog, DATA, Problem, FAMILIES
from iconcraft.search import rank, ALIASES
from iconcraft.review import compare, score, PROFILES, AXES


class Review(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cat = Catalog()
        self.brief = json.loads((DATA.parent/"examples/brief.json").read_bytes())

    def test_aliases(self):
        for phrase, target in ALIASES.items():
            for family in FAMILIES:
                hit = rank(self.cat, phrase, family)
                self.assertEqual(hit["candidates"][0]["label"], target)
                self.assertEqual(hit["status"], "MATCH")

    def test_conflicts(self):
        for word in ("不回收","未通过验收","车网互动","源网荷储","资产处置","处置"):
            self.assertFalse(rank(self.cat,word,domain="金融资产")["candidates"])

    @skipUnless(find_spec("resvg_py"),"optional renderer")
    def test_sizes(self):
        for medium, width in zip(PROFILES,(1600,390,2126)):
            out = self.root/medium
            compare(self.cat,self.brief,medium,out,True)
            for letter in "AB":
                raw = (out/(letter+".png")).read_bytes()
                self.assertEqual(int.from_bytes(raw[16:20],"big"),width)
                self.assertNotIn(b"outline/",(out/(letter+".svg")).read_bytes())

    def pair(self, color="#164D82"):
        out = self.root/"pair"
        compare(self.cat,dict(self.brief,color=color),"mobile",out)
        path = out/"review.json"
        with self.assertRaises(Problem):
            score(out)
        data = json.loads(path.read_bytes())
        data.update(reviewer="fixture", observations={"A":"sample A","B":"sample B"},
                    ratings={k:dict.fromkeys(AXES,4) for k in "AB"})
        path.write_text(json.dumps(data))
        return out, data

    def test_tie_and_veto(self):
        out, data = self.pair()
        self.assertIsNone(score(out)["winner"])
        data["ratings"]["A"].update(meaning=2)
        (out/"review.json").write_text(json.dumps(data))
        self.assertEqual(score(out)["winner"],score(out)["advice"]["mapping"]["B"])

    def test_contrast(self):
        out, data = self.pair("#eeeeee")
        data["ratings"]["A"]["meaning"]=5
        (out/"review.json").write_text(json.dumps(data))
        self.assertIsNone(score(out)["winner"])

    def test_changed_evidence(self):
        out, _ = self.pair()
        (out/"A.svg").write_bytes(b"changed")
        with self.assertRaises(Problem):
            score(out)
