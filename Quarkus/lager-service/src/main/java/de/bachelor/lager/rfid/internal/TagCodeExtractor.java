package de.bachelor.lager.rfid.internal;

import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

/** Das getestete SDK liefert EPC-Nutzdaten als HEX-Text, ohne CRC und PC. */
public final class TagCodeExtractor {
    private TagCodeExtractor() {}

    public record Result(String tagCode, String status) {}

    public static Result extract(String sdkText) {
        if (sdkText == null || sdkText.isEmpty() || sdkText.length() % 2 != 0
                || !sdkText.matches("[0-9a-fA-F]+")) {
            return new Result(null, "invalid-hex");
        }
        byte[] epc = HexFormat.of().parseHex(sdkText);
        if (epc.length < 8) return new Result(null, "too-short");
        String code = new String(epc, 0, 8, StandardCharsets.US_ASCII);
        if (!code.matches("C[A-Z]{3}[0-9]{4}")) return new Result(null, "invalid-code");
        return new Result(code, "ok");
    }
}
