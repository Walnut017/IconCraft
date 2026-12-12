import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from importlib.util import find_spec

from iconcraft.catalog import Catalog, Problem, import_svg
from iconcraft.search import rank
from iconcraft.semantic.tokenizer import tokenize
from tools.build_pack import extract


class Semantic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat=Catalog()

    def test_queries(self):
        rows=Path("tests/queries.txt").read_text("utf8").splitlines()
        missed=[]
        for row in rows:
            query,expected=row.split()
            found=rank(self.cat,query,top=5)["candidates"]
            if expected not in [r["id"].split("/")[1] for r in found]:
                missed.append(query)
        print("Top5",len(rows)-len(missed),"/",len(rows),"missed",missed)
        self.assertEqual(len(rows),50)
        self.assertLessEqual(len(missed),5)

    def test_exclusion(self):
        for term in ("禁止回收","非盈利","消防车","防火墙","不回收","非营利","firetruck","recycle-off","禁止运输"):
            result=rank(self.cat,term)
            self.assertEqual(result["status"],"EXCLUDED")
            self.assertFalse(result["candidates"])

    def test_registry(self):
        self.assertGreaterEqual(len(self.cat.assets),360)
        self.assertGreaterEqual(len(self.cat.metaphors),200)
        for word in self.cat.metaphors:
            r=rank(self.cat,word)
            self.assertEqual(r["status"],"SUGGESTED",word)
            self.assertGreaterEqual(len({x["id"] for x in r["candidates"]}),3,word)

    def test_tokenizer(self):
        parts=tokenize("cloudNative-AI增长飞轮未知词",{"增长飞轮"})
        for token in ("cloud","native","ai","增长飞轮","未知","知词"):
            self.assertIn(token,parts)

    def test_custom(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"source.svg"
            p.write_text('<svg width="20" height="20"><circle r="5"/></svg>')
            import_svg(p,"circle",root)
            self.assertIn('viewBox="0 0 20 20"',(root/"circle.svg").read_text())
            p.write_text('<svg><script/></svg>')
            with self.assertRaises(Problem):
                import_svg(p,"bad",root)

    def test_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"demo.tgz"
            with tarfile.open(p,"w:gz") as t:
                for name,raw in {"LICENSE":b"MIT","package.json":b'{"name":"demo","version":"1","license":"MIT"}',
                                 "demo.svg":b'<svg viewBox="0 0 24 24"><circle r="3"/></svg>'}.items():
                    f=tarfile.TarInfo("package/"+name)
                    f.size=len(raw)
                    t.addfile(f,io.BytesIO(raw))
            sri=base64.b64encode(hashlib.sha512(p.read_bytes()).digest())
            args=("package/",".svg",["demo"],1)
            self.assertIn("demo",extract(p,"demo","1",sri,*args)["files"])
            with self.assertRaises(ValueError):
                extract(p,"demo","1","AAAA",*args)

    @unittest.skipUnless(find_spec("resvg_py"),"optional")
    def test_render_all(self):
        from iconcraft.media import paint,raster
        from PIL import Image
        for item in self.cat.assets.values():
            im=Image.open(io.BytesIO(raster(paint(item,"#246888"),96)))
            self.assertTrue(im.getbbox(),item.id)
