"""Install the pinned Russian speech model outside the repository."""

import argparse
import hashlib
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from services.tts.tts_paths import data_directory

MODEL = "sherpa-onnx-small-zipformer-ru-2024-09-18"
MODEL_DIR = data_directory() / "models" / "asr" / MODEL
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{MODEL}.tar.bz2"
SHA256 = "f766cea7df7e7204a5eac9edfba2d05e7546523a88e803f4a110b1865358d51a"
FILES = ("encoder.int8.onnx", "decoder.onnx", "joiner.int8.onnx", "tokens.txt")


def install(archive: Path, destination: Path) -> None:
    with archive.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SHA256:
            raise ValueError("ASR archive checksum mismatch")
        source.seek(0)
        destination.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=source, mode="r:bz2") as package:
            for name in FILES:
                member = package.getmember(f"{MODEL}/{name}")
                if not member.isfile():
                    raise ValueError(f"Invalid model file {name}")
                with package.extractfile(member) as data, (destination / name).open("wb") as target:
                    shutil.copyfileobj(data, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.archive:
        install(args.archive, MODEL_DIR)
    else:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "model.tar.bz2"
            urllib.request.urlretrieve(URL, path)
            install(path, MODEL_DIR)
    print(MODEL_DIR)
