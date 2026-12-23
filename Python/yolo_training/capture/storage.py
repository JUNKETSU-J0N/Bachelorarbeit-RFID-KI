"""Einmalige JPEG/PNG-Speicherung mit eindeutigen Serien und Aufnahme-Metadaten."""

import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, JpegImagePlugin

from capture.plans import Task


class CaptureStore:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.session_id = "serie_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex[:8]
        self.directory = self.root / "raw" / self.session_id
        self.directory.mkdir(parents=True, exist_ok=False)
        self.count = 0
        self.bytes_written = 0

    def save(self, image: Image.Image, task: Task, conditions: dict, camera: dict, png: bool = False) -> dict:
        if image.mode != "RGB" or image.width < 1 or image.height < 1:
            raise ValueError("Ein gültiges RGB-Kamerabild ist erforderlich.")
        if image.size != (camera["width"], camera["height"]):
            raise ValueError("Kamera-Metadaten passen nicht zur Bildauflösung.")
        # Speicher zuerst vollständig kodieren, damit Encoderfehler keine halbe Aufnahme erzeugen.
        jpeg = io.BytesIO()
        image.save(jpeg, format="JPEG", quality=95, subsampling=0)
        with Image.open(io.BytesIO(jpeg.getvalue())) as check:
            if JpegImagePlugin.get_sampling(check) != 0:
                raise ValueError("JPEG-Encoder hat 4:4:4 nicht eingehalten.")
        name = f"{self.session_id}_{self.count + 1:04d}"
        files = {f"{name}.jpg": jpeg.getvalue()}
        if png:
            reference = io.BytesIO()
            image.save(reference, format="PNG", compress_level=6)
            files[f"{name}.png"] = reference.getvalue()
        metadata = {
            "session_id": self.session_id,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "split": None,
            "task": task.metadata(),
            "setup_confirmed_by_user": True,
            "conditions": conditions,
            "camera": camera,
            "encoding": {"format": "JPEG", "quality": 95, "sampling": "4:4:4", "resized": False},
            "files": [{"name": filename, "bytes": len(data), "role": "png_reference" if filename.endswith(".png") else "primary"} for filename, data in files.items()],
            "annotation_status": "not_annotated",
        }
        files[f"{name}.json"] = (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        created = []
        try:
            for filename, data in files.items():
                target = self.directory / filename
                with target.open("xb") as stream:
                    created.append(target)
                    stream.write(data)
        except Exception:
            for target in created:
                target.unlink(missing_ok=True)
            raise
        self.count += 1
        self.bytes_written += sum(len(data) for data in files.values())
        return metadata
