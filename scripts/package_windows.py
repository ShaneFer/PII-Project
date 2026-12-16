"""Build an optional portable Windows x64 copy using the included checkpoint and UI."""
from hashlib import file_digest
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

from pii_redaction.checkpoint import CHECKPOINT, ROOT, WEB, verify_checkpoint

EMBED_URL = "https://www.python.org/ftp/python/3.14.3/python-3.14.3-embed-amd64.zip"
EMBED_SHA256 = "ad4961a479dedbeb7c7d113253f8db1b1935586b73c27488712beec4f2c894e6"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
LOCK = ROOT / "scripts/windows-runtime.txt"


def embedded_python():
    path = BUILD / "python-embed.zip"
    if not path.exists():
        with urlopen(EMBED_URL, timeout=90) as response, path.open("xb") as out:
            shutil.copyfileobj(response, out)
    with path.open("rb") as file:
        if file_digest(file, "sha256").hexdigest() != EMBED_SHA256:
            raise ValueError(f"Unexpected Python runtime checksum. Check {path}")
    return path


def package_runtime(archive, libraries):
    with ZipFile(embedded_python()) as runtime:
        for entry in runtime.namelist():
            if entry == "python314._pth":
                archive.writestr("runtime/" + entry, "python314.zip\n.\nlibs\n..\n")
            else:
                archive.writestr("runtime/" + entry, runtime.read(entry))
    for path in sorted(libraries.rglob("*")):
        relative = path.relative_to(libraries)
        if not path.is_file() or relative.parts[0] in {"bin", "share"}:
            continue
        # Omit development headers, import libraries and bytecode caches.
        if relative.parts[:2] == ("torch", "include") or path.suffix in {".lib", ".pyc"}:
            continue
        archive.write(path, Path("runtime/libs") / relative)


def package_app(archive):
    archive.write(ROOT / "scripts/start-windows.cmd", "Start.cmd")
    archive.write(ROOT / "scripts/windows-readme.txt", "README.txt")
    archive.write(LOCK, "runtime/packages.txt")
    for file in ("scripts/serve.py", "pii_redaction/checkpoint.py", "pii_redaction/__init__.py",
                 "pii_redaction/api.py", "pii_redaction/inference.py",
                 "pii_redaction/documents.py", "pii_redaction/document_routes.py"):
        archive.write(ROOT / file, file)
    for name in (*verify_checkpoint(), "sha256.json", "LICENSE", "README.md"):
        archive.write(CHECKPOINT / name, CHECKPOINT.relative_to(ROOT) / name)
    for name in ("index.html", "redaction.svg"):
        archive.write(WEB / name, WEB.relative_to(ROOT) / name)
    for asset in (WEB / "assets").iterdir():
        if asset.suffix in {".js", ".css"}:
            archive.write(asset, asset.relative_to(ROOT))
    for name in ("react", "react-dom", "scheduler"):
        archive.write(WEB.parent / "licenses" / f"{name}.txt", f"licenses/{name}.txt")


def main():
    if sys.platform != "win32" or platform.machine() != "AMD64" or sys.version_info[:2] != (3, 14):
        sys.exit("The Windows packager requires x64 CPython 3.14 on Windows.")
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=BUILD) as temp:
        work = Path(temp)
        libs = work / "libs"
        subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                        "--no-compile", "--target", str(libs), "-r", str(LOCK)], check=True)
        app = work / "PII-Redaction-Windows-x64.zip"
        with ZipFile(app, "w", ZIP_DEFLATED, compresslevel=1) as archive:
            package_app(archive)
            package_runtime(archive, libs)
        # Inherit the output folder's permissions instead of the private build ACL.
        target = DIST / app.name
        partial = target.with_suffix(".zip.part")
        shutil.copyfile(app, partial)
        partial.replace(target)
        print(target)


if __name__ == "__main__":
    main()
