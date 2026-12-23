package de.bachelor.lager;

import io.quarkus.test.junit.QuarkusTest;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.*;

@QuarkusTest
class ManualCorrectionTest {
    @BeforeEach
    void reset() {
        given().contentType("application/json").body(Map.of("rows", 2, "columns", 5)).put("/api/shelf/configuration").then().statusCode(200);
        given().contentType("application/json").body(Map.of("mode", "ki")).put("/api/shelf/mode").then().statusCode(200);
    }

    Map<String, Object> context() {
        var state = given().get("/api/shelf").then().statusCode(200).extract().jsonPath();
        return new HashMap<>(Map.of("measurementSession", state.getString("measurementSession"),
                "expectedRevision", state.getLong("revision")));
    }

    void measurement(int slot, int colour, int status) {
        given().contentType("application/json").body(Map.of("mode", "ki", "measurementSession", context().get("measurementSession"),
                "item", Map.of("colourId", colour, "confidence", .91)))
                .put("/api/shelf/slots/" + slot).then().statusCode(status);
    }

    void correct(int slot, Integer colour) {
        var body = context();
        body.put("colourId", colour);
        given().contentType("application/json").body(body).put("/api/shelf/slots/" + slot + "/manual").then().statusCode(200);
    }

    @Test
    void retainsOriginalMeasurementProtectsCorrectionAndAllowsRelease() {
        measurement(2, 1, 200);
        correct(2, 102);
        given().get("/api/shelf").then().body("items.'2'.colourId", is(102), "items.'2'.confidence", nullValue(),
                "manualSlots", contains(2), "corrections[0].changes[0].before.colourId", is(1),
                "corrections[0].changes[0].before.confidence", is(.91f), "corrections[0].changes[0].after.colourId", is(102),
                "corrections[0].timestamp", not(emptyString()));
        measurement(2, 1, 409);
        measurement(3, 1, 200);
        given().contentType("application/json").body(context()).post("/api/shelf/slots/2/release")
                .then().statusCode(200).body("manualSlots", empty(), "corrections[1].action", is("release"));
        measurement(2, 1, 200);
        correct(2, null);
        measurement(2, 102, 409);
        given().get("/api/shelf").then().body("items.'2'", nullValue(), "manualSlots", contains(2));
    }

    @Test
    void movesToEmptySlotSwapsOccupiedSlotAndResetsHistoryWithMode() {
        measurement(2, 1, 200);
        var move = context(); move.put("targetSlot", 6);
        given().contentType("application/json").body(move).post("/api/shelf/slots/2/move").then().statusCode(200)
                .body("items.'2'", nullValue(), "items.'6'.colourId", is(1), "manualSlots", contains(2, 6),
                        "corrections[0].action", is("move"), "corrections[0].changes.size()", is(2));
        correct(2, 102);
        move = context(); move.put("targetSlot", 6);
        given().contentType("application/json").body(move).post("/api/shelf/slots/2/move").then().statusCode(200)
                .body("items.'2'.colourId", is(1), "items.'6'.colourId", is(102), "corrections[2].action", is("swap"));
        measurement(2, 102, 409); measurement(6, 1, 409);
        given().contentType("application/json").body(Map.of("mode", "rfid")).put("/api/shelf/mode").then().statusCode(200)
                .body("items", anEmptyMap(), "manualSlots", empty(), "corrections", empty());
        correct(1, 1);
        given().contentType("application/json").body(Map.of("rows", 3, "columns", 6)).put("/api/shelf/configuration").then().statusCode(200)
                .body("manualSlots", empty(), "corrections", empty());
    }

    @Test
    void rejectsStaleDialogsInvalidColoursAndInvalidMovesWithoutMutation() {
        var stale = context();
        measurement(1, 1, 200);
        stale.put("colourId", 102);
        given().contentType("application/json").body(stale).put("/api/shelf/slots/1/manual").then().statusCode(409);
        var invalid = context(); invalid.put("colourId", 999);
        given().contentType("application/json").body(invalid).put("/api/shelf/slots/1/manual").then().statusCode(400);
        var wrongSession = context(); wrongSession.put("measurementSession", "old"); wrongSession.put("colourId", 102);
        given().contentType("application/json").body(wrongSession).put("/api/shelf/slots/1/manual").then().statusCode(409);
        for (int target : new int[]{0, 1, 11}) {
            var move = context(); move.put("targetSlot", target);
            given().contentType("application/json").body(move).post("/api/shelf/slots/1/move").then().statusCode(400);
        }
        var emptyMove = context(); emptyMove.put("targetSlot", 6);
        given().contentType("application/json").body(emptyMove).post("/api/shelf/slots/2/move").then().statusCode(400);
        given().contentType("application/json").body(context()).post("/api/shelf/slots/1/release").then().statusCode(400);
        given().contentType("application/json").body("{}").put("/api/shelf/slots/1/manual").then().statusCode(400);
        given().get("/api/shelf").then().body("items.'1'.colourId", is(1), "items.size()", is(1), "manualSlots", empty(), "corrections", empty());
    }
}
