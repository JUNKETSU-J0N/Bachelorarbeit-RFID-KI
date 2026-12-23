# Farblager
Windows-Prototyp zur Erfassung von Citadel-Farbtöpfen mit RFID oder YOLOv8 und Darstellung eines konfigurierbaren Regals.

## Inhalt und Voraussetzungen
- Angular: Weboberfläche mit Material, SCSS und deutschen JSON-Übersetzungen.
- Quarkus: REST-/WebSocket-Service, Bestand im Arbeitsspeicher, RFID-Anbindung.
- Python/yolo_execution: Live-Erkennung, Slotkalibrierung und Übermittlung an Quarkus.
- Python/yolo_training: Aufnahmeoberfläche, Datenprüfung und Modelltraining.
- data: gemeinsamer Farbkatalog. Die Ordnerstruktur beibehalten, da Angular und Maven diesen Ordner referenzieren.

Benötigt werden Windows 11, Node.js 24 LTS mit npm, ein JDK 21 (JAVA_HOME setzen) und Python 3.12 mit Tkinter. Maven wird über den beiliegenden Wrapper bereitgestellt; optional kann ein vorhandenes Maven verwendet werden. Die erstmalige Installation benötigt Internetzugang. Python-Umgebungen müssen lokal neu erstellt werden. Die README-Dateien der einzelnen Projekte enthalten die Installationsbefehle.

## Installation und Start
1. In Angular: npm ci.
2. Python-Umgebungen laut den beiden Projekt-READMEs einrichten.
3. PowerShell im entpackten Projektordner öffnen. In getrennten Terminals starten:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -Application backend
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -Application frontend
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -Application execution
```

Frontend: http://localhost:4200. Backend: http://localhost:8080. Die Dienste laufen, solange die jeweiligen Terminals geöffnet sind. Strg+C beendet die Konsolenprogramme. Die Kamera startet erst im Python-Fenster per Button.

## Live-Erkennung
In Angular Regalgröße setzen und KI-Modus aktivieren. In der Live-Anwendung Kameraindex und dieselbe Regalgröße wählen, Kamera starten und vier Regalecken markieren (oben links, oben rechts, unten rechts, unten links). Danach „An Quarkus senden“ aktivieren. Das beiliegende Modell ist vorausgewählt. Bei Kamerabewegung neu kalibrieren. Die Datenübertragung bleibt lokal.

## RFID
Windows und eine 64-Bit-JVM sowie das separat zu beschaffende Hersteller-SDK mit E7umf.dll (Win64) sind erforderlich. Das SDK ist nicht Bestandteil dieser Abgabe. Ohne DLL bleibt RFID deaktiviert; KI und Testansicht funktionieren unabhängig davon.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -Application backend -RfidSdkPath "C:/Pfad/E7umf.dll"
```

Hersteller-Konfigurationstool vorher schließen. RFID-Modus in Angular aktivieren. Ein Scan verlangt genau einen gültigen Tag. Neue Kennungen werden eingelagert, bereits erfasste Kennungen ausgelagert. Der Slotdialog bietet eine gezielte Zuordnung und manuellen Schutz. Die Anwendung beschreibt keine Tags.

## Daten und Grenzen
Moduswechsel und Konfiguration leeren den Bestand; Neustart verliert den RAM-Zustand. Kein Benutzerkonto, keine Datenbank und keine produktive Absicherung enthalten. Confidence-Schwellen und Stabilisierung sind konfigurierbare Prototypwerte, keine Zuverlässigkeitsgarantie. Sichtbare Etiketten wurden nicht maskiert; reine Farb-/Formerkennung ist damit nicht nachgewiesen. Das Modell wurde mit 355 Trainings- und 63 Validierungsbildern entwickelt; 28 Testbilder sind separat zurückgehalten. Es gibt keinen garantierten Echtzeitdurchsatz auf jedem Rechner. Das Modell wurde mit 960 px trainiert; die vorhandene Live-Inferenz verwendet weiterhin 640 px.

## Tests und Version
Testbefehle stehen in den Projekt-READMEs. Modell und Daten haben getrennte Versionsnachweise; release-manifest.json beschreibt die Abgabekopie. Die Kopie enthält keine installierten Abhängigkeiten, virtuellen Umgebungen oder kompilierten Builds. Die Trainingsdaten sind nicht Bestandteil dieses Repositorys. Für erneutes Training wird das separate Paket Abgabe_Trainingsdaten.zip benötigt (beim Autor anfragen); für die Live-Erkennung genügt das enthaltene Modell. Herstellerrechte, Fremdbibliothekslizenzen und die Lizenzbedingungen der YOLOv8-Ausgangsgewichte gelten unabhängig von dieser Zusammenstellung; dieses Paket erteilt keine zusätzlichen Nutzungsrechte. Lizenztexte des Maven-Wrappers bleiben erhalten.

Der mit Ultralytics gelieferte AGPL-3.0-Lizenztext liegt unter licenses/ultralytics/LICENSE. Ultralytics und die YOLO-Gewichte sind Komponenten dieses Prototyps; ihre Lizenzbedingungen sind bei Weiterverwendung zu beachten. Weitere Abhängigkeiten werden bei der Installation aus den angegebenen Paketquellen bezogen und bringen ihre jeweiligen Lizenzen mit.

Dokumentierte Prüfung des ursprünglichen Abgabepakets am 14.12.2026: Angular-Build und 25 Tests, Quarkus-Paketbuild und 26 Tests, Training 38 Tests, Ausführung 13 Tests erfolgreich. Beide Python-Projekte lassen sich als Pakete bauen. Datensatzprüfung und CPU-Laden des mitgelieferten Modells erfolgreich; keine neue Bewertung seiner Erkennungsqualität. Geprüft mit Node.js 24.19.0, Python 3.12.0, Maven 3.9.9 und OpenJDK 22.0.2 (Java-Kompilierungsziel 21). Der Angular-Build meldet weiterhin 539,85 kB bei 500 kB Warnbudget. Kein zusätzlicher Hardwaretest und keine neue Modellschulung für die Zusammenstellung durchgeführt.

## Stand der Git-Abgabekopie
Am 23.12.2026 wurden in einer separaten Kopie ausschließlich private Pfad- und Remote-Metadaten im Modellarchiv bereinigt, die Dokumentation ergänzt und die Prüfsummen aktualisiert. Tensor-Daten, Klassen, Trainingsparameter und Funktionscode sind unverändert. Die Herkunft und Nutzungsgrenzen des Farbkatalogs sind in data/README.md beschrieben. Eine unabhängige Wiederholung der 26 Backend-Tests am 23.12.2026 war erfolgreich. Weitere Prüfergebnisse stehen in release-manifest.json.

Das ursprüngliche und das bereinigte Modell wurden auf der CPU geladen: Alle 355 Einträge des Modellzustands und die zehn Klassen waren identisch; ein schwarzes Testbild (640 × 640 px) ergab in beiden Fällen keine Erkennungen. Das ist eine Funktionsprüfung, keine erneute Genauigkeitsbewertung.
