package de.bachelor.lager.rfid.internal;

import de.bachelor.lager.rfid.model.ReaderProbe.Tag;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;

public final class InventoryDecoder {
    private InventoryDecoder() {}

    public static List<Tag> decode(byte[] data, int length, int count) {
        // Die getestete Hersteller-DLL liefert trotz erfolgreicher Lesung length=0.
        // Wie im C#-Beispiel bestimmen die einzelnen Datensatzlängen das Paketende.
        if (length == 0 && count > 0) {
            if (count > data.length / 2) throw new IllegalArgumentException("Ungültige Taganzahl.");
            for (int i = 0; i < count; i++) {
                if (length + 2 > data.length) throw new IllegalArgumentException("Unvollständiger EPC-Datensatz.");
                int recordLength = Byte.toUnsignedInt(data[length]);
                if (recordLength < 2 || length + recordLength + 1 > data.length) {
                    throw new IllegalArgumentException("Ungültige EPC-Datensatzlänge.");
                }
                length += recordLength + 1;
            }
        }
        if (length < 0 || length > data.length || count < 0 || count > length / 2) {
            throw new IllegalArgumentException("Ungültige SDK-Datenlänge oder Taganzahl.");
        }
        var tags = new ArrayList<Tag>();
        int offset = 0;
        for (int i = 0; i < count; i++) {
            if (offset + 2 > length) throw new IllegalArgumentException("Unvollständiger EPC-Datensatz.");
            int recordLength = Byte.toUnsignedInt(data[offset]);
            if (recordLength < 2 || offset + recordLength + 1 > length) {
                throw new IllegalArgumentException("Ungültige EPC-Datensatzlänge.");
            }
            int start = offset + 2, end = offset + recordLength + 1;
            String sdkText = new String(data, start, end - start, StandardCharsets.US_ASCII);
            var extracted = TagCodeExtractor.extract(sdkText);
            tags.add(new Tag(HexFormat.of().withUpperCase().formatHex(data, start, end),
                    sdkText, Byte.toUnsignedInt(data[offset + 1]), extracted.tagCode(), extracted.status()));
            offset = end;
        }
        if (offset != length) throw new IllegalArgumentException("Unerwartete Restdaten im EPC-Puffer.");
        return List.copyOf(tags);
    }
}
