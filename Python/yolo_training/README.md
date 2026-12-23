# Aufnahme und Training
Voraussetzungen: Python 3.12 mit Tkinter. Aufnahme benötigt eine Webcam, Training bevorzugt eine NVIDIA-GPU. Im Ordner Python/yolo_training:

```powershell
py -3.12 -m venv .venv
& ./.venv/Scripts/python.exe -m pip install .
& ./.venv/Scripts/python.exe ./main.py prepare
& ./.venv/Scripts/python.exe ./main.py ui
```

Aufträge und Regalgröße wählen, Kamera verbinden, tatsächliche Bedingungen eintragen, Aufbau bestätigen und Bild aufnehmen. JPEG 95/4:4:4, optional PNG desselben Frames. Automatische Namen und JSON-Protokoll. Nur eine Variante je Aufnahme als Trainingsbild verwenden; Bounding Boxes müssen anschließend annotiert werden.

## GPU Training
Auf einem passenden NVIDIA-Rechner zuerst CUDA-PyTorch installieren, danach das Training-Extra:

```powershell
& ./.venv/Scripts/python.exe -m pip install torch==2.12.0 torchvision==0.27.0 --index-url https://download.pytorch.org/whl/cu126
& ./.venv/Scripts/python.exe -m pip install '.[training]'
& ./.venv/Scripts/python.exe ./train.py --check-env
```

Der vortrainierte YOLOv8n-Ausgangspunkt liegt unter models/pretrained. Kein stiller CPU-Fallback; bewusster CPU-Lauf mit --device cpu möglich.

## Separates Datenpaket verwenden
Das separate, beim Autor erhältliche Paket Abgabe_Trainingsdaten.zip entpacken und den gesamten Ordner citadel-development-02 nach Python/yolo_training/datasets kopieren. Dann aus dem Projekt-Hauptordner:

```powershell
& ./Python/yolo_training/.venv/Scripts/python.exe ./scripts/configure-dataset.py
& ./Python/yolo_training/.venv/Scripts/python.exe ./Python/yolo_training/train.py --config config/training-141126.json --check-data
& ./Python/yolo_training/.venv/Scripts/python.exe ./Python/yolo_training/train.py --config config/training-141126.json
```

Diese Konfiguration reproduziert die Parameter des ausgelieferten Modelllaufs: höchstens 120 Epochen, 960 px, Batch 2, Patience 30, Seed 42, GPU 0. HSV-Farbaugmentation deaktiviert. Der ursprüngliche Lauf endete nach 66 Epochen. Ein erneuter Lauf muss nicht bitidentisch ausfallen. In IntelliJ train.py mit dieser .venv und den Argumenten --config config/training-141126.json starten.

Jeder Lauf schreibt runs/<ID> und bei Erfolg models/<ID> mit best.pt, classes.json und Manifest. Bestehende Modelle werden nicht ersetzt. Testdaten werden auf Struktur/Trennung geprüft, nicht für Modellwahl verwendet. Die allgemeine training.json bleibt eine andere Startkonfiguration; für diesen Datensatz explizit training-141126.json verwenden.

```powershell
& ./.venv/Scripts/python.exe -m unittest discover -s tests -v
```

Für alle Tests muss das Training-Extra installiert sein. Annotation und automatische Datensatzaufteilung sind nicht enthalten; zusammengehörige Serien immer im selben Split halten.

Optionale Angaben zu Blickwinkel und Verdeckung sind allgemeine Funktionen der Aufnahmeoberfläche. Daraus folgen keine eigenständigen ausgewerteten Versuchsreihen zu diesen beiden Kriterien in der Bachelorarbeit.
