package de.bachelor.lager;

import de.bachelor.lager.rfid.internal.ReaderProbeService;
import de.bachelor.lager.rfid.model.ReaderProbe;
import io.quarkus.test.Mock;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.ws.rs.WebApplicationException;
import java.util.List;

/** Nur im Test-Classpath, öffnet keine USB-Verbindung. */
@Mock
@ApplicationScoped
public class TestReader extends ReaderProbeService {
    private ReaderProbe result;
    private int reads;
    private Integer failure;
    private Runnable duringRead;
    public void setResult(ReaderProbe value) { result = value; }
    public int reads() { return reads; }
    public void setFailure(Integer value) { failure = value; }
    public void setDuringRead(Runnable value) { duringRead = value; }
    public void reset() { result = new ReaderProbe("no-tags", 0, List.of()); reads = 0; failure = null; duringRead = null; }
    @Override public synchronized ReaderProbe probe() {
        reads++;
        if (duringRead != null) duringRead.run();
        if (failure != null) throw new WebApplicationException(failure);
        return result;
    }
}
