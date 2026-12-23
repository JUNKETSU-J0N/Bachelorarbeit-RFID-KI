package de.bachelor.lager;

import de.bachelor.lager.rfid.model.ReaderProbe;
import io.quarkus.test.junit.QuarkusTest;
import jakarta.inject.Inject;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.*;
import static org.junit.jupiter.api.Assertions.assertEquals;

@QuarkusTest
class ReaderScanTest {
    @Inject TestReader reader;

    @BeforeEach void reset() {
        reader.reset();
        given().contentType("application/json").body(Map.of("rows", 2, "columns", 5)).put("/api/shelf/configuration").then().statusCode(200);
        mode("rfid");
    }
    void mode(String mode) { given().contentType("application/json").body(Map.of("mode", mode)).put("/api/shelf/mode").then().statusCode(200); }
    Map<String, Object> context() {
        var state = given().get("/api/shelf").then().statusCode(200).extract().jsonPath();
        return new HashMap<>(Map.of("measurementSession", state.getString("measurementSession"), "expectedRevision", state.getLong("revision")));
    }
    Map<String, Object> request() { var result = context(); result.put("requestId", UUID.randomUUID().toString()); return result; }
    void tag(String code) { reader.setResult(new ReaderProbe("ok", 0, List.of(new ReaderProbe.Tag("", "", 99, code, "ok")))); }
    io.restassured.response.ValidatableResponse scan(Map<String, Object> request) {
        return given().contentType("application/json").body(request).post("/api/rfid/scan").then();
    }
    void scanIn(String code, int slot) { tag(code); scan(request()).statusCode(200).body("action", is("in"), "slot", is(slot)); }
    void release(int slot) { given().contentType("application/json").body(context()).post("/api/shelf/slots/" + slot + "/release").then().statusCode(200); }
    io.restassured.response.ValidatableResponse slotScan(int slot, Map<String, Object> request) {
        return given().contentType("application/json").body(request).post("/api/shelf/slots/" + slot + "/scan").then();
    }

    @Test void targetedScanReplacesProtectedTargetAndMovesKnownIdentityAtomically() {
        scanIn("CBLU1020", 1);
        var manual = context(); manual.put("colourId", 1);
        given().contentType("application/json").body(manual).put("/api/shelf/slots/6/manual").then().statusCode(200);
        tag("CBLU1020");
        slotScan(6, request()).statusCode(200).body("action", is("assign"), "slot", is(6),
                "state.items.'1'", nullValue(), "state.items.'6'.colourId", is(102),
                "state.items.'6'.tagCode", is("CBLU1020"), "state.items.'6'.source", is("rfid"),
                "state.items.'6'.confidence", nullValue(), "state.manualSlots", hasItem(6),
                "state.corrections[-1].action", is("scan"), "state.corrections[-1].changes.size()", is(2),
                "state.corrections[-1].changes[0].before.tagCode", is("CBLU1020"),
                "state.corrections[-1].changes[1].before.colourId", is(1));
        slotScan(6, request()).statusCode(200).body("state.items.'6'.tagCode", is("CBLU1020"));
        scan(request()).statusCode(409).body("code", is("protectedSlot"));
        release(6);
        scan(request()).statusCode(200).body("action", is("out"), "slot", is(6));
    }

    @Test void targetedScanWorksOnFullShelfAndDisplacesTargetWithoutSwapping() {
        given().contentType("application/json").body(Map.of("rows", 1, "columns", 2)).put("/api/shelf/configuration").then().statusCode(200);
        scanIn("CBLK0010", 1); scanIn("CBLU1020", 2);
        tag("CBLU1020");
        slotScan(1, request()).statusCode(200).body("state.items.size()", is(1),
                "state.items.'1'.tagCode", is("CBLU1020"), "state.items.'2'", nullValue());
        tag("CRED0890");
        slotScan(1, request()).statusCode(200).body("state.items.'1'.colourId", is(89), "state.items.size()", is(1));
    }

    @Test void targetedRetryDoesNotReadAgainAndCannotBeReusedForOtherTargetOrToggle() {
        tag("CBLU1020");
        var original = request();
        slotScan(6, original).statusCode(200);
        var revision = context().get("expectedRevision");
        slotScan(6, original).statusCode(200).body("action", is("assign"));
        slotScan(2, original).statusCode(400).body("code", is("invalidRequest"));
        scan(original).statusCode(400).body("code", is("invalidRequest"));
        assertEquals(1, reader.reads());
        assertEquals(revision, context().get("expectedRevision"));
    }

    @Test void targetedFailuresKeepExistingItemsProtectionAndHistory() {
        scanIn("CBLK0010", 1);
        String before = given().get("/api/shelf").asString();
        reader.reset();
        slotScan(1, request()).statusCode(400).body("code", is("noTags"));
        tag("CBLU0001"); slotScan(1, request()).statusCode(400).body("code", is("unknownTag"));
        reader.setResult(new ReaderProbe("ok", 0, List.of(new ReaderProbe.Tag("", "", 1, null, "invalid-code"))));
        slotScan(1, request()).statusCode(400).body("code", is("invalidTag"));
        reader.setResult(new ReaderProbe("ok", 0, List.of(new ReaderProbe.Tag("", "", 1, "CBLK0010", "ok"), new ReaderProbe.Tag("", "", 1, "CBLU1020", "ok"))));
        slotScan(1, request()).statusCode(400).body("code", is("multipleTags"));
        reader.setFailure(503); slotScan(1, request()).statusCode(503).body("code", is("readerUnavailable"));
        assertEquals(before, given().get("/api/shelf").asString());
    }

    @Test void targetedScanValidatesSlotAndRevisionBeforeReadingAndStateAfterReading() {
        slotScan(0, request()).statusCode(400);
        slotScan(11, request()).statusCode(400);
        var stale = request(); stale.put("expectedRevision", -1);
        slotScan(6, stale).statusCode(409).body("code", is("staleState"));
        var old = request(); mode("ki");
        slotScan(6, old).statusCode(409).body("code", is("inactiveMode"));
        assertEquals(0, reader.reads());
        mode("rfid"); tag("CBLU1020");
        reader.setDuringRead(() -> {
            var manual = context(); manual.put("colourId", 1);
            given().contentType("application/json").body(manual).put("/api/shelf/slots/6/manual").then().statusCode(200);
        });
        slotScan(6, request()).statusCode(409).body("code", is("staleState"));
        given().get("/api/shelf").then().body("items.'6'.colourId", is(1), "corrections.size()", is(1));
    }

    @Test void booksSeparateSpecimensAndRetriesDoNotToggleAgain() {
        tag("CBLU1020");
        var original = request();
        scan(original).statusCode(200).body("action", is("in"), "slot", is(1), "state.items.'1'.colourId", is(102),
                "state.items.'1'.tagCode", is("CBLU1020"), "state.items.'1'.source", is("rfid"));
        scan(original).statusCode(200).body("action", is("in"), "state.items.'1'.tagCode", is("CBLU1020"));
        assertEquals(1, reader.reads());
        scanIn("CBLU1021", 2);
        tag("CBLU1020");
        scan(request()).statusCode(200).body("action", is("out"), "slot", is(1), "state.items.'1'", nullValue(),
                "state.items.'2'.tagCode", is("CBLU1021"));
    }

    @Test void tracksIdentityAcrossSwapAndManualColourCorrectionAndRequiresRelease() {
        scanIn("CBLU1020", 1); scanIn("CBLK0010", 2);
        var move = context(); move.put("targetSlot", 2);
        given().contentType("application/json").body(move).post("/api/shelf/slots/1/move").then().statusCode(200)
                .body("items.'2'.tagCode", is("CBLU1020"), "items.'2'.source", is("rfid"));
        tag("CBLU1020"); scan(request()).statusCode(409).body("code", is("protectedSlot"));
        var manual = context(); manual.put("colourId", 89);
        given().contentType("application/json").body(manual).put("/api/shelf/slots/2/manual").then().statusCode(200)
                .body("items.'2'.tagCode", is("CBLU1020"), "items.'2'.source", is("manual"), "items.'2'.corrected", is(true));
        release(2);
        scan(request()).statusCode(200).body("action", is("out"), "slot", is(2), "colourId", is(89),
                "state.items.'1'.tagCode", is("CBLK0010"), "state.items.'2'", nullValue());
    }

    @Test void skipsProtectedEmptySlotsAndReportsFullShelfWithoutMutation() {
        var manual = context(); manual.put("colourId", null);
        given().contentType("application/json").body(manual).put("/api/shelf/slots/1/manual").then().statusCode(200);
        scanIn("CBLK0010", 2);
        given().contentType("application/json").body(Map.of("rows", 1, "columns", 1)).put("/api/shelf/configuration").then().statusCode(200);
        scanIn("CBLK0010", 1);
        tag("CBLU1020"); scan(request()).statusCode(409).body("code", is("shelfFull"));
        given().get("/api/shelf").then().body("items.'1'.tagCode", is("CBLK0010"));
    }

    @Test void rejectsNoTagsMultipleTagsUnknownAndMalformedCodes() {
        scan(request()).statusCode(400).body("code", is("noTags"));
        tag("CBLU0001"); scan(request()).statusCode(400).body("code", is("unknownTag"));
        tag("CBLU0011"); scan(request()).statusCode(400).body("code", is("unknownTag"));
        reader.setResult(new ReaderProbe("ok", 0, List.of(new ReaderProbe.Tag("", "", 1, null, "invalid-hex"))));
        scan(request()).statusCode(400).body("code", is("invalidTag"));
        reader.setResult(new ReaderProbe("ok", 0, List.of(new ReaderProbe.Tag("", "", 1, "CBLK0010", "ok"), new ReaderProbe.Tag("", "", 1, "CBLU1020", "ok"))));
        scan(request()).statusCode(400).body("code", is("multipleTags"));
        reader.setResult(new ReaderProbe("inventory-failed", 1, List.of()));
        scan(request()).statusCode(502).body("code", is("readerError"));
        reader.setFailure(503); scan(request()).statusCode(503).body("code", is("readerUnavailable"));
        given().get("/api/shelf").then().body("items", anEmptyMap());
    }

    @Test void checksModeAndSessionBeforeReadingAndAgainBeforeBooking() {
        var old = request(); mode("ki");
        scan(old).statusCode(409).body("code", is("inactiveMode")); assertEquals(0, reader.reads());
        mode("rfid"); tag("CBLK0010");
        var stale = request(); stale.put("expectedRevision", 0);
        scan(stale).statusCode(409).body("code", is("staleState")); assertEquals(0, reader.reads());
        reader.setDuringRead(() -> mode("ki"));
        scan(request()).statusCode(409).body("code", is("inactiveMode"));
        given().get("/api/shelf").then().body("items", anEmptyMap());
    }

    @Test void provenanceIsAssignedByBackendRatherThanMeasurementPayload() {
        mode("ki");
        given().contentType("application/json").body(Map.of("mode", "ki", "measurementSession", context().get("measurementSession"),
                "item", Map.of("colourId", 1, "confidence", .9, "source", "manual", "corrected", true)))
                .put("/api/shelf/slots/1").then().statusCode(200).body("items.'1'.source", is("ki"), "items.'1'.corrected", is(false));
        given().post("/api/shelf/test").then().statusCode(200).body("items.'1'.source", is("test"));
    }
}
