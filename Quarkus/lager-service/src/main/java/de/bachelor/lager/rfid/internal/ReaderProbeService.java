package de.bachelor.lager.rfid.internal;

import com.sun.jna.Native;
import com.sun.jna.ptr.IntByReference;
import com.sun.jna.win32.StdCallLibrary;
import de.bachelor.lager.rfid.model.ReaderProbe;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.ws.rs.WebApplicationException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Optional;
import java.util.HexFormat;
import org.eclipse.microprofile.config.inject.ConfigProperty;
import org.jboss.logging.Logger;

@ApplicationScoped
public class ReaderProbeService {
    private static final Logger LOG = Logger.getLogger(ReaderProbeService.class);
    @ConfigProperty(name = "rfid.sdk.path") Optional<String> sdkPath;

    public interface ReaderSdk extends StdCallLibrary {
        int uhf_connect(short port, int baud);
        int uhf_disconnect(int handle);
        int uhf_inventory(int handle, IntByReference tagCount, IntByReference dataLength, byte[] data);
    }

    /** Manuelle Diagnose; keine Konfiguration, Tag-Schreibzugriffe oder Slotänderungen. */
    public synchronized ReaderProbe probe() {
        if (sdkPath.isEmpty()) throw new WebApplicationException("rfid.sdk.path ist nicht konfiguriert.", 503);
        if (!System.getProperty("os.name").startsWith("Windows") || Native.POINTER_SIZE != 8) {
            throw new WebApplicationException("Reader-Probe erfordert Windows und eine 64-Bit-JVM.", 503);
        }
        Path dll = Path.of(sdkPath.get()).toAbsolutePath();
        if (!Files.isRegularFile(dll)) throw new WebApplicationException("Reader-SDK-DLL fehlt.", 503);
        ReaderSdk sdk;
        try {
            sdk = Native.load(dll.toString(), ReaderSdk.class);
        } catch (UnsatisfiedLinkError exception) {
            throw new WebApplicationException("Reader-SDK konnte nicht geladen werden.", exception, 503);
        }
        int handle = sdk.uhf_connect((short) 100, 115200);
        if (handle <= 0) return new ReaderProbe("connection-failed", handle, List.of());
        try {
            var count = new IntByReference();
            var length = new IntByReference();
            byte[] data = new byte[2056];
            int code = sdk.uhf_inventory(handle, count, length, data);
            LOG.infof("RFID-Diagnose: inventory=%d, tags=%d, length=%d", code, count.getValue(), length.getValue());
            if (code != 0) return new ReaderProbe("inventory-failed", code, List.of());
            try {
                var tags = InventoryDecoder.decode(data, length.getValue(), count.getValue());
                return new ReaderProbe(tags.isEmpty() ? "no-tags" : "ok", code, tags);
            } catch (IllegalArgumentException exception) {
                LOG.warnf("RFID-SDK-Paket ungültig: %s; Rohdaten=%s", exception.getMessage(),
                        HexFormat.of().formatHex(data, 0, Math.max(0, Math.min(length.getValue(), data.length))));
                throw new WebApplicationException("Ungültige Antwort des Reader-SDK.", exception, 502);
            }
        } finally {
            int code = sdk.uhf_disconnect(handle);
            LOG.infof("RFID-Diagnose: disconnect=%d", code);
            if (code != 0) throw new WebApplicationException("SDK konnte die Verbindung nicht sauber schließen: " + code, 502);
        }
    }
}
