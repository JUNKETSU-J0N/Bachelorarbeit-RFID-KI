package de.bachelor.lager;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.common.http.TestHTTPResource;
import jakarta.inject.Inject;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.util.Map;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.*;
import static org.junit.jupiter.api.Assertions.*;

@QuarkusTest
class ShelfResourceTest {
    @Inject ObjectMapper mapper;
    @Inject de.bachelor.lager.shelf.internal.ColourCatalogue catalogue;
    @TestHTTPResource URI baseUri;

    @BeforeEach
    void reset() {
        given().contentType("application/json").body(Map.of("rows", 2, "columns", 5))
                .put("/api/shelf/configuration").then().statusCode(200);
    }

    String mode(String mode) {
        return given().contentType("application/json").body(Map.of("mode", mode))
                .put("/api/shelf/mode").then().statusCode(200).extract().path("measurementSession");
    }

    Map<String, Object> measurement(String mode, String session) {
        return Map.of("mode", mode, "measurementSession", session, "item", Map.of("colourId", 1, "confidence", .91));
    }

    @Test
    void validatesDimensionsAndDoesNotMutateOnFailure() {
        for (String body : new String[]{"{\"rows\":0,\"columns\":5}", "{\"rows\":2,\"columns\":11}", "{\"rows\":1.5,\"columns\":5}"}) {
            given().contentType("application/json").body(body).put("/api/shelf/configuration").then().statusCode(400);
        }
        given().get("/api/shelf").then().statusCode(200).body("configuration.rows", is(2), "configuration.columns", is(5));
    }

    @Test
    void acceptsOnlyActiveModeAndCurrentSessionAndClearsSlots() {
        String session = mode("ki");
        given().contentType("application/json").body(measurement("ki", session)).put("/api/shelf/slots/1")
                .then().statusCode(200).body("items.'1'.colourId", is(1));
        given().contentType("application/json").body(measurement("rfid", session)).put("/api/shelf/slots/2").then().statusCode(409);
        mode("ki");
        given().contentType("application/json").body(measurement("ki", session)).put("/api/shelf/slots/1").then().statusCode(409);
        String rfidSession = mode("rfid");
        given().get("/api/shelf").then().body("items", anEmptyMap());
        given().contentType("application/json").body(measurement("rfid", rfidSession)).put("/api/shelf/slots/11").then().statusCode(400);
        given().contentType("application/json").body(Map.of("mode", "rfid", "measurementSession", rfidSession,
                "item", Map.of("colourId", 1, "confidence", 1.1))).put("/api/shelf/slots/1").then().statusCode(400);
        given().contentType("application/json").body(measurement("rfid", rfidSession)).put("/api/shelf/slots/1").then().statusCode(200);
        given().contentType("application/json").body(Map.of("rows", 4, "columns", 5)).put("/api/shelf/configuration")
                .then().statusCode(200).body("items", anEmptyMap(), "configuration.rows", is(4));
    }

    @Test
    void generatesRandomTestColoursUsingCurrentGridAndRejectsDeviceMeasurements() {
        given().contentType("application/json").body(Map.of("rows", 3, "columns", 6))
                .put("/api/shelf/configuration").then().statusCode(200);
        var state = given().post("/api/shelf/test").then().statusCode(200)
                .body("mode", is("test"), "configuration.rows", is(3), "configuration.columns", is(6))
                .extract().jsonPath();
        Map<String, Map<String, Object>> items = state.getMap("items");
        assertEquals(18, items.size());
        for (int slot = 1; slot <= 18; slot++) {
            int colour = ((Number) items.get(Integer.toString(slot)).get("colourId")).intValue();
            assertTrue(catalogue.contains(colour));
            assertNull(items.get(Integer.toString(slot)).get("confidence"));
        }
        String session = state.getString("measurementSession");
        given().contentType("application/json").body(measurement("ki", session))
                .put("/api/shelf/slots/1").then().statusCode(409);
        given().contentType("application/json").body(measurement("rfid", session))
                .put("/api/shelf/slots/1").then().statusCode(409);
        String next = given().post("/api/shelf/test").then().statusCode(200).extract().path("measurementSession");
        assertNotEquals(session, next);
        mode("rfid");
        given().get("/api/shelf").then().body("items", anEmptyMap());
    }

    @Test
    void rejectsUnknownCatalogueIds() {
        String session = mode("rfid");
        given().contentType("application/json").body(Map.of("mode", "rfid", "measurementSession", session,
                "item", Map.of("colourId", 999))).put("/api/shelf/slots/1").then().statusCode(400);
        given().get("/api/shelf").then().body("items", anEmptyMap());
    }

    @Test
    void streamsInitialStateAndRestChangesThroughWebSocket() throws Exception {
        var messages = new LinkedBlockingQueue<String>();
        URI uri = new URI("ws", null, baseUri.getHost(), baseUri.getPort(), "/ws/shelf", null, null);
        var listener = new WebSocket.Listener() {
            final StringBuilder text = new StringBuilder();
            @Override public void onOpen(WebSocket socket) { socket.request(1); }
            @Override public CompletionStage<?> onText(WebSocket socket, CharSequence part, boolean last) {
                text.append(part);
                if (last) { messages.add(text.toString()); text.setLength(0); }
                socket.request(1);
                return null;
            }
        };
        WebSocket socket = HttpClient.newHttpClient().newWebSocketBuilder().buildAsync(uri, listener).get(5, TimeUnit.SECONDS);
        try {
            JsonNode initial = next(messages);
            assertEquals(2, initial.path("configuration").path("rows").asInt());
            String session = mode("rfid");
            JsonNode selected = next(messages);
            assertEquals("rfid", selected.path("mode").asText());
            given().contentType("application/json").body(measurement("rfid", session)).put("/api/shelf/slots/1").then().statusCode(200);
            JsonNode occupied = next(messages);
            assertEquals(1, occupied.path("items").path("1").path("colourId").asInt());
            assertTrue(occupied.path("revision").asLong() > selected.path("revision").asLong());
            given().contentType("application/json").body("{\"mode\":\"rfid\",\"measurementSession\":\"" + session + "\",\"item\":null}")
                    .put("/api/shelf/slots/1").then().statusCode(200);
            assertEquals(0, next(messages).path("items").size());
            given().post("/api/shelf/test").then().statusCode(200);
            JsonNode test = next(messages);
            assertEquals("test", test.path("mode").asText());
            assertEquals(10, test.path("items").size());
        } finally { socket.sendClose(WebSocket.NORMAL_CLOSURE, "Test beendet").get(5, TimeUnit.SECONDS); }
    }

    private JsonNode next(LinkedBlockingQueue<String> messages) throws Exception {
        String message = messages.poll(5, TimeUnit.SECONDS);
        assertNotNull(message, "WebSocket-Zustand fehlt");
        return mapper.readTree(message);
    }
}
