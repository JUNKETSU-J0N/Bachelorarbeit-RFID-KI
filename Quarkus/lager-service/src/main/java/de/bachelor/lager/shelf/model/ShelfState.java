package de.bachelor.lager.shelf.model;

import java.util.Map;
import java.util.List;

public record ShelfState(String instanceId, long revision, String measurementSession,
                         Configuration configuration, String mode, Map<Integer, Item> items,
                         List<Integer> manualSlots, List<Correction> corrections) {
    public record Configuration(int rows, int columns) {}
    public record Item(Integer colourId, Double confidence, String source, String tagCode, boolean corrected) {
        public Item(Integer colourId, Double confidence) { this(colourId, confidence, null, null, false); }
    }
    public record ModeRequest(String mode) {}
    public record Measurement(String mode, String measurementSession, Item item) {}
    public record ManualRequest(String measurementSession, Long expectedRevision, Integer colourId) {}
    public record MoveRequest(String measurementSession, Long expectedRevision, Integer targetSlot) {}
    public record ReleaseRequest(String measurementSession, Long expectedRevision) {}
    public record SlotChange(int slot, Item before, Item after) {}
    public record Correction(long revision, String timestamp, String action, List<SlotChange> changes) {}
}
