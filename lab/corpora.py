"""Fetch only the six fixed public research files. Never connect to addresses in the data."""

import json
import tempfile
import urllib.request
from pathlib import Path

from lab.audit import digest

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "https://raw.githubusercontent.com/msudol/Web-Application-Attack-Datasets/424c6e1c1951570473d9d6c0227eaaac6fdd6d02/OriginalDataSets/"
SOURCES = {
    **{
        name: ARCHIVE + "csic_2010/" + name
        for name in (
            "normalTrafficTraining.txt",
            "normalTrafficTest.txt",
            "anomalousTrafficTest.txt",
        )
    },
    **{
        name: ARCHIVE + "ecml_pkdd/dataset_ecml_pkdd_train_test/" + name
        for name in ("xml_train.txt", "xml_test.txt")
    },
    "wp.xlsx": "https://zenodo.org/api/records/21872151/files/combined_final_dataset_augmented.xlsx/content",
}


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    pins = json.loads((ROOT / "docs/transfer-results.json").read_text())["sha256"]
    for name, url in SOURCES.items():
        dest = folder / name
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                path = Path(tmp) / name
                with urllib.request.urlopen(url, timeout=90) as response, path.open("xb") as out:
                    if not response.geturl().startswith("https://"):
                        raise ValueError("Insecure redirect")
                    while block := response.read(1024 * 1024):
                        out.write(block)
                        if out.tell() > 64 * 1024 * 1024:
                            raise ValueError("Unexpected file size")
                if digest(path) != pins[name]:
                    raise ValueError("Unexpected content for " + name)
                dest.hardlink_to(path)
        if digest(dest) != pins[name]:
            raise ValueError("Check existing file " + name)
        print("Verified", name)


if __name__ == "__main__":
    prepare(ROOT / ".hellix/corpora")
