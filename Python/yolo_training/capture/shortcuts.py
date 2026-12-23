"""Einzel-/Doppelbetätigung unterscheiden, ohne Tastaturwiederholung aufzunehmen."""


class SpaceCapture:
    WINDOW_MS = 400

    def __init__(self, schedule, cancel_timer, single, double):
        self.schedule = schedule
        self.cancel_timer = cancel_timer
        self.single = single
        self.double = double
        self.pending = None
        self.pressed = False

    def press(self):
        if self.pressed:
            return
        self.pressed = True
        if self.pending is not None:
            self.cancel()
            self.double()
        else:
            self.pending = self.schedule(self.WINDOW_MS, self._single)

    def release(self):
        self.pressed = False

    def _single(self):
        self.pending = None
        self.single()

    def cancel(self):
        if self.pending is not None:
            self.cancel_timer(self.pending)
            self.pending = None
