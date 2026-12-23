import hashlib
import json
import math
import re
from pathlib import Path

from PIL import Image
import yaml


class TrainingError(ValueError):
    pass


def validate_dataset(root: Path, classes: list[dict]) -> dict:
    """Alle Splits prüfen, Testdaten niemals für Modellwahl/Training verwenden."""
    root = root.resolve()
    if not (root / "data.yaml").is_file() or not (root / "classes.json").is_file():
        raise TrainingError("Dataset-Konfiguration fehlt. Zuerst main.py prepare ausführen und Daten annotieren.")
    mapping = json.loads((root / "classes.json").read_text(encoding="utf-8"))
    if mapping != classes:
        raise TrainingError("Dataset-Klassenmapping stimmt nicht mit config/classes.json und dem Farbkatalog überein.")
    try:
        config = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise TrainingError(f"data.yaml ist ungültig: {error}") from error
    expected_names = {item["class_id"]: item["name"] for item in classes}
    if not isinstance(config, dict) or config.get("names") != expected_names:
        raise TrainingError("YOLO-Klassennamen oder Reihenfolge in data.yaml stimmen nicht.")
    if Path(str(config.get("path", ""))).resolve() != root:
        raise TrainingError("Dataset-Pfad in data.yaml stimmt nicht. Nach Verschieben bewusst aktualisieren.")
    report = {}
    fingerprint = hashlib.sha256()
    hashes, stems, sessions = {}, {}, {}
    for split in ("train", "val", "test"):
        if config.get(split) != f"images/{split}":
            raise TrainingError(f"data.yaml muss {split}: images/{split} enthalten.")
        image_dir, label_dir = root / "images" / split, root / "labels" / split
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise TrainingError(f"Bild-/Labelordner für {split} fehlen.")
        images = sorted(file for file in image_dir.iterdir() if file.suffix.lower() in (".jpg", ".jpeg", ".png"))
        if split in ("train", "val") and not images:
            raise TrainingError(f"Keine annotierten Bilder in images/{split}. Rohbilder zuerst markieren und nach Serien aufteilen.")
        counts = [0] * len(classes)
        split_stems = set()
        backgrounds = 0
        for image in images:
            stem = image.stem.lower()
            if stem in split_stems:
                raise TrainingError(f"Mehrere Bildvarianten derselben Aufnahme: {image.name}. JPEG oder PNG wählen.")
            split_stems.add(stem)
            if stem in stems:
                raise TrainingError(f"Gleiche Bildkennung in mehreren Splits: {image.name} ({stems[stem]}, {split}).")
            stems[stem] = split
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
            fingerprint.update(f"{split}/{image.name}:{digest}\n".encode("utf-8"))
            if digest in hashes and hashes[digest] != split:
                raise TrainingError(f"Identisches Bild in mehreren Splits: {image.name}.")
            hashes[digest] = split
            session = re.match(r"^(serie_\d{8}T\d{6}Z_[0-9a-f]{8})_\d+$", stem, re.IGNORECASE)
            if session:
                group = session.group(1)
                if group in sessions and sessions[group] != split:
                    raise TrainingError(f"Aufnahmeserie {group} liegt in mehreren Splits.")
                sessions[group] = split
            try:
                with Image.open(image) as picture:
                    picture.verify()
                with Image.open(image) as picture:
                    picture.load()
            except (OSError, ValueError) as error:
                raise TrainingError(f"Bild nicht lesbar: {image.name}: {error}") from error
            label = label_dir / f"{image.stem}.txt"
            if not label.is_file():
                raise TrainingError(f"Annotation fehlt: labels/{split}/{label.name}. Leere geprüfte Bilder benötigen eine leere TXT-Datei.")
            lines = label.read_text(encoding="utf-8-sig").splitlines()
            fingerprint.update(label.read_bytes())
            objects = 0
            for number, line in enumerate(lines, 1):
                if not line.strip():
                    continue
                parts = line.split()
                try:
                    class_id = int(parts[0])
                    coordinates = [float(value) for value in parts[1:]]
                    if len(parts) != 5 or not 0 <= class_id < len(classes):
                        raise ValueError()
                    x, y, width, height = coordinates
                    if not all(math.isfinite(value) and 0 <= value <= 1 for value in coordinates) or width <= 0 or height <= 0:
                        raise ValueError()
                    if x - width/2 < -1e-6 or y - height/2 < -1e-6 or x + width/2 > 1 + 1e-6 or y + height/2 > 1 + 1e-6:
                        raise ValueError()
                except (ValueError, IndexError):
                    raise TrainingError(f"Ungültige Annotation: {label.name}, Zeile {number}; erwartet class_id x y width height innerhalb des Bildes.")
                counts[class_id] += 1
                objects += 1
            backgrounds += objects == 0
        extra_labels = [file.name for file in label_dir.glob("*.txt") if file.stem.lower() not in split_stems]
        if extra_labels:
            raise TrainingError(f"Labels ohne Bild in {split}: {', '.join(extra_labels[:3])}")
        if split in ("train", "val"):
            missing = [classes[index]["name"] for index, count in enumerate(counts) if not count]
            if missing:
                raise TrainingError(f"Farben ohne annotierte Beispiele in {split}: {', '.join(missing)}")
        report[split] = {"images": len(images), "objects_per_class": counts, "backgrounds": backgrounds}
    report["fingerprint_sha256"] = fingerprint.hexdigest()
    return report
