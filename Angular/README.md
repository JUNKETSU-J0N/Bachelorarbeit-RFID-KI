# Angular Frontend
Voraussetzungen: Node.js 24 LTS, npm; Quarkus unter Port 8080.
Im Ordner Angular:

```powershell
npm ci
npm start
```

Öffnen: http://localhost:4200. REST und WebSocket werden über proxy.conf.json an Quarkus weitergeleitet. Nach Proxyänderungen neu starten.
Regal konfigurieren (maximal 20 Slots), Messmodus KI oder RFID wählen. Moduswechsel leert die Anzeige. Cards öffnen den Dialog für manuelle Korrekturen und Schutz. Die Testseite füllt das konfigurierte Regal mit Zufallsfarben, nicht mit Messwerten.

```powershell
npm test -- --watch=false
npm run build
```

Ausgabe: dist/lager-frontend/browser. Farbkatalog unter ../data nicht entfernen. Der Produktionsbuild besitzt eine bestehende Warnung zum 500-kB-Startbudget; sie verhindert den Build nicht.
