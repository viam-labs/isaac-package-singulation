"""Pack assets/ and upload it to your own organization as a Viam File (an archive package), then write a machine config that uses it.
usage: python scripts/upload_assets.py --org-id ORG_ID --version 0.0.1 [--name package-singulation-assets] [--out machine.mine.json]
Needs the `viam` CLI, logged in. The archive carries no user or group names."""
import argparse
import gzip
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(); ap.add_argument("--org-id", required=True); ap.add_argument("--version", required=True); ap.add_argument("--name", default="package-singulation-assets"); ap.add_argument("--out", default="machine.mine.json")
ap.add_argument("--archive-only", help="write the archive to this path and stop (no upload)"); a = ap.parse_args()
ALLOWED = {".usda", ".png"}


def pack(path):
    files = sorted(p for p in (ROOT / "assets").rglob("*") if p.is_file()); bad = [p for p in files if p.suffix not in ALLOWED]
    assert files and not bad, f"only {sorted(ALLOWED)} files may be in assets/: {bad}"

    def clean(t):  # nothing about who packed it, and the same archive every time for the same files
        t.uid = t.gid = 0; t.uname = t.gname = ""; t.mtime = 0; t.mode = 0o644 if t.isfile() else 0o755; return t

    with open(path, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as z, tarfile.open(fileobj=z, mode="w") as tar:
        for p in files:
            tar.add(p, arcname=str(p.relative_to(ROOT / "assets")), filter=clean)
    return files


if a.archive_only:
    print("packed", len(pack(a.archive_only)), "files into", a.archive_only); sys.exit(0)
with tempfile.TemporaryDirectory() as d:
    arc = Path(d) / "assets.tar.gz"; n = len(pack(arc)); print("packed", n, "files,", arc.stat().st_size, "bytes")
    subprocess.run(["viam", "packages", "upload", "--path", str(arc), "--org-id", a.org_id, "--name", a.name, "--version", a.version, "--type", "archive"], check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, str(ROOT / "scripts/build_config.py"), "--org", a.org_id, "--package", a.name, "--version", a.version, "--out", a.out], check=True)
print("uploaded", f"{a.org_id}/{a.name}", a.version, "- paste", a.out, "as the machine's config")
