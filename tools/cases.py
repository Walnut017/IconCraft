"""Generate the same cases for each reviewer. Never synthesize reviewer scores."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from iconcraft.catalog import Catalog
from iconcraft.review import compare, PROFILES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--png",action="store_true")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a new output directory")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    cat = Catalog()
    with TemporaryDirectory(dir=args.out.parent) as tmp:
        base = Path(tmp)/"cases"
        for medium in PROFILES:
            brief = json.loads((ROOT/f"examples/{medium}.json").read_bytes())
            compare(cat,brief,medium,base/medium,args.png)
        base.rename(args.out)


if __name__=="__main__":
    main()
