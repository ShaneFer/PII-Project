"""Set up a source checkout, then run the tests and build the UI."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend"
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args, cwd=ROOT):
    print("+", *map(str, args), flush=True)
    subprocess.run(args, cwd=cwd, check=True)


def main():
    if sys.version_info < (3, 11):
        sys.exit("Install Python 3.11 or newer (3.12 recommended).")
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm or not shutil.which("node"):
        sys.exit("Install Node.js 24 with npm, then reopen this terminal.")
    version = subprocess.check_output(["node", "-p", "process.versions.node"], text=True)
    if tuple(map(int, version.strip().split(".")[:2])) < (22, 12):
        sys.exit("Node.js 22.12 or newer is required. Node.js 24 is recommended.")

    run(sys.executable, "-c", "from pii_redaction.checkpoint import verify_checkpoint; verify_checkpoint()")
    if not PYTHON.exists():
        run(sys.executable, "-m", "venv", ".venv")
    run(PYTHON, "-m", "pip", "install", "-e", ".[test]")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["VITE_API_BASE_URL"] = "/api"
    run(npm, "ci", cwd=WEB)
    run(PYTHON, "-m", "pytest", "-q")
    run(npm, "test", cwd=WEB)
    run(npm, "run", "build:bundle", cwd=WEB)
    print("Setup complete. Run run.ps1 or use the virtual environment's Python with -m scripts.serve.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"Setup stopped with exit code {error.returncode}. See the failed command above.")
    except OSError as error:
        sys.exit(f"Setup failed: {error}")
