import threading
import time
import cv2

class Camera:
    def __init__(self, index, size):
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.latest = None
        self.error = ''
        self.thread = threading.Thread(target=self.read, args=(index, size), daemon=True)
        self.thread.start()

    def read(self, index, size):
        capture = None
        try:
            capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
            if not capture.isOpened():
                raise RuntimeError('Kamera konnte nicht geöffnet werden.')
            while not self.stop_event.is_set():
                ok, frame = capture.read()
                if not ok:
                    raise RuntimeError('Kamera liefert kein Bild.')
                with self.lock:
                    self.latest = (time.monotonic(), frame)
        except Exception as error:
            self.error = str(error)
        finally:
            if capture is not None:
                capture.release()
            with self.lock:
                self.latest = None

    def snapshot(self):
        with self.lock:
            if self.latest is None or time.monotonic()-self.latest[0] > 1:
                return None
            timestamp, frame = self.latest
            return timestamp, frame.copy()

    def stop(self):
        self.stop_event.set()
