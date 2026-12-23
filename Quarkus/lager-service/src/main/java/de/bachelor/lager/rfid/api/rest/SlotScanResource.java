package de.bachelor.lager.rfid.api.rest;

import de.bachelor.lager.rfid.internal.ReaderScanService;
import de.bachelor.lager.rfid.model.ScanRequest;
import de.bachelor.lager.rfid.model.ScanResult;
import jakarta.inject.Inject;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;

@Path("/api/shelf/slots/{slot}/scan")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class SlotScanResource {
    @Inject ReaderScanService reader;

    @POST
    public ScanResult scan(@PathParam("slot") int slot, ScanRequest request) {
        return reader.scan(request, slot);
    }
}
