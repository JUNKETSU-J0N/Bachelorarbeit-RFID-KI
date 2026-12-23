import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import cv2
from PIL import Image, ImageTk
from .backend import Backend, context
from .camera import Camera
from .recognition import ModelBundle, ShelfGrid, Stabilizer, assign

PROJECT = Path(__file__).resolve().parents[1]
MODELS = PROJECT / 'models'
DEFAULT_BUNDLE = MODELS / 'citadel_20261114T212805Z_ce065480'

class LiveUI:
    def __init__(self, root):
        self.root = root
        root.title('Citadel · Live-KI (Prototypmodell)')
        root.geometry('1200x820')
        self.camera = self.worker = None
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.options = {}
        self.generation = 0
        self.messages = queue.Queue(maxsize=2)
        self.frame = None
        self.corners = []
        self.image_geometry = None
        available = all((DEFAULT_BUNDLE / name).is_file()
                        for name in ('best.pt', 'classes.json', 'training-manifest.json'))
        self.bundle = tk.StringVar(value=str(DEFAULT_BUNDLE) if available else '')
        self.status = tk.StringVar()
        self.index = tk.StringVar(value='1')
        self.rows, self.columns = tk.StringVar(value='2'), tk.StringVar(value='5')
        self.threshold = tk.StringVar(value='0.60')
        self.frames, self.empty = tk.StringVar(value='3'), tk.StringVar(value='5')
        self.url = tk.StringVar(value='http://127.0.0.1:8080')
        self.send = tk.BooleanVar(value=False)
        self.device = tk.StringVar(value='cpu')
        body = ttk.Frame(root, padding=12)
        body.pack(fill='both', expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        controls = ttk.Frame(body, width=310)
        controls.grid(row=0, column=0, sticky='ns', padx=(0,12))
        ttk.Label(controls, text='Live-KI · Prototyp', font=('Segoe UI',14,'bold')).pack(anchor='w')
        ttk.Button(controls, text='Modellpaket-Ordner wählen', command=self.choose_bundle).pack(fill='x', pady=6)
        ttk.Entry(controls, textvariable=self.bundle, width=36).pack(fill='x')
        for title, var in [('Kameraindex',self.index), ('Reihen',self.rows), ('Spalten',self.columns),
                           ('Confidence-Schwelle (0,25–1)',self.threshold), ('Stabile Ergebnisse (Anzahl)',self.frames),
                           ('Leeren nach Ergebnissen (Anzahl)',self.empty), ('Backend-Adresse',self.url)]:
            ttk.Label(controls, text=title).pack(anchor='w', pady=(6,0))
            ttk.Entry(controls, textvariable=var).pack(fill='x')
        ttk.Label(controls, text='Ausführung').pack(anchor='w', pady=(6,0))
        ttk.Combobox(controls, textvariable=self.device, values=['cpu','0'], state='readonly').pack(fill='x')
        ttk.Checkbutton(controls, text='An Quarkus senden', variable=self.send, command=self.apply_options).pack(anchor='w', pady=8)
        ttk.Button(controls, text='Einstellungen übernehmen', command=self.apply_options).pack(fill='x')
        ttk.Button(controls, text='Kamera + Erkennung starten', command=self.start).pack(fill='x', pady=6)
        ttk.Button(controls, text='Stoppen', command=self.stop).pack(fill='x')
        ttk.Button(controls, text='Regalecken neu markieren', command=self.reset_corners).pack(fill='x', pady=6)
        ttk.Label(controls, text='Vier Klicks im Bild:\n1 oben links · 2 oben rechts\n3 unten rechts · 4 unten links\n\nAußengrenzen des Slotrasters markieren.\nKamera/Regal danach fest stehen lassen.\n\nRegalgröße muss Angular entsprechen.\nDort KI-Modus aktivieren.\n\nSchwellen/Stabilisierung sind vorläufig.\nEtiketten können mitgelernt werden.', wraplength=300).pack(anchor='w', pady=8)
        self.canvas = tk.Canvas(body, background='#10241C', highlightthickness=0)
        self.canvas.grid(row=0, column=1, sticky='nsew')
        self.canvas.bind('<Button-1>', self.mark_corner)
        self.canvas.bind('<Configure>', lambda _: self.draw())
        ttk.Label(body, textvariable=self.status, wraplength=1100).grid(row=1,column=0,columnspan=2,sticky='ew',pady=10)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.poll_id = root.after(100,self.poll)
        self.apply_options()
        self.status.set('Kamera ist aus. Neues Prototypmodell vorausgewählt.' if available
                        else 'Kamera ist aus. Modellpaket wählen, dann starten.')

    def choose_bundle(self):
        path = filedialog.askdirectory(initialdir=str(MODELS if MODELS.is_dir() else PROJECT))
        if path:
            self.bundle.set(path)

    def apply_options(self):
        try:
            rows, columns = int(self.rows.get()), int(self.columns.get())
            confidence = float(self.threshold.get().replace(',','.'))
            frames, empty = int(self.frames.get()), int(self.empty.get())
            if rows < 1 or columns < 1 or rows*columns > 20 or not .25 <= confidence <= 1 or frames < 1 or empty < 1:
                raise ValueError()
            with self.lock:
                if self.options and (rows,columns) != (self.options['rows'],self.options['columns']):
                    self.corners = []
                self.generation += 1
                self.options = dict(rows=rows,columns=columns,threshold=confidence,frames=frames,empty=empty,
                                    corners=list(self.corners),send=self.send.get(),url=self.url.get(),generation=self.generation)
            self.status.set('Einstellungen übernommen. Nach Regal-/Kameraänderung Ecken neu markieren.')
            return True
        except ValueError:
            self.status.set('Ungültige Einstellungen: positive ganze Zahlen, maximal 20 Slots, Confidence 0,25–1.')
            return False

    def reset_corners(self):
        self.corners = []
        self.apply_options()
        self.status.set('Vier Regalecken im Uhrzeigersinn anklicken, beginnend oben links.')

    def mark_corner(self,event):
        if self.frame is None or not self.image_geometry or len(self.corners)==4:
            return
        x,y,w,h = self.image_geometry
        point = ((event.x-x)/w,(event.y-y)/h)
        if not all(0 <= v <= 1 for v in point):
            return
        self.corners.append(point)
        if len(self.corners)==4:
            try:
                ShelfGrid(self.corners,int(self.rows.get()),int(self.columns.get()))
            except ValueError as error:
                self.corners=[]
                self.apply_options()
                self.status.set(str(error))
                return
        self.apply_options()
        self.status.set(f'{len(self.corners)}/4 Ecken markiert. Raster im Bild kontrollieren.')
        self.draw()

    def start(self):
        if self.worker and self.worker.is_alive():
            self.status.set('Erkennung läuft oder stoppt noch. Bitte warten.')
            return
        if self.camera and self.camera.thread.is_alive():
            self.status.set('Kamera schließt noch. Bitte warten.')
            return
        try:
            index = int(self.index.get())
            if index < 0 or not self.bundle.get():
                raise ValueError()
        except ValueError:
            self.status.set('Modellpaket wählen und gültigen Kameraindex angeben.')
            return
        if not self.apply_options():
            return
        self.reset_corners()
        self.stop_event = threading.Event()
        self.worker = threading.Thread(target=self.loop,args=(self.bundle.get(),index,self.device.get()),daemon=True)
        self.worker.start()

    def emit(self, frame, text):
        try:
            self.messages.put_nowait((frame,text))
        except queue.Full:
            try: self.messages.get_nowait()
            except queue.Empty: pass
            try: self.messages.put_nowait((frame,text))
            except queue.Full: pass

    def loop(self,bundle,index,device):
        camera = None
        try:
            self.emit(None,'Modellpaket wird geladen …')
            model = ModelBundle(bundle)
            camera = Camera(index,(1920,1080))
            self.camera = camera
            old_key = None
            previous_timestamp = None
            stabilizer = Stabilizer()
            while not self.stop_event.is_set():
                sample = camera.snapshot()
                if sample is None:
                    self.emit(None,camera.error or 'Warte auf frisches Kamerabild …')
                    stabilizer = Stabilizer()
                    self.stop_event.wait(.2)
                    continue
                timestamp,frame = sample
                if timestamp == previous_timestamp:
                    self.stop_event.wait(.02)
                    continue
                previous_timestamp = timestamp
                with self.lock: options = dict(self.options)
                state = None
                backend = Backend(options['url'])
                message = 'Lokale Vorschau; kein Versand.'
                if options['send']:
                    try:
                        state = backend.state()
                        message = 'KI-Modus in Angular aktivieren.' if state['mode']!='ki' else 'Backend verbunden.'
                    except Exception as error:
                        message = 'Backend nicht erreichbar: '+str(error)
                captured = context(state) if state else None
                key = (options['generation'],captured)
                if key != old_key:
                    stabilizer = Stabilizer(options['frames'],options['empty'])
                    old_key = key
                # Zustand vor Aufnahme erneut erfassen, danach frisches Frame wählen.
                sample = camera.snapshot()
                if sample is None: continue
                timestamp,frame = sample
                previous_timestamp = timestamp
                detections = model.predict(frame,device)
                grid = None
                if len(options['corners'])==4:
                    grid = ShelfGrid(options['corners'],options['rows'],options['columns'])
                    items = stabilizer.update(assign(detections,grid,model.mapping,options['threshold']))
                    with self.lock: unchanged = options['generation']==self.generation
                    fresh = time.monotonic()-timestamp <= 3 and camera.snapshot() is not None
                    if options['send'] and state and unchanged and fresh and not self.stop_event.is_set():
                        if (options['rows'],options['columns']) != (state['configuration']['rows'],state['configuration']['columns']):
                            message = 'Regalgröße passt nicht zu Quarkus. Größe übernehmen und Ecken neu markieren.'
                        elif state['mode']=='ki':
                            try:
                                def obsolete():
                                    with self.lock: return self.stop_event.is_set() or options['generation']!=self.generation or time.monotonic()-timestamp>3
                                sent = backend.publish(captured,items,obsolete)
                                message = 'Stabile Slots synchronisiert; manuell geschützte Slots bleiben erhalten.' if sent else 'Kontext geändert oder Bild zu alt; Ergebnis verworfen.'
                            except Exception as error:
                                stabilizer = Stabilizer(options['frames'],options['empty'])
                                message = 'Versand abgewiesen/unterbrochen: '+str(error)
                    elif not fresh:
                        message = 'Auswertung zu alt oder Kamera ohne frisches Bild; kein Versand.'
                else:
                    message += ' Bitte vier Regalecken markieren.'
                height,width = frame.shape[:2]
                for d in detections:
                    x1,y1,x2,y2 = [int(v*(width if i%2==0 else height)) for i,v in enumerate(d.box)]
                    colour = (0,220,100) if d.confidence>=options['threshold'] else (0,180,255)
                    cv2.rectangle(frame,(x1,y1),(x2,y2),colour,2)
                    name = model.mapping[d.class_id]['name']
                    cv2.putText(frame,f'{name} {d.confidence:.2f}',(x1,max(20,y1-5)),cv2.FONT_HERSHEY_SIMPLEX,.55,colour,2)
                if grid:
                    for segment in grid.lines():
                        p1,p2 = [tuple(int(v*(width if i==0 else height)) for i,v in enumerate(point)) for point in segment]
                        cv2.line(frame,p1,p2,(255,230,0),2)
                self.emit(frame,f'{width}×{height} · {len(detections)} Treffer · '+message)
                self.stop_event.wait(.1)
        except Exception as error:
            self.emit(None,'Erkennung beendet: '+str(error))
        finally:
            if camera: camera.stop()

    def draw(self):
        self.canvas.delete('all')
        if self.frame is None:
            self.image_geometry = None
            self.canvas.create_text(20,20,anchor='nw',fill='white',text='Kein Kamerabild')
            return
        image = Image.fromarray(cv2.cvtColor(self.frame,cv2.COLOR_BGR2RGB))
        image.thumbnail((max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height())))
        self.photo = ImageTk.PhotoImage(image)
        x=(self.canvas.winfo_width()-image.width)/2
        y=(self.canvas.winfo_height()-image.height)/2
        self.image_geometry = (x,y,image.width,image.height)
        self.canvas.create_image(x,y,anchor='nw',image=self.photo)
        for i,(cx,cy) in enumerate(self.corners):
            px,py=x+cx*image.width,y+cy*image.height
            self.canvas.create_oval(px-5,py-5,px+5,py+5,fill='#C8FF00')
            self.canvas.create_text(px+12,py,text=str(i+1),fill='#C8FF00')

    def poll(self):
        try:
            while True:
                frame,text = self.messages.get_nowait()
                self.frame = frame
                self.status.set(text)
        except queue.Empty: pass
        self.draw()
        self.poll_id = self.root.after(100,self.poll)

    def stop(self):
        self.stop_event.set()
        if self.camera: self.camera.stop()
        with self.lock: self.generation+=1
        self.frame=None
        self.corners=[]
        self.status.set('Stop angefordert; laufender Zugriff wird beendet. Kein weiterer Versand.')
        self.draw()

    def close(self):
        self.stop()
        self.root.after_cancel(self.poll_id)
        self.root.destroy()

def run():
    root=tk.Tk()
    LiveUI(root)
    root.mainloop()
