from unittest import TestCase
import json
from pathlib import Path
from iconcraft.catalog import validate_svg_v2, namespace_svg_ids, Problem
from iconcraft.tokens.color import contrast_ratio,lch,from_lch
from iconcraft.tokens.gradients import stops, pick_accessible_ink, min_gradient_contrast, surface
from iconcraft.tokens.typography import wrap_text
from iconcraft.schema import normalize_spec


class Tokens(TestCase):
    def test_roundtrip(self):
        for c in ("#FFFFFF","#061024","#FF0000","#00FF00","#2563EB"):
            self.assertEqual(from_lch(*lch(c)),c)

    def test_hue(self):
        for pair in [("#2563EB","#F59E0B"),("#06B6D4","#EC4899")]:
            colors=stops(*pair)
            self.assertEqual(len(colors),5)
            self.assertGreater(lch(colors[2])[1],.09)

    def test_contrast(self):
        self.assertAlmostEqual(contrast_ratio("#000","#FFF"),21)
        self.assertEqual(min_gradient_contrast("#777",["#000","#FFF"]),1)
        for bg in [["#CCC"],["#123"],["#000","#fff"],stops("#2563EB","#F59E0B")]:
            ink,new=pick_accessible_ink(bg)
            self.assertGreaterEqual(min_gradient_contrast(ink,new),4.5)

    def test_namespace(self):
        for mode in ("linear","radial","aurora","border-gradient"):
            ids=[]
            for n in range(20):
                s=surface(stops("#123","#def"),mode,37,str(n))
                ids.extend(e.get("id") for e in validate_svg_v2(s).iter() if e.get("id"))
            self.assertEqual(len(set(ids)),len(ids))

    def test_reject(self):
        for body in ['<script/>','<style/>','<foreignObject/>','<text/>','<path onload="a"/>',
                     '<g fill="url(https://x)"/>','<path style="x"/>','<g fill="url(#missing)"/>',
                     '<linearGradient href="data:x"/>','<g id="a"/><g id="a"/>','<!DOCTYPE x>']:
            with self.assertRaises(Problem):
                validate_svg_v2("<svg>"+body+"</svg>")

    def test_local(self):
        s='<svg><defs><linearGradient id="a"/><linearGradient href="#a"/></defs><circle fill="rgba(1,2,3,.4)"/></svg>'
        validate_svg_v2(namespace_svg_ids(s,"slot"))
        with self.assertRaises(Problem):
            validate_svg_v2(s,allow_defs=False)

    def test_mix(self):
        for w in [70,110,180]:
            r=wrap_text("工业园区（能源管理），Agent AI 2026 年度发展报告"*3,w,16)
            self.assertLessEqual(max(r["widths"]),w)
            self.assertTrue(r["lines"][-1].endswith("…"))
            self.assertTrue(all(not s.startswith("，") and not s.endswith("（") for s in r["lines"]))

    def test_schema(self):
        d=normalize_spec(json.loads(Path("examples/brief.json").read_bytes()))
        self.assertEqual(d["schema_version"],2)
        self.assertEqual(normalize_spec(d),d)
        with self.assertRaises(ValueError):
            normalize_spec(dict(d,scene="video"))
