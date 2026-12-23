package de.bachelor.lager;

import com.fasterxml.jackson.databind.ObjectMapper;
import de.bachelor.lager.shelf.internal.ColourCatalogue;
import java.io.IOException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ColourCatalogueTest {
    @Test
    void packagedCatalogueRetainsNamesAndRfidMetadata() throws IOException {
        var mapper = new ObjectMapper();
        try (var resource = ColourCatalogue.class.getResourceAsStream("/catalog/citadel-colours.json")) {
            assertNotNull(resource);
            var colors = mapper.readTree(resource).path("colors");
            assertEquals(189, colors.size());
            var black = colors.get(0);
            assertEquals(1, black.path("id").asInt());
            assertEquals("Abaddon Black", black.path("name").asText());
            assertEquals("CBLK001", black.path("tagPrefix").asText());
            assertEquals("proposed", black.path("mappingStatus").asText());
        }
        var catalogue = new ColourCatalogue(mapper);
        assertTrue(catalogue.contains(1));
        assertTrue(catalogue.contains(189));
        assertFalse(catalogue.contains(999));
    }
}
