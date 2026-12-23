package de.bachelor.lager.rfid.model;

import java.util.List;

public record ReaderProbe(String status, Integer sdkCode, List<Tag> tags) {
    public record Tag(String epcHex, String epcAscii, int readCount, String tagCode, String codeStatus) {}
}
