# Live Erkennung
Voraussetzungen: Python 3.12 mit Tkinter, Webcam. Für CPU-Betrieb im Ordner Python/yolo_execution:

```powershell
py -3.12 -m venv .venv
& ./.venv/Scripts/python.exe -m pip install torch==2.12.0 torchvision==0.27.0 --index-url https://download.pytorch.org/whl/cpu
& ./.venv/Scripts/python.exe -m pip install '.[inference]'
& ./.venv/Scripts/python.exe ./main.py
```

Quarkus und Angular separat starten. Kameraindex prüfen, Regalgröße wie in Angular setzen, dann „Kamera + Erkennung starten“. Vier Außenecken des Slotrasters im Uhrzeigersinn ab oben links markieren. KI-Modus in Angular aktivieren und „An Quarkus senden“ einschalten. CPU ist Standard; GPU 0 benötigt eine separat eingerichtete CUDA-Version.

Das Paket models/citadel_20261114T212805Z_ce065480 ist vorausgewählt. Es enthält best.pt, classes.json und training-manifest.json. Immer gemeinsam austauschen. Stoppen, bevor ein Paket gewechselt wird. Keine Kalibrierung wird dauerhaft gespeichert.

Die Position wird anhand des Boxmittelpunkts dem kalibrierten Raster zugewiesen. Unsichere/mehrdeutige Zuordnungen erscheinen unbekannt. Die Farbe wird standardmäßig ab 0,60 übernommen; Erkennung ab 0,25. Drei stabile Auswertungen bestätigen, fünf ausbleibende Treffer leeren. Kein festes Zeitintervall und keine Garantie korrekter Erkennung. Die Live-Inferenzauflösung ist 640 px.

```powershell
& ./.venv/Scripts/python.exe -m unittest discover -s tests -v
```

Die Tests benötigen keine echte Kamera und verwenden teilweise einen lokalen HTTP-Testserver. Kamera und RFID werden nicht automatisch gestartet.
