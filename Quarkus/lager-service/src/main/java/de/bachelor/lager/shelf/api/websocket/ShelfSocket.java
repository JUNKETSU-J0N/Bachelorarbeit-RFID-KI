package de.bachelor.lager.shelf.api.websocket;

import de.bachelor.lager.shelf.model.ShelfState;
import de.bachelor.lager.shelf.internal.ShelfService;
import io.quarkus.websockets.next.OnOpen;
import io.quarkus.websockets.next.WebSocket;
import jakarta.inject.Inject;

@WebSocket(path = "/ws/shelf", endpointId = "shelf")
public class ShelfSocket {
    @Inject ShelfService shelf;

    @OnOpen
    public ShelfState open() { return shelf.snapshot(); }
}
