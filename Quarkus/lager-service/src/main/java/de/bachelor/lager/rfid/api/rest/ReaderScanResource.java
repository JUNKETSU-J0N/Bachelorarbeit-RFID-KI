package de.bachelor.lager.rfid.api.rest;

import de.bachelor.lager.rfid.internal.ReaderScanService;
import de.bachelor.lager.rfid.model.ScanRequest;
import de.bachelor.lager.rfid.model.ScanResult;
import jakarta.inject.Inject;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;

@Path("/api/rfid/scan")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class ReaderScanResource {
    @Inject ReaderScanService reader;
    @POST
    public ScanResult scan(ScanRequest request) { return reader.scan(request); }
}
