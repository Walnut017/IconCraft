import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from xml.etree import ElementTree as ET

from iconcraft.catalog import Catalog, DATA, FAMILIES, Problem, validate
from iconcraft.pipeline import render, verify, plan
from iconcraft.search import rank

BRIEF = json.loads((DATA.parent/"examples/brief.json").read_bytes())


class Core(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = Catalog()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root/"out"

    def test_coverage(self):
        self.assertEqual(len(self.cat.icons), 128)
        for icon in self.cat.icons.values():
            family = icon.id.split("/")[0]
            r = rank(self.cat, icon.label, family, "建筑垃圾")
            self.assertEqual(r["status"], "MATCH", icon.id)
            self.assertEqual(r["candidates"][0]["id"], icon.id)

    def test_unicode_and_ids(self):
        for word in ("运输", "ＴＲＵＣＫ", "outline/truck", "清运"):
            self.assertEqual(rank(self.cat, word)["candidates"][0]["id"], "outline/truck")

    def test_exclusions(self):
        for q in ("禁止回收", "recycle-off", "firetruck", "paywall", "消防车", "禁止运输"):
            self.assertFalse(rank(self.cat, q)["candidates"])

    def test_review(self):
        for q in ("虚拟电厂", "资产处置", "碳排放监测", "未知概念", "利用", "运输与收集"):
            self.assertEqual(rank(self.cat, q)["status"], "REVIEW")

    def test_ambiguity(self):
        self.assertEqual(rank(self.cat, "处置", domain="建筑垃圾")["status"], "MATCH")

    def test_choice(self):
        b = dict(BRIEF, concepts=["运输与收集"], choices={"运输与收集":"outline/truck"})
        self.assertEqual(plan(self.cat,b)["rows"][0]["status"],"CHOSEN")
        with self.assertRaises(Problem):
            plan(self.cat, dict(b, choices={"运输与收集":"../x"}))

    def test_duplicate(self):
        self.assertEqual(plan(self.cat,dict(BRIEF,concepts=["货运","运输"]))["status"], "REVIEW")

    def test_unresolved_is_atomic(self):
        with self.assertRaises(Problem):
            render(self.cat, dict(BRIEF, concepts=["虚拟电厂"]), self.out)
        self.assertFalse(self.out.exists())

    def test_schema(self):
        for kw in [dict(url="x"),dict(color="url(x)"),dict(concepts=[]),dict(family="remote")]:
            with self.assertRaises(Problem):
                plan(self.cat, dict(BRIEF, **kw))

    def test_reject_active_svg(self):
        for attr in ('onload="1"', 'href="https://invalid"', 'fill="url(#a)"', 'style="x"'):
            with self.assertRaises(Problem):
                validate(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M1 1" {attr}/></svg>',24)

    def test_pack_tamper(self):
        d = self.root/"data"
        shutil.copytree(DATA,d)
        (d/"outline.LICENSE").write_text("changed")
        with self.assertRaises(Problem) as err:
            Catalog(d)
        self.assertEqual(err.exception.code,"INTEGRITY")

    def test_missing_pack(self):
        d = self.root/"data"
        shutil.copytree(DATA,d)
        (d/"duotone.json").unlink()
        with self.assertRaises(Problem) as err:
            Catalog(d)
        self.assertEqual(err.exception.code, "ASSET_MISSING")

    def test_core_without_network_or_renderer(self):
        with mock.patch("socket.socket",side_effect=AssertionError), mock.patch("socket.getaddrinfo",side_effect=AssertionError):
            for family in FAMILIES:
                b = dict(BRIEF,family=family,title="<sample & test>")
                dest = self.root/family
                render(Catalog(),b,dest)
                svg = (dest/"preview.svg").read_text("utf8")
                ET.fromstring(svg)
                self.assertIn("&lt;sample",svg)
                self.assertEqual(svg.count("<svg"),1)
                self.assertEqual(svg.count("scale("),4)
                self.assertEqual(verify(self.cat,dest)["status"],"VERIFIED")

    def test_determinism(self):
        render(self.cat, BRIEF, self.out)
        render(self.cat, BRIEF, self.root/"again")
        self.assertEqual((self.out/"manifest.json").read_bytes(),(self.root/"again/manifest.json").read_bytes())

    def test_existing_directory(self):
        self.out.mkdir()
        with self.assertRaises(Problem):
            render(self.cat,BRIEF,self.out)

    def test_output_tamper(self):
        render(self.cat,BRIEF,self.out)
        (self.out/"print.svg").write_text("changed")
        with self.assertRaises(Problem):
            verify(self.cat,self.out)
