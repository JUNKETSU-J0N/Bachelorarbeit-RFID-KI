"""Lokale Tkinter-Oberfläche: Aufbauauftrag, Webcam-Vorschau und einzelne Aufnahmen."""

import json
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import cv2
from PIL import Image, ImageTk

from dataset import CATALOGUE, load_classes, prepare_dataset
from capture.camera import Camera
from capture.plans import CAPTURE_CONFIGURATIONS, build_plan
from capture.shortcuts import SpaceCapture
from capture.storage import CaptureStore


class CaptureUI:
    def __init__(self, root: tk.Tk, dataset_root: Path):
        self.root = root
        self.dataset_root = dataset_root.resolve()
        self.classes = load_classes()
        self.colours = {item["id"]: item for item in json.loads(CATALOGUE.read_text(encoding="utf-8"))["colors"]}
        self.camera = None
        self.store = None
        self.frame = None
        self.total = 0
        self.space_capture = SpaceCapture(root.after, root.after_cancel, self.capture, self.confirm_and_capture)
        self.plan = build_plan(2, 5, self.classes)
        self.position = 0
        self.configuration = tk.StringVar(value="2×5")
        self.camera_index = tk.StringVar(value="0")
        self.resolution = tk.StringVar(value="1920×1080")
        self.lighting = tk.StringVar(value="Referenzlicht / gut beleuchtet")
        self.angle = tk.StringVar(value="Frontal")
        self.distance = tk.StringVar(value="20")
        self.occlusion = tk.StringVar(value="Keine")
        self.notes = tk.StringVar()
        self.confirmed = tk.BooleanVar(value=False)
        self.png = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Kamera ist aus. Du kannst die Aufnahmeaufträge bereits durchsehen.")
        self.progress = tk.StringVar()
        self.camera_status = tk.StringVar(value="Noch kein Kamerabild")
        root.title("Citadel · Geführte Bildaufnahme")
        root.geometry("1280x900")
        root.minsize(1050, 820)
        root.configure(bg="#06110D")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background="#10241C", foreground="#F0F5ED", font=("Segoe UI", 10))
        style.configure("TFrame", background="#06110D")
        style.configure("TLabel", background="#06110D")
        style.configure("Title.TLabel", foreground="#C8FF00", font=("Segoe UI", 18, "bold"))
        style.configure("TButton", padding=9)
        style.configure("TEntry", fieldbackground="#F0F5ED", foreground="#06110D")
        style.configure("TCombobox", fieldbackground="#F0F5ED", foreground="#06110D")
        style.map("TCombobox", fieldbackground=[("readonly", "#F0F5ED")], foreground=[("readonly", "#06110D")])
        style.map("TButton", background=[("active", "#41602B")], foreground=[("disabled", "#87968E")])
        style.configure("TCheckbutton", background="#06110D")
        body = ttk.Frame(root, padding=18)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=0, minsize=420)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(1, weight=1)
        ttk.Label(body, text="Citadel · Bildaufnahme", style="Title.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 15))
        left_panel = ttk.Frame(body, padding=(0, 0, 15, 0))
        left_panel.grid(row=1, column=0, sticky="nsew")
        left_canvas = tk.Canvas(left_panel, width=420, background="#06110D", highlightthickness=0)
        scrollbar = ttk.Scrollbar(left_panel, orient="vertical", command=left_canvas.yview)
        scrollbar.pack(side="right", fill="y")
        left_canvas.pack(side="left", fill="both", expand=True)
        left_canvas.configure(yscrollcommand=scrollbar.set)
        left = ttk.Frame(left_canvas, padding=(0, 0, 5, 0))
        window = left_canvas.create_window((0, 0), window=left, anchor="nw")
        left.bind("<Configure>", lambda _: left_canvas.configure(scrollregion=left_canvas.bbox("all")))
        left_canvas.bind("<Configure>", lambda event: left_canvas.itemconfigure(window, width=event.width))
        right = ttk.Frame(body)
        right.grid(row=1, column=1, sticky="nsew")
        ttk.Label(left, text="Gewünschter Regalaufbau", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        config = ttk.Combobox(left, textvariable=self.configuration, values=[f"{rows}×{columns}" for rows, columns in CAPTURE_CONFIGURATIONS], state="readonly")
        config.pack(fill="x", pady=6)
        config.bind("<<ComboboxSelected>>", lambda _: self.change_plan())
        self.task_label = ttk.Label(left, wraplength=400)
        self.task_label.pack(anchor="w", pady=6)
        self.grid = tk.Canvas(left, height=210, background="#06110D", highlightthickness=0)
        self.grid.pack(fill="x", pady=6)
        self.grid.bind("<Configure>", lambda _: self.draw_grid())
        nav = ttk.Frame(left)
        nav.pack(fill="x", pady=6)
        ttk.Button(nav, text="← Vorheriger Auftrag", command=lambda: self.change_task(-1)).pack(side="left")
        ttk.Button(nav, text="Nächster Auftrag →", command=lambda: self.change_task(1)).pack(side="right")
        ttk.Label(left, text="Tatsächliche Aufnahmebedingungen", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 6))
        fields = ttk.Frame(left)
        fields.pack(fill="x")
        fields.columnconfigure(1, weight=1)
        for row, (label, variable, values) in enumerate([
            ("Licht", self.lighting, ["Referenzlicht / gut beleuchtet", "Dunkler", "Heller", "Warmes Licht", "Kühles Licht"]),
            ("Blickwinkel", self.angle, ["Frontal", "Leicht von links", "Leicht von rechts", "Von oben"]),
            ("Abstand (cm)", self.distance, None),
            ("Verdeckung", self.occlusion, ["Keine", "Teilweise"]),
            ("Notizen", self.notes, None),
        ]):
            ttk.Label(fields, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
            entry = ttk.Combobox(fields, textvariable=variable, values=values) if values else ttk.Entry(fields, textvariable=variable)
            entry.grid(row=row, column=1, sticky="ew", pady=3)
            variable.trace_add("write", lambda *_: self.invalidate_confirmation())
        ttk.Label(left, text="Licht, Winkel und Abstand sind frei einstellbar. Diese Aufträge sind ein erster Aufnahmeplan, keine vollständige Versuchsmatrix.", wraplength=400).pack(anchor="w", pady=10)
        ttk.Label(right, text="Webcam-Vorschau", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        camera_controls = ttk.Frame(right)
        camera_controls.pack(fill="x", pady=6)
        ttk.Label(camera_controls, text="Index").pack(side="left")
        ttk.Entry(camera_controls, textvariable=self.camera_index, width=4).pack(side="left", padx=5)
        ttk.Combobox(camera_controls, textvariable=self.resolution, values=["1920×1080", "1280×720", "640×480"], state="readonly", width=12).pack(side="left", padx=5)
        self.connect_button = ttk.Button(camera_controls, text="Kamera verbinden", command=self.connect_camera)
        self.connect_button.pack(side="left", padx=5)
        ttk.Button(camera_controls, text="Kamera stoppen", command=self.stop_camera).pack(side="left")
        # Das Bild darf keine größere Layout-Anforderung erzeugen. Der Container
        # erhält nur den Platz, der neben den Bedienelementen übrig bleibt.
        self.preview_area = tk.Frame(right, height=150, width=1, background="#10241C")
        self.preview_area.pack(fill="both", expand=True, pady=8)
        self.preview = tk.Label(self.preview_area, text="Kamera nicht verbunden", background="#10241C", foreground="#F0F5ED", anchor="center")
        self.preview.place(x=0, y=0, relwidth=1, relheight=1)
        ttk.Label(right, textvariable=self.camera_status, wraplength=580).pack(anchor="w", pady=5)
        ttk.Checkbutton(right, text="Aufbau entspricht dem Auftrag; Bedingungen stimmen", variable=self.confirmed).pack(anchor="w", pady=5)
        ttk.Checkbutton(right, text="Zusätzlich PNG aus demselben Bild als Referenz speichern", variable=self.png).pack(anchor="w", pady=5)
        self.save_button = ttk.Button(right, text="Bild aufnehmen · JPEG 95 / 4:4:4", command=self.capture, state="disabled")
        self.save_button.pack(fill="x", pady=8)
        ttk.Label(right, text="Leertaste: aufnehmen · zweimal in 400 ms: bestätigen und aufnehmen.\n← / →: vorheriger / nächster Auftrag. In Eingabefeldern bleiben die Tasten normal.", wraplength=580).pack(anchor="w", pady=4)
        ttk.Button(right, text="Neue unabhängige Aufnahmeserie", command=self.new_series).pack(fill="x")
        ttk.Label(right, textvariable=self.progress, wraplength=580).pack(anchor="w", pady=8)
        ttk.Label(right, textvariable=self.status, wraplength=580).pack(anchor="w", pady=8)
        ttk.Label(body, text=f"Datenablage: {self.dataset_root}\nJPEG ist verlustbehaftet; PNG-Vergleich vor der großen Sammlung prüfen. Noch keine Annotation oder automatische Aufteilung.", wraplength=1200).grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 0))
        # Vor Widget-/Klassenbindings: Leertaste darf keinen fokussierten Button
        # oder eine Checkbox zusätzlich betätigen. Eingabefelder bleiben normal.
        self.space_tag = f"CaptureSpace_{id(self)}"
        root.bind_class(self.space_tag, "<KeyPress-space>", self.space_press)
        root.bind_class(self.space_tag, "<KeyRelease-space>", self.space_release)
        root.bind_class(self.space_tag, "<KeyPress-Left>", lambda event: self.navigate_key(event, -1))
        root.bind_class(self.space_tag, "<KeyPress-Right>", lambda event: self.navigate_key(event, 1))
        root.bind_class(self.space_tag, "<FocusOut>", lambda _: self.space_capture.cancel())
        self.bind_space_widgets(root)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.update_task()
        self.timer = root.after(100, self.tick)

    def bind_space_widgets(self, widget):
        widget.bindtags((self.space_tag, *widget.bindtags()))
        for child in widget.winfo_children():
            self.bind_space_widgets(child)

    @staticmethod
    def is_input(widget):
        return widget.winfo_class() in {"Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "TCombobox"}

    def space_press(self, event):
        if self.is_input(event.widget):
            self.space_capture.cancel()
            return None
        self.space_capture.press()
        return "break"

    def space_release(self, event):
        self.space_capture.release()
        return None if self.is_input(event.widget) else "break"

    def navigate_key(self, event, delta):
        if self.is_input(event.widget):
            return None
        self.space_capture.cancel()
        self.change_task(delta)
        return "break"

    def invalidate_confirmation(self):
        self.space_capture.cancel()
        self.confirmed.set(False)

    def confirm_and_capture(self):
        self.confirmed.set(True)
        self.capture()

    @property
    def task(self):
        return self.plan[self.position]

    def update_task(self):
        placement = "\n".join(f"{self.colours[colour]['name']} in Slot {slot}" for slot, colour in self.task.placements)
        self.task_label.configure(text=f"Auftrag {self.position + 1} / {len(self.plan)} · {self.task.rows}×{self.task.columns}\n" + (placement + "\nAlle anderen Slots leer." if placement else "Regal vollständig leer."))
        self.store = None
        self.invalidate_confirmation()
        self.progress.set(f"Gespeicherte Bilder in diesem UI-Lauf: {self.total}. Neue Serie beginnt mit der nächsten Aufnahme.")
        self.draw_grid()

    def draw_grid(self):
        self.grid.delete("all")
        width = max(400, self.grid.winfo_width())
        cell_width = width / self.task.columns
        cell_height = 210 / self.task.rows
        placements = dict(self.task.placements)
        for index in range(self.task.rows * self.task.columns):
            slot = index + 1
            colour = self.colours.get(placements.get(slot))
            x = index % self.task.columns * cell_width
            y = index // self.task.columns * cell_height
            self.grid.create_rectangle(x + 2, y + 2, x + cell_width - 2, y + cell_height - 2, fill=colour["hex"] if colour else "#10241C", outline="#41602B")
            if colour:
                hex_value = colour["hex"].lstrip("#")
                channels = [int(hex_value[i:i+2], 16) for i in (0, 2, 4)]
                text_colour = "#06110D" if sum(channels) > 380 else "white"
            else:
                text_colour = "#F0F5ED"
            self.grid.create_text(x + cell_width/2, y + cell_height/2, text=str(slot), fill=text_colour, font=("Segoe UI", 11, "bold"))

    def change_task(self, delta):
        next_position = max(0, min(len(self.plan) - 1, self.position + delta))
        if next_position == self.position:
            return
        self.position = next_position
        self.update_task()

    def change_plan(self):
        rows, columns = map(int, self.configuration.get().split("×"))
        self.plan = build_plan(rows, columns, self.classes)
        self.position = 0
        self.update_task()

    def new_series(self):
        self.store = None
        self.invalidate_confirmation()
        self.status.set("Für eine unabhängige Serie den Aufbau neu herstellen. Ähnliche Wiederholungen zusammenhalten; nicht nur eine neue ID vergeben.")

    def connect_camera(self):
        if self.camera and self.camera.thread.is_alive():
            self.status.set("Kamera zuerst stoppen; auf das Schließen der Verbindung warten.")
            return
        try:
            index = int(self.camera_index.get())
            width, height = map(int, self.resolution.get().split("×"))
            if index < 0:
                raise ValueError()
        except ValueError:
            self.status.set("Bitte einen Kameraindex ab 0 wählen.")
            return
        self.invalidate_confirmation()
        self.store = None
        self.camera = Camera(index, width, height)
        self.status.set("Kamera wird geöffnet. Tatsächliche Auflösung erscheint unter der Vorschau.")

    def stop_camera(self):
        if self.camera:
            self.camera.stop()
        self.frame = None
        self.invalidate_confirmation()
        self.preview.configure(image="", text="Kamera gestoppt")
        self.preview.image = None

    def tick(self):
        self.frame = self.camera.snapshot() if self.camera else None
        if self.frame is not None:
            height, width = self.frame.shape[:2]
            image = Image.fromarray(cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB))
            image.thumbnail((max(1, self.preview_area.winfo_width()), max(1, self.preview_area.winfo_height())))
            photo = ImageTk.PhotoImage(image)
            self.preview.configure(image=photo, text="")
            self.preview.image = photo
            self.camera_status.set(f"Tatsächlich: {width}×{height} · angefordert: {self.camera.requested_size[0]}×{self.camera.requested_size[1]}. Aufnahme bleibt unverkleinert.")
        elif self.camera:
            self.camera_status.set("Kamera gestoppt" if self.camera.stopped.is_set() else self.camera.error or "Warte auf ein frisches Kamerabild …")
            self.preview.configure(image="", text="Kein aktuelles Kamerabild")
            self.preview.image = None
        self.save_button.configure(state="normal" if self.frame is not None and self.confirmed.get() else "disabled")
        self.timer = self.root.after(100, self.tick)

    def capture(self):
        self.space_capture.cancel()
        if not self.confirmed.get() or not self.camera:
            self.status.set("Bitte Aufbau und Bedingungen bestätigen und Kamera verbinden.")
            return
        # Beim Klick neu lesen, niemals ein altes Vorschau-Bild speichern.
        frame = self.camera.snapshot()
        if frame is None:
            self.status.set("Kein frisches Kamerabild verfügbar. Es wurde nichts gespeichert.")
            return
        try:
            distance = float(self.distance.get().replace(",", "."))
            if not 0 < distance < float("inf"):
                raise ValueError("Abstand muss eine positive endliche Zahl sein.")
            conditions = {"distance_cm": distance, "lighting": self.lighting.get().strip(), "angle": self.angle.get().strip(), "occlusion": self.occlusion.get().strip(), "notes": self.notes.get().strip()}
            if not all(conditions[key] for key in ("lighting", "angle", "occlusion")):
                raise ValueError("Licht, Winkel und Verdeckung angeben.")
            if self.store is None:
                self.store = CaptureStore(self.dataset_root)
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            result = self.store.save(image, self.task, conditions, {
                "index": self.camera.index, "width": image.width, "height": image.height,
                "requested_width": self.camera.requested_size[0], "requested_height": self.camera.requested_size[1],
                "backend": "DirectShow", "opencv_version": cv2.__version__,
            }, self.png.get())
            self.total += 1
            self.status.set(f"Gespeichert: {result['files'][0]['name']}\nDie Töpfe müssen später im Bild annotiert werden.")
            self.progress.set(f"Dieser UI-Lauf: {self.total} Bilder · aktuelle Serie: {self.store.count} · {self.store.bytes_written / 1024**2:.2f} MiB einschließlich PNG/Metadaten")
        except (OSError, ValueError) as error:
            self.status.set(f"Aufnahme nicht gespeichert: {error}")

    def close(self):
        self.space_capture.cancel()
        for sequence in ("<KeyPress-space>", "<KeyRelease-space>", "<KeyPress-Left>", "<KeyPress-Right>", "<FocusOut>"):
            self.root.unbind_class(self.space_tag, sequence)
        if self.camera:
            self.camera.stop()
        self.root.after_cancel(self.timer)
        self.root.destroy()


def run(dataset_root: Path):
    prepare_dataset(dataset_root)
    root = tk.Tk()
    CaptureUI(root, dataset_root)
    root.mainloop()
