import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataset import load_classes, prepare_dataset
from training.validation import TrainingError, validate_dataset
import train


class DatasetValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="citadel-training-test-")
        self.root = Path(self.temporary.name)
        self.classes = prepare_dataset(self.root)
        self.labels = "\n".join(f"{index} 0.5 0.5 0.2 0.2" for index in range(10)) + "\n"
        for split, colour in (("train", "red"), ("val", "blue")):
            Image.new("RGB", (100, 100), colour).save(self.root / "images" / split / f"{split}.png")
            (self.root / "labels" / split / f"{split}.txt").write_text(self.labels, encoding="utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    def test_valid_dataset_and_empty_test_are_checked_without_training(self):
        report = validate_dataset(self.root, self.classes)
        self.assertEqual(report["train"]["objects_per_class"], [1] * 10)
        self.assertEqual(report["test"]["images"], 0)
        self.assertEqual(len(report["fingerprint_sha256"]), 64)

    def test_missing_annotation_is_not_silently_treated_as_background(self):
        (self.root / "labels/train/train.txt").unlink()
        with self.assertRaisesRegex(TrainingError, "Annotation fehlt"):
            validate_dataset(self.root, self.classes)

    def test_invalid_classes_coordinates_and_nan_are_rejected(self):
        for line in ("10 .5 .5 .2 .2", "0 nan .5 .2 .2", "0 .1 .5 .8 .2", "0 .5 .5 0 .2", "0 .5 .5 .2", "0.0 .5 .5 .2 .2"):
            (self.root / "labels/train/train.txt").write_text(line, encoding="utf-8")
            with self.assertRaisesRegex(TrainingError, "Ungültige Annotation"):
                validate_dataset(self.root, self.classes)

    def test_series_cannot_be_split_even_with_different_frames(self):
        session = "serie_20261003T210000Z_abcdef12"
        for split, counter in (("train", 1), ("val", 2)):
            old = self.root / "images" / split / f"{split}.png"
            old.rename(old.with_name(f"{session}_{counter:04d}.png"))
            label = self.root / "labels" / split / f"{split}.txt"
            label.rename(label.with_name(f"{session}_{counter:04d}.txt"))
        with self.assertRaisesRegex(TrainingError, "Aufnahmeserie"):
            validate_dataset(self.root, self.classes)

    def test_renamed_identical_images_across_splits_rejected(self):
        (self.root / "images/val/val.png").write_bytes((self.root / "images/train/train.png").read_bytes())
        with self.assertRaisesRegex(TrainingError, "Identisches Bild"):
            validate_dataset(self.root, self.classes)

    def test_reference_duplicate_in_same_split_rejected(self):
        Image.new("RGB", (100, 100), "red").save(self.root / "images/train/train.jpg")
        with self.assertRaisesRegex(TrainingError, "Mehrere Bildvarianten"):
            validate_dataset(self.root, self.classes)

    def test_mapping_drift_and_missing_colour_rejected(self):
        (self.root / "classes.json").write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(TrainingError, "Klassenmapping"):
            validate_dataset(self.root, self.classes)
        (self.root / "classes.json").write_text(json.dumps(self.classes), encoding="utf-8")
        (self.root / "labels/val/val.txt").write_text("0 .5 .5 .2 .2", encoding="utf-8")
        with self.assertRaisesRegex(TrainingError, "Farben ohne annotierte Beispiele"):
            validate_dataset(self.root, self.classes)

    def test_test_split_is_validated_but_not_required_for_training(self):
        Image.new("RGB", (100, 100), "green").save(self.root / "images/test/test.png")
        (self.root / "labels/test/test.txt").write_text("0 .5 .5 .2 .2", encoding="utf-8")
        report = validate_dataset(self.root, self.classes)
        self.assertEqual(report["test"]["images"], 1)
        self.assertEqual(report["test"]["objects_per_class"][0], 1)

    def test_training_exports_matching_mapping_and_manifest_without_using_test_for_validation(self):
        project = self.root / "project"
        project.mkdir()
        pretrained = project / "pretrained.pt"
        pretrained.write_bytes(b"TEST FIXTURE NOT A REAL MODEL")
        config = json.loads((Path(__file__).resolve().parents[1] / "config/training.json").read_text(encoding="utf-8"))
        config.update(dataset=str(self.root), model=str(pretrained), device="cpu", plots=False, val=False, split="test")
        config_path = project / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        settings_seen = {}

        class FakeYOLO:
            def __init__(self, path):
                self.path = path

            def train(self, **settings):
                settings_seen.update(settings)
                weights = Path(settings["project"]) / settings["name"] / "weights"
                weights.mkdir(parents=True)
                (weights / "best.pt").write_bytes(b"TEST FIXTURE NOT A REAL MODEL")

        fake_library = SimpleNamespace(YOLO=FakeYOLO, __version__="test-fixture")
        with patch.object(train, "PROJECT", project), patch.object(train, "check_environment", return_value={"device": "test-fixture"}), \
                patch.dict(sys.modules, {"ultralytics": fake_library}), patch.object(sys, "argv", ["train.py", "--config", str(config_path)]):
            self.assertEqual(train.main(), 0)
        bundle = next((project / "models").iterdir())
        self.assertEqual(json.loads((bundle / "classes.json").read_text(encoding="utf-8")), self.classes)
        manifest = json.loads((bundle / "training-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "completed")
        self.assertEqual(Path(settings_seen["data"]).resolve(), (self.root / "data.yaml").resolve())
        self.assertTrue(settings_seen["val"])
        self.assertEqual(settings_seen["split"], "val")
        self.assertFalse(settings_seen["plots"])
        self.assertEqual(settings_seen["hsv_h"], 0)

    def test_empty_data_aborts_before_loading_model_or_checking_gpu(self):
        empty = self.root / "empty"
        prepare_dataset(empty)
        with patch.object(sys, "argv", ["train.py", "--dataset", str(empty)]), patch.object(train, "check_environment") as environment:
            self.assertEqual(train.main(), 1)
            environment.assert_not_called()


if __name__ == "__main__":
    unittest.main()
