"""SHA-256 verified offline vendor bundles (ELK.js, Rough.js, Mermaid)."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import tempfile

VENDOR_DIR = Path(__file__).resolve().parent


def verify_and_extract(bundle_name: str) -> Path:
    """Verify SHA-256 checksum of a gzipped vendor JS bundle and materialize it in a local cache dir."""
    manifest = json.loads((VENDOR_DIR / "manifest.json").read_text("utf8"))
    if bundle_name not in manifest:
        raise ValueError(f"Unknown vendor bundle: {bundle_name}")
    meta = manifest[bundle_name]
    gz_path = VENDOR_DIR / bundle_name
    raw_gz = gz_path.read_bytes()
    if sha256(raw_gz).hexdigest() != meta["sha256"]:
        raise RuntimeError(f"Integrity check failed for offline vendor bundle: {bundle_name}")

    cache_dir = Path(tempfile.gettempdir()) / "iconcraft_vendor" / meta["sha256"][:12]
    cache_dir.mkdir(parents=True, exist_ok=True)
    js_name = bundle_name[:-3] if bundle_name.endswith(".gz") else bundle_name
    out_path = cache_dir / js_name
    if not out_path.is_file() or out_path.stat().st_size != meta["raw_bytes"]:
        data = gzip.decompress(raw_gz)
        out_path.write_bytes(data)
    return out_path
