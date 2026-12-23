package de.bachelor.lager.shelf.internal;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import java.io.IOException;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.Map;
import java.util.HashMap;
import java.util.concurrent.ThreadLocalRandom;

/** Gemeinsamer Katalog, beim Maven-Build unverändert als Resource übernommen. */
@ApplicationScoped
public class ColourCatalogue {
    private final Set<Integer> ids;
    private final List<Integer> selection;
    private final Map<String, Integer> prefixes;
    private final Map<Integer, String> names;

    @Inject
    public ColourCatalogue(ObjectMapper mapper) {
        try (var input = ColourCatalogue.class.getResourceAsStream("/catalog/citadel-colours.json")) {
            if (input == null) throw new IllegalStateException("Gemeinsamer Farbkatalog fehlt.");
            var colors = mapper.readTree(input).path("colors");
            if (!colors.isArray() || colors.isEmpty()) throw new IllegalStateException("Farbkatalog ist leer oder ungültig.");
            var loaded = new HashSet<Integer>();
            var mapping = new HashMap<String, Integer>();
            var colourNames = new HashMap<Integer, String>();
            for (var color : colors) {
                var id = color.path("id");
                if (!id.isIntegralNumber() || !id.canConvertToInt() || id.asInt() < 1 || !loaded.add(id.asInt())) {
                    throw new IllegalStateException("Ungültige oder doppelte Katalog-ID.");
                }
                String prefix = color.path("tagPrefix").asText();
                colourNames.put(id.asInt(), color.path("name").asText());
                if (!prefix.matches("C[A-Z]{3}[0-9]{3}") || mapping.putIfAbsent(prefix, id.asInt()) != null) {
                    throw new IllegalStateException("Ungültiges oder doppeltes RFID-Präfix.");
                }
            }
            ids = Set.copyOf(loaded);
            selection = ids.stream().sorted().toList();
            prefixes = Map.copyOf(mapping);
            names = Map.copyOf(colourNames);
        } catch (IOException exception) {
            throw new IllegalStateException("Farbkatalog kann nicht gelesen werden.", exception);
        }
    }

    public boolean contains(int id) { return ids.contains(id); }
    public int randomId() { return selection.get(ThreadLocalRandom.current().nextInt(selection.size())); }
    public Integer colourForTag(String code) {
        if (code == null || !code.matches("C[A-Z]{3}[0-9]{4}")) return null;
        return prefixes.get(code.substring(0, 7));
    }
    public String nameForColour(Integer id) { return id == null ? null : names.get(id); }
}
