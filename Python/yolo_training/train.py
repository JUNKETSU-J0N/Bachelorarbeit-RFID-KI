"""IntelliJ: diese Datei mit der Trainings-.venv starten; Standardwerte in config/training.json."""

import argparse
import hashlib
import json
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dataset import PROJECT, load_classes


def project_path(value: str) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (PROJECT / path).resolve()


def check_environment(device: str) -> dict:
    import torch
    import torchvision
    from training.validation import TrainingError
    if device not in ("0", "cpu"):
        raise TrainingError("device muss 0 (GPU) oder cpu sein.")
    if device == "0" and not torch.cuda.is_available():
        raise TrainingError("CUDA-GPU nicht verfügbar. CUDA-PyTorch installieren oder bewusst --device cpu verwenden.")
    target = "cuda:0" if device == "0" else "cpu"
    # Nicht nur Geräteerkennung: CUDA-Kernel und torchvision-Operator tatsächlich ausführen.
    tensor = torch.ones((8, 8), device=target)
    value = (tensor @ tensor).sum().item()
    boxes = torch.tensor([[0., 0., 1., 1.]], device=target)
    torchvision.ops.nms(boxes, torch.ones(1, device=target), .5)
    info = {"python": sys.version.split()[0], "torch": torch.__version__, "torchvision": torchvision.__version__,
            "cuda_runtime": torch.version.cuda, "device": target, "gpu": torch.cuda.get_device_name(0) if device == "0" else None,
            "kernel_check": value == 512}
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description="YOLOv8n für zehn Citadel-Farben trainieren.")
    parser.add_argument("--config", default=str(PROJECT / "config/training.json"))
    parser.add_argument("--dataset")
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--imgsz", type=int)
    parser.add_argument("--batch", type=int)
    parser.add_argument("--device", choices=("0", "cpu"))
    parser.add_argument("--check-data", action="store_true", help="Nur Dataset prüfen; kein Download/Training")
    parser.add_argument("--check-env", action="store_true", help="Nur GPU/PyTorch prüfen")
    parser.add_argument("--prepare-model", action="store_true", help="Vortrainiertes YOLOv8n laden; kein Training")
    args = parser.parse_args()
    try:
        from training.validation import TrainingError, validate_dataset
        config = json.loads(project_path(args.config).read_text(encoding="utf-8"))
        for key in ("dataset", "epochs", "imgsz", "batch", "device"):
            if getattr(args, key) is not None:
                config[key] = getattr(args, key)
        for key in ("epochs", "imgsz", "batch"):
            if type(config[key]) is not int or config[key] < 1:
                raise TrainingError(f"{key} muss eine positive ganze Zahl sein.")
        if config["imgsz"] % 32:
            raise TrainingError("imgsz muss durch 32 teilbar sein.")
        if args.check_env:
            check_environment(str(config["device"]))
            return 0
        model_path = project_path(config["model"])
        if args.prepare_model:
            from ultralytics import YOLO
            model_path.parent.mkdir(parents=True, exist_ok=True)
            YOLO(str(model_path))
            print(f"Vortrainiertes Modell bereit: {model_path}")
            return 0
        classes = load_classes()
        dataset_root = project_path(config["dataset"])
        report = validate_dataset(dataset_root, classes)
        print("Dataset geprüft:", json.dumps(report, ensure_ascii=False))
        if args.check_data:
            print("Kein Training gestartet. Serienzuweisung und Belegung zusätzlich manuell prüfen.")
            return 0
        environment = check_environment(str(config["device"]))
        from ultralytics import YOLO
        import ultralytics
        model_path.parent.mkdir(parents=True, exist_ok=True)
        model = YOLO(str(model_path))
        run_name = "citadel_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex[:8]
        run_dir = PROJECT / "runs" / run_name
        run_dir.mkdir(parents=True, exist_ok=False)
        settings = {key: value for key, value in config.items() if key not in ("dataset", "model", "data", "project", "name", "exist_ok")}
        settings.update(val=True, save=True, split="val")
        settings.setdefault("plots", True)
        manifest = {"status": "started", "started_at": datetime.now(timezone.utc).isoformat(), "config": config,
                    "dataset": str(dataset_root), "dataset_report": report, "environment": environment,
                    "ultralytics": ultralytics.__version__, "classes": classes}
        manifest["pretrained_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
        manifest["effective_settings"] = settings
        manifest_path = run_dir / "training-manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        try:
            model.train(data=str(dataset_root / "data.yaml"), project=str(PROJECT / "runs"), name=run_name,
                        exist_ok=True, **settings)
            best = run_dir / "weights/best.pt"
            if not best.is_file():
                raise TrainingError("Training hat kein best.pt erzeugt; Lauf nicht als erfolgreich exportiert.")
            # Unveränderliche Übergabe pro Lauf statt stilles Überschreiben eines globalen Modells.
            bundle = PROJECT / "models" / run_name
            bundle.mkdir(parents=True, exist_ok=False)
            shutil.copy2(best, bundle / "best.pt")
            (bundle / "classes.json").write_text(json.dumps(classes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            manifest["status"] = "completed"
            manifest["bundle"] = str(bundle)
            print(f"Modell und Klassenmapping gespeichert: {bundle}")
        except BaseException:
            manifest["status"] = "failed_or_interrupted"
            raise
        finally:
            manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if manifest["status"] == "completed":
                shutil.copy2(manifest_path, bundle / "training-manifest.json")
        return 0
    except ImportError as error:
        print(f"Abhängigkeit fehlt: {error}. Installation siehe Training-README.", file=sys.stderr)
    except (OSError, ValueError, KeyError) as error:
        print(f"Training nicht gestartet oder abgebrochen: {error}", file=sys.stderr)
    except RuntimeError as error:
        print(f"GPU-/Trainingsfehler: {error}\nBei Speichermangel --batch 1 versuchen; siehe Training-README.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
