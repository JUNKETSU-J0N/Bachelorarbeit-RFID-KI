# Farbkatalog
citadel-colours.json ist die gemeinsame Quelle für Angular, Quarkus und die Python-Klassenauflösung. Originalfelder sowie Herkunft sind im JSON enthalten. Der unveränderte lokale Importstand liegt unter reference; er ist nicht als unveränderter Download einer externen Originaldatei verifiziert. Das Skript scripts/generate-colour-mapping.mjs erzeugt die abgeleiteten Kennungen; nach tatsächlicher RFID-Programmierung Präfixe nicht stillschweigend ändern. Die zehn Trainingsklassen sind in Python/yolo_training/config/classes.json festgelegt.

## Herkunft der Farbangaben
Die lokale Referenz ist als „Citadel Colours (B&C 189)“ bezeichnet. Als mögliche Ausgangsquellen sind bekannt:

- Bolter and Chainsword: [Paint Color Hexadecimal Codes](https://bolterandchainsword.com/topic/352780-paint-color-hexadecimal-codes/#comment-5226147). Die Community-Liste enthält Näherungswerte, keine offiziellen Hersteller-Farbmessungen.
- Reddit: [Citadel Paint HEX codes – 189 of them in JSON for ArtistAssistApp.com](https://www.reddit.com/r/Warhammer40k/comments/1lmn5z2/citadel_paint_hex_codes_189_of_them_in_json_for/). Der Beitrag beschreibt einen JSON-Export von 189 Farben aus der B&C-Liste.

Der exakte ursprüngliche Download ist nicht mehr eindeutig rekonstruierbar; die Anwendung arbeitet mit einer angepassten Variante. Katalogkennungen, RFID-Präfixe und Anwendungsfelder wurden für den Prototyp ergänzt. Die Werte dienen der Zuordnung, nicht als validierte Referenz für physische Farbmessungen. Eine eindeutige Lizenz für die externe Zusammenstellung konnte nicht festgestellt werden. Die Nennung der Quellen begründet keine zusätzlichen Weitergaberechte.
