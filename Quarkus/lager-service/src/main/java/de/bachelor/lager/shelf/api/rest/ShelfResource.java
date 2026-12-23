package de.bachelor.lager.shelf.api.rest;

import de.bachelor.lager.shelf.model.ShelfState;
import de.bachelor.lager.shelf.internal.ShelfService;
import jakarta.inject.Inject;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import static de.bachelor.lager.shelf.model.ShelfState.*;

@Path("/api/shelf")
@Produces(MediaType.APPLICATION_JSON)
@Consumes(MediaType.APPLICATION_JSON)
public class ShelfResource {
    @Inject ShelfService shelf;

    @GET
    public ShelfState get() { return shelf.snapshot(); }

    @POST @Path("/test")
    @Consumes(MediaType.WILDCARD)
    public ShelfState generateTestState() { return shelf.generateTestState(); }

    @PUT @Path("/configuration")
    public ShelfState configure(Configuration configuration) { return shelf.configure(configuration); }

    @PUT @Path("/mode")
    public ShelfState selectMode(ModeRequest mode) { return shelf.selectMode(mode); }

    @PUT @Path("/slots/{slot}")
    public ShelfState update(@PathParam("slot") int slot, Measurement measurement) { return shelf.updateSlot(slot, measurement); }

    @PUT @Path("/slots/{slot}/manual")
    public ShelfState correct(@PathParam("slot") int slot, ManualRequest request) { return shelf.correct(slot, request); }

    @POST @Path("/slots/{slot}/move")
    public ShelfState move(@PathParam("slot") int slot, MoveRequest request) { return shelf.move(slot, request); }

    @POST @Path("/slots/{slot}/release")
    public ShelfState release(@PathParam("slot") int slot, ReleaseRequest request) { return shelf.release(slot, request); }
}
