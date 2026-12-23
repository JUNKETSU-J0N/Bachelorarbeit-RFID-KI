package de.bachelor.lager;

import de.bachelor.lager.rfid.internal.InventoryDecoder;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class InventoryDecoderTest {
    @Test
    void decodesMultipleEpcsAndPreservesRawBytes() {
        byte[] data = { 9, 2, 67, 66, 76, 75, 48, 48, 49, 48, 3, 1, 0, (byte) 255 };
        var tags = InventoryDecoder.decode(data, data.length, 2);
        assertEquals(2, tags.size());
        assertEquals("CBLK0010", tags.get(0).epcAscii());
        assertEquals("43424C4B30303130", tags.get(0).epcHex());
        assertEquals(2, tags.get(0).readCount());
        assertEquals("00FF", tags.get(1).epcHex());
        assertEquals(tags, InventoryDecoder.decode(data, 0, 2));
    }

    @Test
    void rejectsTruncatedAndInvalidSdkPackets() {
        assertThrows(IllegalArgumentException.class, () -> InventoryDecoder.decode(new byte[]{9, 1, 67}, 3, 1));
        assertThrows(IllegalArgumentException.class, () -> InventoryDecoder.decode(new byte[]{0, 1}, 2, 1));
        assertThrows(IllegalArgumentException.class, () -> InventoryDecoder.decode(new byte[2], 3, 1));
        assertThrows(IllegalArgumentException.class, () -> InventoryDecoder.decode(new byte[2], 2, 0));
        assertTrue(InventoryDecoder.decode(new byte[0], 0, 0).isEmpty());
    }
}
