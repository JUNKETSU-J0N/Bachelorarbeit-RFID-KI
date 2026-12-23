package de.bachelor.lager.rfid.internal;

import de.bachelor.lager.rfid.model.ScanRequest;
import de.bachelor.lager.rfid.model.ScanResult;
import de.bachelor.lager.rfid.model.ReaderProbe;
import de.bachelor.lager.shelf.internal.ShelfService;
import de.bachelor.lager.shelf.internal.ColourCatalogue;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.WebApplicationException;
import org.jboss.logging.Logger;
import org.jboss.logging.MDC;

@ApplicationScoped
public class ReaderScanService {
    private static final Logger LOG = Logger.getLogger(ReaderScanService.class);
    @Inject ReaderProbeService reader;
    @Inject ShelfService shelf;
    @Inject ColourCatalogue catalogue;

    public synchronized ScanResult scan(ScanRequest request) {
        return scan(request, null);
    }

    public synchronized ScanResult scan(ScanRequest request, Integer targetSlot) {
        String id = ReaderLog.text(request == null ? null : request.requestId());
        Object previousContext = MDC.get("rfidScanId");
        MDC.put("rfidScanId", id);
        try {
            LOG.infof("RFID Scan [%s] | Start | Sitzung=%s | Revision=%s", id,
                    ReaderLog.text(request == null ? null : request.measurementSession()), request == null ? null : request.expectedRevision());
            ScanResult result = perform(request, targetSlot);
            LOG.infof("RFID Scan [%s] | Ergebnis | Aktion=%s | Kennung=%s | Farbe=%s | Slot=%d", id,
                    "assign".equals(result.action()) ? "Slot zugeordnet" : "in".equals(result.action()) ? "eingebucht" : "ausgebucht", result.tagCode(),
                    colourName(result.colourId()), result.slot());
            return result;
        } catch (ScanException exception) {
            var error = (ScanException.Error) exception.getResponse().getEntity();
            LOG.warnf("RFID Scan [%s] | Abgewiesen | Grund=%s (%s) | Kennung=%s | Farbe=%s | HTTP=%d", id,
                    reason(error.code()), error.code(), ReaderLog.text(error.tagCode()),
                    colourName(catalogue.colourForTag(error.tagCode())), exception.getResponse().getStatus());
            throw exception;
        } catch (RuntimeException exception) {
            LOG.errorf(exception, "RFID Scan [%s] | Unerwarteter Fehler | Keine erfolgreiche Buchung bestätigt", id);
            throw exception;
        } finally {
            if (previousContext == null) MDC.remove("rfidScanId"); else MDC.put("rfidScanId", previousContext);
        }
    }

    private ScanResult perform(ScanRequest request, Integer targetSlot) {
        ScanResult previous = shelf.checkScan(request, targetSlot);
        if (previous != null) {
            LOG.infof("RFID Scan [%s] | Wiederholter Auftrag | Vorheriges Ergebnis, kein erneutes Lesen oder Buchen", ReaderLog.id());
            return previous;
        }
        ReaderProbe probe;
        try {
            probe = reader.probe();
        } catch (WebApplicationException exception) {
            throw new ScanException(exception.getResponse().getStatus(),
                    exception.getResponse().getStatus() == 503 ? "readerUnavailable" : "readerError");
        } catch (LinkageError exception) {
            LOG.warnf(exception, "RFID Scan [%s] | SDK-Funktionsaufruf fehlgeschlagen", ReaderLog.id());
            throw new ScanException(503, "readerUnavailable");
        }
        LOG.infof("RFID Scan [%s] | Inventar | SDK-Status=%s | SDK-Code=%s | Tags=%d | Taganwesenheit=%s", ReaderLog.id(),
                probe.status(), probe.sdkCode(), probe.tags().size(),
                "ok".equals(probe.status()) || "no-tags".equals(probe.status())
                        ? (probe.tags().isEmpty() ? "kein Tag erkannt" : "RFID erkannt") : "unklar: Lesefehler");
        boolean errorData = !"ok".equals(probe.status()) || probe.tags().size() != 1;
        for (var tag : probe.tags()) {
            Integer colour = catalogue.colourForTag(tag.tagCode());
            LOG.infof("RFID Scan [%s] | Erkannt | Kennung=%s | Farbe=%s | Kürzelstatus=%s | Mehrfachlesungen=%d", ReaderLog.id(),
                    ReaderLog.text(tag.tagCode()), colourName(colour), tag.codeStatus(), tag.readCount());
            if (errorData || colour == null || !"ok".equals(tag.codeStatus())) {
                LOG.warnf("RFID Scan [%s] | Rohdaten | SDK-Bytes(HEX)=%s | SDK-Text=%s", ReaderLog.id(), ReaderLog.text(tag.epcHex()), ReaderLog.text(tag.epcAscii()));
            } else {
                LOG.debugf("RFID Scan [%s] | Rohdaten | SDK-Bytes(HEX)=%s | SDK-Text=%s", ReaderLog.id(), ReaderLog.text(tag.epcHex()), ReaderLog.text(tag.epcAscii()));
            }
        }
        if ("no-tags".equals(probe.status()) || ("ok".equals(probe.status()) && probe.tags().isEmpty())) throw new ScanException(400, "noTags");
        if (!"ok".equals(probe.status())) throw new ScanException(502, "readerError");
        if (probe.tags().size() != 1) throw new ScanException(400, "multipleTags");
        var tag = probe.tags().get(0);
        if (!"ok".equals(tag.codeStatus()) || tag.tagCode() == null) throw new ScanException(400, "invalidTag");
        try {
            return targetSlot == null ? shelf.applyScan(request, tag.tagCode()) : shelf.assignScan(targetSlot, request, tag.tagCode());
        } catch (ScanException exception) {
            if (!errorData && catalogue.colourForTag(tag.tagCode()) != null) {
                LOG.warnf("RFID Scan [%s] | Rohdaten | SDK-Bytes(HEX)=%s | SDK-Text=%s", ReaderLog.id(), ReaderLog.text(tag.epcHex()), ReaderLog.text(tag.epcAscii()));
            }
            throw exception;
        }
    }

    private String colourName(Integer id) {
        String name = catalogue.nameForColour(id);
        return name == null ? "unbekannt / nicht zugeordnet" : name;
    }
    private String reason(String code) {
        return switch (code) {
            case "noTags" -> "Kein Tag erkannt";
            case "multipleTags" -> "Mehrere RFID-Tags erkannt";
            case "invalidTag" -> "RFID erkannt, Kürzel ungültig";
            case "unknownTag" -> "RFID erkannt, Kennung nicht im Farbkatalog";
            case "readerError" -> "Lesefehler – Taganwesenheit unklar";
            case "readerUnavailable" -> "Reader-SDK nicht verfügbar – Taganwesenheit unklar";
            case "protectedSlot" -> "Topf im manuell geschützten Slot, zuerst freigeben";
            case "shelfFull" -> "Kein freier ungeschützter Slot";
            case "inactiveMode" -> "RFID-Modus oder Messsitzung nicht aktiv";
            case "staleState" -> "Regalzustand zwischenzeitlich geändert";
            default -> "Ungültiger Scanauftrag";
        };
    }
}
