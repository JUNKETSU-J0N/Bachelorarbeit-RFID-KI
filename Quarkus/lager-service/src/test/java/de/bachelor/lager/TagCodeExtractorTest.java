package de.bachelor.lager;

import de.bachelor.lager.rfid.internal.TagCodeExtractor;
import de.bachelor.lager.rfid.internal.InventoryDecoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TagCodeExtractorTest {
    @Test
    void extractsOldCodesAndIgnoresRemainingEpcBytes() {
        assertEquals("CBLU0001", TagCodeExtractor.extract("43424C5530303031BC99885F").tagCode());
        assertEquals("CBLK0001", TagCodeExtractor.extract("43424c4b30303031bc99885f").tagCode());
        assertEquals("ok", TagCodeExtractor.extract("43424C4B30303130").status());
        assertEquals("CBLK0010", TagCodeExtractor.extract("43424C4B30303130").tagCode());
    }

    @Test
    void rejectsMalformedHexShortDataAndInvalidCodes() {
        for (String value : new String[]{"", "434", "CBLU0001", "43424C5530303031ZZ", " 43424C5530303031"}) {
            assertEquals("invalid-hex", TagCodeExtractor.extract(value).status());
            assertNull(TagCodeExtractor.extract(value).tagCode());
        }
        assertEquals("invalid-hex", TagCodeExtractor.extract(null).status());
        assertEquals("too-short", TagCodeExtractor.extract("43424C55303030").status());
        // Keine Suche nach einem passenden Kürzel irgendwo im EPC, kein CRC/PC-Abschneiden.
        for (String value : new String[]{"0810300043424C4B30303031BC99885F", "41424C5530303031", "43424C55303030FF"}) {
            assertEquals("invalid-code", TagCodeExtractor.extract(value).status());
            assertNull(TagCodeExtractor.extract(value).tagCode());
        }
    }

    @Test
    void inventoryRetainsSdkBytesAndAddsExtractedCode() {
        byte[] text = "43424C5530303031BC99885F".getBytes(StandardCharsets.US_ASCII);
        byte[] packet = new byte[text.length + 2];
        packet[0] = (byte) (text.length + 1);
        packet[1] = 12;
        System.arraycopy(text, 0, packet, 2, text.length);
        var tag = InventoryDecoder.decode(packet, 0, 1).get(0);
        assertEquals("43424C5530303031BC99885F", tag.epcAscii());
        assertEquals("343334323443353533303330333033314243393938383546", tag.epcHex());
        assertEquals("CBLU0001", tag.tagCode());
        assertEquals("ok", tag.codeStatus());
        assertEquals(12, tag.readCount());
    }
}
