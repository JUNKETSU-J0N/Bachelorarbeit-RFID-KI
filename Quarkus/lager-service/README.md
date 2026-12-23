# Quarkus Webservice
Voraussetzungen: JDK 21 mit JAVA_HOME, Internetzugang für den Maven-Wrapper und Abhängigkeiten.
Im Ordner Quarkus/lager-service:

```powershell
.\mvnw.cmd quarkus:dev
```

Alternativ empfohlen: Startskript in der zentralen README. Dieses setzt zusätzlich ein lokales JVM-Socketverzeichnis für Windows. Service: http://localhost:8080.

```powershell
.\mvnw.cmd test
.\mvnw.cmd package
java -jar target/quarkus-app/quarkus-run.jar
```

Bei von laufendem Devserver gesperrten Builddateien diesen vor dem Paketbuild selbst beenden.
GET /api/shelf liefert den Zustand, /ws/shelf die Zustandsänderungen. REST-Befehle steuern Konfiguration, Modus, Slots und manuelle Korrekturen. Quarkus verwaltet Sitzungen, Revisionen und Messschutz. Neustart setzt den Bestand zurück.

RFID: Die Win64-E7umf.dll des Herstellers separat bereitstellen. Aufruf mit -Drfid.sdk.path=C:/Pfad/E7umf.dll oder RfidSdkPath-Parameter des zentralen Startskripts. Ohne DLL nur KI-/Testbetrieb. /api/rfid/probe liest ohne Buchung, /api/rfid/scan bucht anhand eines einzigen Tags. Die Tests verwenden einen simulierten Reader und benötigen keine Hardware.

Hersteller/Bezugsweg: [Fongwah UHF-U2 Reader](https://en1.fongwah.com/products/UHF-U2-reader). Das passende Windows-x64-SDK ist separat beim Hersteller zu beziehen; die genaue SDK-Version ist in diesem Abgabepaket nicht dokumentiert.
