import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase


class CLI(TestCase):
    def run_cli(self, *args, expected=0):
        env = {k:v for k,v in os.environ.items() if k.upper() in
               {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","HOME","LANG"}}
        proc = subprocess.run([sys.executable,"-S","-m","iconcraft",*args],
                              encoding="utf8",capture_output=True,env=env,timeout=30)
        self.assertEqual(proc.returncode,expected,proc.stdout+proc.stderr)
        return json.loads(proc.stdout or proc.stderr)

    def test_core_only(self):
        info = self.run_cli("doctor")
        self.assertFalse(any(info["optional"].values()))
        self.assertEqual(self.run_cli("search","虚拟电厂",expected=3)["status"],"REVIEW")
        with TemporaryDirectory() as d:
            out = Path(d)/"demo"
            self.assertEqual(self.run_cli("render","examples/brief.json","--out",out,"--rich",expected=2)["error"],"RENDERER_MISSING")
            self.assertFalse(out.exists())
            self.run_cli("render","examples/brief.json","--out",out)
            self.run_cli("verify",out)
            self.assertEqual(self.run_cli("render","examples/brief.json","--out",out,expected=2)["error"],"OUTPUT_EXISTS")

    def test_preview(self):
        with TemporaryDirectory() as d:
            out = Path(d)/"list.svg"
            result = self.run_cli("preview","运输与收集","--out",out,expected=3)
            self.assertTrue(out.exists())
            self.assertEqual(len(result["candidates"]),2)
