"""Build the public skills-only package; explicitly excludes private data."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
root=Path(__file__).resolve().parent
src=root/"consultx-plugin"
version=json.loads((src/"plugin.json").read_text())["version"]
out=root/f"consultx-engineering-v{version}-public.zip"
with ZipFile(out,"w",ZIP_DEFLATED) as z:
    for f in sorted(src.rglob("*")):
        if not f.is_file(): continue
        rel=f.relative_to(src)
        if "corpus" in rel.parts or "private_sources" in rel.parts or "__pycache__" in rel.parts or f.suffix in (".pyc",".pdf") or f.name.startswith(".env"): continue
        z.write(f,"consultx-plugin/"+rel.as_posix())
with ZipFile(out) as z:
    if z.testzip() is not None: raise RuntimeError("Invalid ZIP")
print(out)
