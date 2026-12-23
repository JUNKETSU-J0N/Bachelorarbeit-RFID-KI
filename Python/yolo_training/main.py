import argparse
from pathlib import Path
from dataset import PROJECT, load_classes, prepare_dataset


def main():
    parser = argparse.ArgumentParser(description="Citadel-Bilddaten und YOLOv8-Training vorbereiten.")
    parser.add_argument("command", nargs="?", choices=("classes", "prepare", "ui"), default="classes")
    parser.add_argument("--dataset-dir", type=Path, default=PROJECT / "datasets" / "citadel-v1")
    args = parser.parse_args()
    if args.command == "ui":
        try:
            from capture.ui import run
            run(args.dataset_dir)
        except ImportError as error:
            parser.exit(1, f"UI-Abhängigkeit fehlt ({error}). Bitte im Trainingsprojekt: python -m pip install .\n")
        return
    try:
        classes = prepare_dataset(args.dataset_dir) if args.command == "prepare" else load_classes()
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Vorbereitung fehlgeschlagen: {error}\n")
    for item in classes:
        print(f"YOLO {item['class_id']}: {item['name']} (Katalog-ID {item['catalogue_id']})")
    if args.command == "prepare":
        print(f"Datenordner bereit: {args.dataset_dir.resolve()}")
    print("Noch keine Bilder, Kameraerfassung oder Trainingsfunktion vorhanden.")


if __name__ == "__main__":
    main()
