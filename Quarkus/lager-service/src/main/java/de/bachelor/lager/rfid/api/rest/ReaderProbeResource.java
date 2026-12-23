package de.bachelor.lager.rfid.api.rest;

import de.bachelor.lager.rfid.internal.ReaderProbeService;
import de.bachelor.lager.rfid.model.ReaderProbe;
import jakarta.inject.Inject;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;

@Path("/api/rfid/probe")
@Produces(MediaType.APPLICATION_JSON)
public class ReaderProbeResource {
    @Inject ReaderProbeService reader;
    @POST
    public ReaderProbe probe() { return reader.probe(); }
}
