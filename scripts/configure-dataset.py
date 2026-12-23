import json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
dataset = root / 'Python/yolo_training/datasets/citadel-development-02'
yaml = dataset / 'data.yaml'
if not yaml.is_file():
    raise SystemExit('Datensatz zuerst nach Python/yolo_training/datasets/citadel-development-02 kopieren.')
lines = yaml.read_text(encoding='utf-8-sig').splitlines()
if sum(line.startswith('path:') for line in lines) != 1:
    raise SystemExit('Erwartet genau eine path-Zeile in data.yaml.')
lines = ['path: ' + json.dumps(dataset.as_posix(), ensure_ascii=False) if line.startswith('path:') else line for line in lines]
yaml.write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('Dataset-Pfad eingerichtet:', dataset)
