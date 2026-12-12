"""Rebuild the curated set from two pre-downloaded, pinned npm tarballs."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "outline": ("@tabler/icons", "3.46.0", "icons/outline/{}.svg",
                "f2RYFl3fzPwj5WO82x6en0dmkjefxEfOm16D1ByM6cj/McNiwOkL4VaPUoP9VVIrXAD9WnTSVFr70px703b//A=="),
    "duotone": ("@phosphor-icons/core", "2.1.1", "assets/duotone/{}-duotone.svg",
                "v4ARvrip4qBCImOE5rmPUylOEK4iiED9ZyKjcvzuezqMaiRASCHKcRIuvvxL/twvLpkfnEODCOJp5dM4eZilxQ==")
}


def build(paths):
    rows = (ROOT / "data/concepts.txt").read_text("utf8").splitlines()
    for i, (family, (name, version, pattern, sri)) in enumerate(SOURCES.items()):
        path = Path(paths[i])
        if hashlib.sha512(path.read_bytes()).digest() != base64.b64decode(sri):
            raise ValueError(f"{name} archive integrity mismatch")
        with tarfile.open(path) as archive:
            def read(member):
                return archive.extractfile("package/" + member).read().decode().replace("\r\n", "\n")
            pack = dict(package=name, version=version, license="MIT", files={})
            for row in rows:
                if not row or row.startswith("#"):
                    continue
                key = row.split()[i]
                if key in pack["files"]:
                    raise ValueError(key)
                pack["files"][key] = read(pattern.format(key))
            for suffix, data in [(".LICENSE", read("LICENSE")),
                                 (".json", json.dumps(pack, indent=1, sort_keys=True) + "\n")]:
                (ROOT / "data" / (family + suffix)).write_text(data, "utf8", newline="\n")
            print(family, len(pack["files"]))


    data = ROOT / "data"
    names = ["concepts.txt"] + [f + ext for f in SOURCES for ext in (".json", ".LICENSE")]
    lock = {n: hashlib.sha256((data/n).read_bytes()).hexdigest() for n in names}
    (data / "lock.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", newline="\n")


if __name__ == "__main__":
    build(sys.argv[1:])
