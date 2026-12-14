import hashlib
from zipfile import ZipFile

import pytest

from scripts.install_model import FILES, install, verify


def test_verified_install_uses_only_inference_files(tmp_path):
    archive = tmp_path / "export.zip"
    with ZipFile(archive, "w") as bundle:
        for name in FILES:
            bundle.writestr("model/" + name, name)
        bundle.writestr("test.jsonl", "private")
        bundle.writestr("model/training_args.bin", "unused")
    target = tmp_path / "v2"
    hashes = {name: hashlib.sha256(name.encode()).hexdigest() for name in FILES}
    install(target, hashes, source=archive)
    assert {p.name for p in target.iterdir()} == set(FILES)
    verify(target, hashes)
    with pytest.raises(FileExistsError):
        install(target, hashes, source=archive)

    (target / "config.json").write_text("changed")
    with pytest.raises(ValueError, match="config.json"):
        install(tmp_path / "other", hashes, source=target)
    assert not (tmp_path / "other").exists()
