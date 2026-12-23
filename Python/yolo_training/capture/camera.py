"""Kamera-I/O im Worker; Tkinter bleibt bedienbar und wird nur im UI-Thread angesprochen."""

import threading
import time

import cv2


class Camera:
    def __init__(self, index: int, width: int, height: int):
        self.index = index
        self.requested_size = (width, height)
        self._lock = threading.Lock()
        self._frame = None
        self._timestamp = 0.0
        self.error = "Kamera wird geöffnet …"
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        camera = None
        try:
            camera = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
            if not camera.isOpened():
                self.error = "Kamera nicht verfügbar. Index prüfen und andere Kamera-Anwendungen schließen."
                return
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, self.requested_size[0])
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self.requested_size[1])
            while not self.stopped.is_set():
                ok, frame = camera.read()
                if not ok:
                    self.error = "Kein Kamerabild empfangen. Verbindung prüfen und Kamera neu verbinden."
                    break
                with self._lock:
                    self._frame = frame
                    self._timestamp = time.monotonic()
                    self.error = ""
        except Exception as error:
            self.error = f"Kamerafehler: {error}"
        finally:
            if camera is not None:
                camera.release()

    def snapshot(self):
        with self._lock:
            if self.stopped.is_set() or self.error or self._frame is None or time.monotonic() - self._timestamp > 2:
                return None
            return self._frame.copy()

    def stop(self):
        self.stopped.set()
