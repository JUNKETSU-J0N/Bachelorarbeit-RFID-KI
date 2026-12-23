package de.bachelor.lager.shelf.api.websocket;

import de.bachelor.lager.shelf.model.ShelfState;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.quarkus.logging.Log;
import io.quarkus.websockets.next.OpenConnections;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;

@ApplicationScoped
public class ShelfBroadcaster {
    @Inject OpenConnections connections;
    @Inject ObjectMapper mapper;

    public void publish(ShelfState state) {
        final String json;
        try { json = mapper.writeValueAsString(state); }
        catch (JsonProcessingException error) { throw new IllegalStateException(error); }
        for (var connection : connections.findByEndpointId("shelf")) {
            connection.sendText(json).subscribe().with(
                ignored -> {}, error -> Log.debug("Regalzustand konnte nicht gesendet werden", error));
        }
    }
}
