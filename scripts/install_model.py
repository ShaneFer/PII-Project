"""Verify or install only the six runtime files of the recorded v2 checkpoint."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "models" / "pii-distilbert-v2"
MANIFEST = ROOT / "experiments" / "v2" / "model_sha256.json"
FILES = ("config.json", "tokenizer.json", "tokenizer_config.json",
         "special_tokens_map.json", "vocab.txt", "model.safetensors")


def verify(folder, hashes):
    for name in FILES:
        with (folder / name).open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != hashes[name]:
                raise ValueError(f"SHA-256 mismatch for {name}")


def install(destination, hashes, source=None, repo=None, revision=None):
    if destination.exists():
        raise FileExistsError(f"Refusing to replace {destination}. Use --verify or a new --dest.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "model"
        stage.mkdir()
        if repo:
            from huggingface_hub import hf_hub_download
            for name in FILES:
                path = hf_hub_download(repo_id=repo, filename=name, revision=revision)
                shutil.copyfile(path, stage / name)
        elif source.is_dir():
            for name in FILES:
                shutil.copyfile(source / name, stage / name)
        else:
            with ZipFile(source) as archive:
                for name in FILES:
                    with archive.open("model/" + name) as src, (stage / name).open("wb") as dst:
                        shutil.copyfileobj(src, dst)
        verify(stage, hashes)
        stage.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--verify", action="store_true", help="Check the installed files offline")
    action.add_argument("--source", type=Path, help="Exported model directory or v2 notebook ZIP")
    action.add_argument("--repo", help="Authorized Hugging Face repository with files at its root")
    parser.add_argument("--revision", help="Hugging Face commit for --repo")
    parser.add_argument("--dest", type=Path, default=DESTINATION)
    args = parser.parse_args()
    if bool(args.repo) != bool(args.revision):
        parser.error("--repo and --revision must be supplied together")
    hashes = json.loads(MANIFEST.read_text(encoding="utf-8"))
    try:
        if args.verify:
            verify(args.dest, hashes)
        else:
            install(args.dest, hashes, args.source, args.repo, args.revision)
    except (OSError, ValueError, KeyError, BadZipFile) as exc:
        parser.exit(1, f"Model setup failed: {exc}\n")
    print(f"Verified v2 runtime files in {args.dest}")


if __name__ == "__main__":
    main()
