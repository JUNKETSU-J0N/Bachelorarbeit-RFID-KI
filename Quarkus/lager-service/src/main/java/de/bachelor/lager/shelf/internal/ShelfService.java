package de.bachelor.lager.shelf.internal;

import de.bachelor.lager.shelf.model.ShelfState;
import de.bachelor.lager.shelf.api.websocket.ShelfBroadcaster;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.WebApplicationException;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.List;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Set;
import java.time.Instant;
import de.bachelor.lager.rfid.internal.ScanException;
import de.bachelor.lager.rfid.model.ScanRequest;
import de.bachelor.lager.rfid.model.ScanResult;
import static de.bachelor.lager.shelf.model.ShelfState.*;

@ApplicationScoped
public class ShelfService {
    private final String instanceId = UUID.randomUUID().toString();
    private long revision;
    private String session = UUID.randomUUID().toString();
    private Configuration configuration = new Configuration(2, 5);
    private String mode;
    private final Map<Integer, Item> items = new HashMap<>();
    private final Set<Integer> manualSlots = new HashSet<>();
    private final List<Correction> corrections = new ArrayList<>();
    private final Map<String, ScanResult> scans = new HashMap<>();
    private final Map<String, Integer> scanTargets = new HashMap<>();

    @Inject ShelfBroadcaster broadcaster;
    @Inject ColourCatalogue catalogue;

    public synchronized ShelfState snapshot() {
        return new ShelfState(instanceId, revision, session, configuration, mode, Map.copyOf(items),
                manualSlots.stream().sorted().toList(), List.copyOf(corrections));
    }

    public synchronized ShelfState configure(Configuration next) {
        if (next == null || next.rows() < 1 || next.columns() < 1
                || (long) next.rows() * next.columns() > 20) {
            throw new BadRequestException("Positive ganze Zahlen mit maximal 20 Slots erforderlich.");
        }
        configuration = next;
        reset();
        return changed();
    }

    public synchronized ShelfState selectMode(ModeRequest request) {
        if (request == null || !validMode(request.mode())) throw new BadRequestException("Modus muss ki oder rfid sein.");
        mode = request.mode();
        reset();
        return changed();
    }

    public synchronized ShelfState updateSlot(int slot, Measurement measurement) {
        if (measurement == null || !validMode(measurement.mode())) throw new BadRequestException("Messmodus erforderlich.");
        if (!measurement.mode().equals(mode) || !session.equals(measurement.measurementSession())) {
            throw new WebApplicationException("Messung stammt aus einem inaktiven Modus oder einer alten Sitzung.", 409);
        }
        if (slot < 1 || slot > configuration.rows() * configuration.columns()) throw new BadRequestException("Slot existiert nicht.");
        if (manualSlots.contains(slot)) throw new WebApplicationException("Slot ist manuell geschützt.", 409);
        Item item = measurement.item();
        if (item != null) {
            if (item.colourId() != null && !catalogue.contains(item.colourId())) {
                throw new BadRequestException("Unbekannte Katalog-ID.");
            }
            if (item.confidence() != null && (!Double.isFinite(item.confidence()) || item.confidence() < 0 || item.confidence() > 1)) {
                throw new BadRequestException("Confidence muss zwischen 0 und 1 liegen.");
            }
            if (item.tagCode() != null && ("ki".equals(mode) || catalogue.colourForTag(item.tagCode()) == null
                    || !java.util.Objects.equals(catalogue.colourForTag(item.tagCode()), item.colourId()))) {
                throw new BadRequestException("RFID-Kennung passt nicht zur Katalogfarbe.");
            }
            if (item.tagCode() != null && items.entrySet().stream().anyMatch(entry -> entry.getKey() != slot && item.tagCode().equals(entry.getValue().tagCode()))) {
                throw new BadRequestException("Topf ist bereits in einem anderen Slot erfasst.");
            }
            items.put(slot, new Item(item.colourId(), item.confidence(), mode, item.tagCode(), false));
        } else items.remove(slot);
        return changed();
    }

    public synchronized ShelfState generateTestState() {
        mode = "test";
        reset();
        for (int slot = 1; slot <= configuration.rows() * configuration.columns(); slot++) {
            items.put(slot, new Item(catalogue.randomId(), null, "test", null, false));
        }
        return changed();
    }

    private boolean validMode(String value) { return "ki".equals(value) || "rfid".equals(value); }
    private void reset() { items.clear(); manualSlots.clear(); corrections.clear(); scans.clear(); scanTargets.clear(); session = UUID.randomUUID().toString(); }

    public synchronized ShelfState correct(int slot, ManualRequest request) {
        if (request == null) throw new BadRequestException("Korrektur erforderlich.");
        checkManual(slot, request.measurementSession(), request.expectedRevision());
        if (request.colourId() != null && !catalogue.contains(request.colourId())) throw new BadRequestException("Unbekannte Katalog-ID.");
        Item before = items.get(slot);
        Item after = request.colourId() == null ? null : new Item(request.colourId(), null, "manual",
                before == null ? null : before.tagCode(), before != null);
        put(slot, after);
        manualSlots.add(slot);
        return corrected("correct", List.of(new SlotChange(slot, before, after)));
    }

    public synchronized ShelfState move(int slot, MoveRequest request) {
        if (request == null) throw new BadRequestException("Zielslot erforderlich.");
        checkManual(slot, request.measurementSession(), request.expectedRevision());
        Integer target = request.targetSlot();
        if (target == null || target == slot || target < 1 || target > configuration.rows() * configuration.columns()) {
            throw new BadRequestException("Anderer existierender Zielslot erforderlich.");
        }
        Item sourceItem = items.get(slot), targetItem = items.get(target);
        if (sourceItem == null) throw new BadRequestException("Quellslot ist leer.");
        put(target, sourceItem);
        put(slot, targetItem);
        manualSlots.add(slot);
        manualSlots.add(target);
        return corrected(targetItem == null ? "move" : "swap", List.of(
                new SlotChange(slot, sourceItem, targetItem), new SlotChange(target, targetItem, sourceItem)));
    }

    public synchronized ShelfState release(int slot, ReleaseRequest request) {
        if (request == null) throw new BadRequestException("Freigabe erforderlich.");
        checkManual(slot, request.measurementSession(), request.expectedRevision());
        if (!manualSlots.remove(slot)) throw new BadRequestException("Slot ist nicht manuell geschützt.");
        Item current = items.get(slot);
        return corrected("release", List.of(new SlotChange(slot, current, current)));
    }

    private void checkManual(int slot, String measurementSession, Long expectedRevision) {
        if (measurementSession == null || expectedRevision == null) throw new BadRequestException("Sitzung und Revision erforderlich.");
        if (!session.equals(measurementSession) || expectedRevision != revision) throw new WebApplicationException("Regalzustand wurde zwischenzeitlich geändert.", 409);
        if (slot < 1 || slot > configuration.rows() * configuration.columns()) throw new BadRequestException("Slot existiert nicht.");
    }
    private void put(int slot, Item item) { if (item == null) items.remove(slot); else items.put(slot, item); }

    /** Vor und nach dem nativen Lesen prüfen, ohne den Regal-Lock während USB-I/O zu halten. */
    public synchronized ScanResult checkScan(ScanRequest request) {
        return checkScan(request, null);
    }

    public synchronized ScanResult checkScan(ScanRequest request, Integer targetSlot) {
        if (request == null || request.measurementSession() == null || request.expectedRevision() == null
                || request.requestId() == null || !request.requestId().matches("[A-Za-z0-9-]{1,64}")) {
            throw new ScanException(400, "invalidRequest");
        }
        if (!"rfid".equals(mode) || !session.equals(request.measurementSession())) throw new ScanException(409, "inactiveMode");
        if (targetSlot != null && (targetSlot < 1 || targetSlot > configuration.rows() * configuration.columns())) {
            throw new ScanException(400, "invalidRequest");
        }
        ScanResult previous = scans.get(request.requestId());
        if (previous != null && !java.util.Objects.equals(scanTargets.get(request.requestId()), targetSlot)) {
            throw new ScanException(400, "invalidRequest");
        }
        if (previous != null) return new ScanResult(snapshot(), previous.action(), previous.slot(), previous.tagCode(), previous.colourId());
        if (request.expectedRevision() != revision) throw new ScanException(409, "staleState");
        return null;
    }

    /** Explizite Zuordnung ersetzt den Zielinhalt; ein bekannter Topf wird nie ausgebucht. */
    public synchronized ScanResult assignScan(int slot, ScanRequest request, String tagCode) {
        ScanResult previous = checkScan(request, slot);
        if (previous != null) return previous;
        Integer colourId = catalogue.colourForTag(tagCode);
        if (colourId == null) throw new ScanException(400, "unknownTag", tagCode);
        List<SlotChange> changes = new ArrayList<>();
        Integer source = items.entrySet().stream()
                .filter(entry -> entry.getKey() != slot && tagCode.equals(entry.getValue().tagCode()))
                .map(Map.Entry::getKey).findFirst().orElse(null);
        if (source != null) {
            changes.add(new SlotChange(source, items.remove(source), null));
        }
        Item before = items.get(slot);
        Item after = new Item(colourId, null, "rfid", tagCode, false);
        items.put(slot, after);
        manualSlots.add(slot);
        changes.add(new SlotChange(slot, before, after));
        var result = new ScanResult(corrected("scan", changes), "assign", slot, tagCode, colourId);
        scans.put(request.requestId(), result);
        scanTargets.put(request.requestId(), slot);
        return result;
    }

    public synchronized ScanResult applyScan(ScanRequest request, String tagCode) {
        ScanResult previous = checkScan(request);
        if (previous != null) return previous;
        Integer colourId = catalogue.colourForTag(tagCode);
        if (colourId == null) throw new ScanException(400, "unknownTag", tagCode);
        for (var entry : items.entrySet()) {
            if (tagCode.equals(entry.getValue().tagCode())) {
                int slot = entry.getKey();
                if (manualSlots.contains(slot)) throw new ScanException(409, "protectedSlot", tagCode);
                Integer storedColour = entry.getValue().colourId();
                items.remove(slot);
                var result = new ScanResult(changed(), "out", slot, tagCode, storedColour);
                scans.put(request.requestId(), result);
                return result;
            }
        }
        for (int slot = 1; slot <= configuration.rows() * configuration.columns(); slot++) {
            if (!items.containsKey(slot) && !manualSlots.contains(slot)) {
                items.put(slot, new Item(colourId, null, "rfid", tagCode, false));
                var result = new ScanResult(changed(), "in", slot, tagCode, colourId);
                scans.put(request.requestId(), result);
                return result;
            }
        }
        throw new ScanException(409, "shelfFull", tagCode);
    }
    private ShelfState corrected(String action, List<SlotChange> changes) {
        corrections.add(new Correction(revision + 1, Instant.now().toString(), action, changes));
        return changed();
    }
    private ShelfState changed() {
        revision++;
        ShelfState state = snapshot();
        broadcaster.publish(state);
        return state;
    }
}
