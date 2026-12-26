#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build a deterministic, directly installable QGIS plugin ZIP."""
import argparse
import configparser
import hashlib
from pathlib import Path
import re
from urllib.parse import urlparse
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "tracer_raster_plus"

def build(output, release=False):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(PLUGIN / "metadata.txt", encoding="utf-8")
    info = cfg["general"]
    version = info["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError(f"Invalid version: {version}")
    if release:
        for key in ("repository", "tracker", "homepage"):
            url = urlparse(info.get(key, ""))
            if (url.scheme != "https" or not url.netloc or not url.path.strip("/")
                    or "tu-cuenta" in url.geturl().lower()
                    or url.netloc.lower() in {"example.com", "example.org"}):
                raise ValueError(f"Complete the real {key} URL in metadata.txt first.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", info.get("email", "")):
            raise ValueError("Provide the confirmed public support email in metadata.txt.")
        if info.getboolean("experimental", fallback=True):
            raise ValueError("Stable release requires experimental=False.")
    required = ("__init__.py", "metadata.txt", "LICENSE", "LICENSE_AUTOTRACER",
                "LICENSE_RASTER_TRACER_MIT", "COPYRIGHT.md", "LEEME_ES.md", "icon.png",
                "README_AUTOTRACER_ORIGINAL.md")
    for name in required:
        if not (PLUGIN / name).is_file():
            raise FileNotFoundError(name)
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"Tracer_Raster_Plus_{version}_EPM_QGIS_4.2.3.zip"
    excluded = {"__pycache__", ".git", ".pytest_cache", ".DS_Store", "Thumbs.db", "tests"}
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(PLUGIN.rglob("*")):
            rel = path.relative_to(PLUGIN)
            if set(rel.parts) & excluded or path.suffix in {".pyc", ".pyo", ".zip", ".wal", ".shm", ".journal"}:
                continue
            if path.name.endswith(("-wal", "-shm", "-journal", ".aux.xml")):
                continue
            if path.is_symlink():
                raise ValueError(f"Symlinks not allowed: {rel}")
            if not path.is_file():
                continue
            entry = zipfile.ZipInfo(f"tracer_raster_plus/{rel.as_posix()}", date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:
            raise RuntimeError("ZIP verification failed")
        names = set(z.namelist())
        assert all(f"tracer_raster_plus/{name}" in names for name in required)
        if target.stat().st_size > 25 * 1024 * 1024:
            raise ValueError("Package exceeds the QGIS plugin repository size limit.")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(target.suffix + ".sha256").write_text(f"{digest}  {target.name}\n", encoding="utf-8")
    return target, digest

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--release", action="store_true", help="Require real project URLs, public support email and stable metadata")
    args = parser.parse_args()
    try:
        path, digest = build(args.output, args.release)
    except (OSError, ValueError, RuntimeError) as err:
        parser.exit(1, f"Error: {err}\n")
    print(f"{path}\nSHA-256: {digest}")
