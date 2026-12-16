"""Run the bundled app from a source checkout using only Python and pip."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

from pii_redaction.checkpoint import ROOT, WEB, verify_checkpoint

VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
READY = VENV / ".redaction-dependencies"


def prepare(force):
    signature = hashlib.sha256((ROOT / "pyproject.toml").read_bytes()).hexdigest()
    if not force and PYTHON.is_file() and READY.is_file() and READY.read_text() == signature:
        return
    print("Checking the included model and setting up Python packages. First launch needs internet.",
          flush=True)
    verify_checkpoint()
    if not PYTHON.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    pip = [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check"]
    if sys.platform.startswith("linux") and os.uname().machine == "x86_64":
        # Avoid downloading GPU libraries for a CPU-only application.
        subprocess.run([*pip, "torch>=2.6,<3", "--index-url",
                        "https://download.pytorch.org/whl/cpu"], check=True)
    subprocess.run([*pip, "-e", "."], cwd=ROOT, check=True)
    READY.write_text(signature)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5173)
    parser.add_argument("--reinstall", action="store_true", help="Run dependency setup again")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Use Python 3.11 or newer. Python 3.12 is recommended.")
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port from 1 to 65535.")
    if not (WEB / "index.html").is_file():
        parser.error("Missing frontend/bundle. Download the complete repository.")
    try:
        prepare(args.reinstall)
    except subprocess.CalledProcessError:
        sys.exit("Setup failed. Check your internet connection, Python, pip and venv, then retry.")
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"Setup failed: {exc}\nCheck that the full repository is extracted and writable.")
    result = subprocess.run([str(PYTHON), "-m", "scripts.serve", "--port", str(args.port)], cwd=ROOT)
    sys.exit(result.returncode)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
