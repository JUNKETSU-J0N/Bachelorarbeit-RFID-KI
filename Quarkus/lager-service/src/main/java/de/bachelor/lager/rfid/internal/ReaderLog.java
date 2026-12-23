package de.bachelor.lager.rfid.internal;

import org.jboss.logging.MDC;

final class ReaderLog {
    private ReaderLog() {}
    static String id() { return text(MDC.get("rfidScanId") == null ? "Diagnose" : MDC.get("rfidScanId").toString()); }
    static String text(String value) {
        if (value == null) return "—";
        var result = new StringBuilder();
        for (int index = 0; index < value.length(); index++) {
            char character = value.charAt(index);
            if (Character.isISOControl(character)) result.append(String.format("\\u%04X", (int) character));
            else result.append(character);
        }
        return result.toString();
    }
}
