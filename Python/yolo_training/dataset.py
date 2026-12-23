"""Lokale YOLO-Datenstruktur vorbereiten; keine Bilder aufteilen oder trainieren."""

import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
CATALOGUE = PROJECT.parent.parent / "data" / "citadel-colours.json"


def load_classes() -> list[dict]:
    selection = json.loads((PROJECT / "config" / "classes.json").read_text(encoding="utf-8"))
    colours = json.loads(CATALOGUE.read_text(encoding="utf-8"))["colors"]
    by_id = {colour["id"]: colour for colour in colours}
    ids = selection["catalogue_ids"]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Klassenliste muss eindeutige Katalog-IDs enthalten.")
    return [
        {"class_id": index, "catalogue_id": colour_id, "name": by_id[colour_id]["name"]}
        for index, colour_id in enumerate(ids)
    ]


def prepare_dataset(root: Path) -> list[dict]:
    classes = load_classes()
    root = root.resolve()
    names = "\n".join(f"  {item['class_id']}: {json.dumps(item['name'], ensure_ascii=False)}" for item in classes)
    yaml = (
        "# Erzeugt aus config/classes.json; Klassenreihenfolge nicht nachträglich ändern.\n"
        f"path: {json.dumps(root.as_posix(), ensure_ascii=False)}\n"
        "train: images/train\nval: images/val\ntest: images/test\nnames:\n"
        f"{names}\n"
    )
    outputs = {"data.yaml": yaml, "classes.json": json.dumps(classes, ensure_ascii=False, indent=2) + "\n"}
    # Bestehende Konfigurationen vor allen Schreibzugriffen prüfen.
    for filename, content in outputs.items():
        target = root / filename
        if target.exists() and target.read_text(encoding="utf-8") != content:
            raise ValueError(f"Vorhandene Konfiguration weicht ab: {target}. Bitte bewusst prüfen.")
    directories = ["raw", "metadata"] + [
        f"{kind}/{split}" for kind in ("images", "labels") for split in ("train", "val", "test")
    ]
    for relative in directories:
        (root / relative).mkdir(parents=True, exist_ok=True)
    for filename, content in outputs.items():
        target = root / filename
        if not target.exists():
            target.write_text(content, encoding="utf-8")
    return classes
