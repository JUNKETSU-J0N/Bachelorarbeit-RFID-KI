package de.bachelor.lager.rfid.internal;

import jakarta.ws.rs.WebApplicationException;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;

public class ScanException extends WebApplicationException {
    public record Error(String code, String tagCode) {}
    public ScanException(int status, String code) { this(status, code, null); }
    public ScanException(int status, String code, String tagCode) {
        super(Response.status(status).type(MediaType.APPLICATION_JSON).entity(new Error(code, tagCode)).build());
    }
}
