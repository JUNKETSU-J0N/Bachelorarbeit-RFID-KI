import json
from dataclasses import dataclass
from pathlib import Path
import cv2
import numpy as np

@dataclass(frozen=True)
class Detection:
    box: tuple
    class_id: int
    confidence: float

class ShelfGrid:
    def __init__(self, corners, rows, columns):
        if not (type(rows) is int and type(columns) is int and rows > 0 and columns > 0 and rows * columns <= 20):
            raise ValueError('Regalgröße ungültig.')
        points = np.asarray(corners, dtype=np.float32)
        if points.shape != (4, 2) or not np.isfinite(points).all() or (points < 0).any() or (points > 1).any():
            raise ValueError('Vier gültige Regalecken erforderlich.')
        contour = points.reshape(-1, 1, 2)
        if not cv2.isContourConvex(contour) or cv2.contourArea(contour, oriented=True) <= .001:
            raise ValueError('Ecken im Uhrzeigersinn: oben links, oben rechts, unten rechts, unten links.')
        self.rows, self.columns, self.corners = rows, columns, points
        self.transform = cv2.getPerspectiveTransform(points, np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]))
        self.inverse = np.linalg.inv(self.transform)

    def slot(self, x, y):
        point = cv2.perspectiveTransform(np.float32([[[x, y]]]), self.transform)[0, 0]
        if not (0 <= point[0] < 1 and 0 <= point[1] < 1):
            return None
        return int(point[1] * self.rows) * self.columns + int(point[0] * self.columns) + 1

    def lines(self):
        segments = [((i/self.columns, 0), (i/self.columns, 1)) for i in range(self.columns+1)]
        segments += [((0, i/self.rows), (1, i/self.rows)) for i in range(self.rows+1)]
        return [cv2.perspectiveTransform(np.float32([segment]), self.inverse)[0] for segment in segments]

def assign(detections, grid, mapping, threshold):
    candidates = {slot: [] for slot in range(1, grid.rows * grid.columns + 1)}
    for d in detections:
        x1, y1, x2, y2 = d.box
        slot = grid.slot((x1+x2)/2, (y1+y2)/2)
        if slot is not None:
            candidates[slot].append(d)
    items = {}
    for slot, found in candidates.items():
        if not found:
            items[slot] = None
        elif len(found) != 1:
            items[slot] = {'colourId': None, 'confidence': max(d.confidence for d in found)}
        else:
            d = found[0]
            items[slot] = {'colourId': mapping[d.class_id]['catalogue_id'] if d.confidence >= threshold else None, 'confidence': d.confidence}
    return items

class Stabilizer:
    def __init__(self, frames=3, empty_frames=5):
        self.frames, self.empty_frames, self.history = frames, empty_frames, {}

    def update(self, items):
        ready = {}
        for slot, item in items.items():
            key = ('empty',) if item is None else ('item', item['colourId'])
            previous, count = self.history.get(slot, (None, 0))
            count = count+1 if previous == key else 1
            self.history[slot] = (key, count)
            if count >= (self.empty_frames if item is None else self.frames):
                ready[slot] = item
        return ready

class ModelBundle:
    def __init__(self, directory):
        directory = Path(directory)
        if not all((directory/name).is_file() for name in ('best.pt','classes.json','training-manifest.json')):
            raise ValueError('Unvollständiges Paket: best.pt, classes.json und training-manifest.json erforderlich.')
        manifest = json.loads((directory/'training-manifest.json').read_text(encoding='utf-8'))
        if manifest.get('status') != 'completed':
            raise ValueError('Modellpaket ist nicht erfolgreich abgeschlossen.')
        self.mapping = json.loads((directory/'classes.json').read_text(encoding='utf-8'))
        root = Path(__file__).resolve().parents[3]
        selection = json.loads((root/'Python/yolo_training/config/classes.json').read_text(encoding='utf-8'))['catalogue_ids']
        catalog = {c['id']:c['name'] for c in json.loads((root/'data/citadel-colours.json').read_text(encoding='utf-8'))['colors']}
        expected = [{'class_id':i, 'catalogue_id':colour, 'name':catalog[colour]} for i, colour in enumerate(selection)]
        if self.mapping != expected:
            raise ValueError('Mapping passt nicht zu den bestätigten zehn Klassen.')
        from ultralytics import YOLO
        self.model = YOLO(str(directory/'best.pt'))
        if self.model.task != 'detect' or self.model.names != {i:c['name'] for i,c in enumerate(self.mapping)}:
            raise ValueError('Modelltyp oder Klassen passen nicht zum Paket.')

    def predict(self, frame, device='cpu'):
        result = self.model.predict(frame, device=device, imgsz=640, conf=.25, verbose=False)[0]
        height, width = frame.shape[:2]
        return [Detection(tuple(float(v)/(width if i%2==0 else height) for i,v in enumerate(box)), int(label), float(conf))
                for box,label,conf in zip(result.boxes.xyxy.cpu().tolist(), result.boxes.cls.cpu().tolist(), result.boxes.conf.cpu().tolist())]
