import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const source = 'data/reference/citadel-colours-original.json';
const catalogue = JSON.parse(fs.readFileSync(path.join(root, source), 'utf8'));
const groups = [
  ['black', 'Schwarz', 'BLK'], ['grey', 'Grau', 'GRY'], ['white', 'Weiß', 'WHT'],
  ['red', 'Rot', 'RED'], ['orange', 'Orange', 'ORG'], ['yellow', 'Gelb', 'YLW'],
  ['green', 'Grün', 'GRN'], ['blue', 'Blau', 'BLU'], ['violet', 'Violett', 'VIO'],
  ['pink', 'Rosa', 'PNK'], ['brown', 'Braun', 'BRN'],
].map(([id, name, code]) => ({ id, name, code }));

function hsv(hex) {
  const rgb = hex.slice(1).match(/../g).map(value => parseInt(value, 16) / 255);
  const max = Math.max(...rgb), min = Math.min(...rgb), delta = max - min;
  let hue = 0;
  if (delta) {
    if (max === rgb[0]) hue = ((rgb[1] - rgb[2]) / delta) % 6;
    else if (max === rgb[1]) hue = (rgb[2] - rgb[0]) / delta + 2;
    else hue = (rgb[0] - rgb[1]) / delta + 4;
    hue = (hue * 60 + 360) % 360;
  }
  return { hue, saturation: max ? delta / max : 0, value: max };
}

function classify({ hue: h, saturation: s, value: v }) {
  if (v <= .23 && s <= .45) return 'black';
  if (s <= .18) return v >= .9 ? 'white' : 'grey';
  if (h >= 10 && h < 65 && (v < .7 || (s < .5 && v < .9))) return 'brown';
  if (h < 15 || h >= 345) return s < .55 && v >= .75 ? 'pink' : 'red';
  if (h < 45) return 'orange';
  if (h < 70) return 'yellow';
  if (h < 175) return 'green';
  if (h < 260) return 'blue';
  if (h < 300) return 'violet';
  return v >= .65 ? 'pink' : 'violet';
}

// Redaktionelle Grenzfälle: RGB-Werte plus Farbname, keine Hersteller-Klassifikation.
const overrides = {
  'Dryad Bark': 'brown', 'Nuln Oil': 'black',
  'Deathclaw Brown': 'brown', 'Doombull Brown': 'brown', 'Gorthor Brown': 'brown',
  'Mournfang Brown': 'brown', 'Rhinox Hide': 'brown', 'Tuskgor Fur': 'brown',
  'Verminlord Hide': 'brown', 'Warplock Bronze': 'brown',
  'Leadbelcher': 'grey', 'Mechanicus Standard Grey': 'grey',
  'Daemonette Hide': 'violet', 'Genestealer Purple': 'violet', 'Naggaroth Night': 'violet',
  'Pink Horror': 'pink', 'Lugganath Orange': 'orange',
  'Jokaero Orange': 'orange', 'Squig Orange': 'orange',
  'Dorn Yellow': 'yellow', 'Death Guard Green': 'green', "Nurgle's Rot": 'green',
};

const seen = new Set();
const colours = catalogue.colors.map(colour => {
  if (!/^#[0-9a-f]{6}$/i.test(colour.hex) || !Number.isInteger(colour.id) || colour.id < 1 || colour.id > 999) throw Error('Invalid source colour');
  const rgb = colour.hex.slice(1).match(/../g).map(value => parseInt(value, 16));
  if (rgb.join(',') !== colour.rgb.replaceAll(' ', '')) throw Error(`RGB/HEX mismatch: ${colour.name}`);
  const values = hsv(colour.hex);
  const category = overrides[colour.name] ?? classify(values);
  const group = groups.find(group => group.id === category);
  // Die stabile Katalog-ID ist die dreistellige Farbkennung, keine Gruppennummer.
  const tagPrefix = `C${group.code}${String(colour.id).padStart(3, '0')}`;
  if (seen.has(tagPrefix)) throw Error('Duplicate prefix');
  seen.add(tagPrefix);
  return { ...colour, category, tagPrefix,
    mappingStatus: 'proposed',
    classification: { method: overrides[colour.name] ? 'reviewed-override' : 'hsv-v1', hue: +values.hue.toFixed(1), saturation: +values.saturation.toFixed(3), value: +values.value.toFixed(3) } };
});
if (colours.length !== 189 || new Set(colours.map(colour => colour.id)).size !== 189) throw Error('Expected 189 unique colours');
if (colours.find(colour => colour.name === 'Abaddon Black')?.tagPrefix !== 'CBLK001') throw Error('Abaddon prefix changed');

const mapping = { ...catalogue, schemaVersion: 1, source,
  status: 'proposed-not-reconciled-with-existing-tags',
  tagFormat: 'C + groupCode (3 letters) + catalogue colourId (3 digits) + specimen (1 digit, 0–9)',
  notes: ['Grouping is based on display RGB values, not paint range or measured camera colour.',
    'Metallic finishes cannot be inferred from HEX.', 'Existing ten programmed tags must be reconciled before use.',
    'Do not regenerate or change prefixes after programming tags without an explicit migration.'],
  groups, colors: colours };
fs.mkdirSync(path.join(root, 'data'), { recursive: true });
fs.writeFileSync(path.join(root, 'data/citadel-colours.json'), JSON.stringify(mapping, null, 2) + '\n');
const lines = ['# Citadel-Farbgruppen und RFID-Präfixe', '',
  'Generierte Übersicht. Alle Präfixe sind Vorschläge; bestehende Tags sind noch nicht abgeglichen.', '',
  'Die Nummer im Präfix ist die ursprüngliche Katalog-ID. Die letzte Ziffer 0–9 für den einzelnen Topf wird später ergänzt.', ''];
for (const group of groups) {
  const entries = colours.filter(colour => colour.category === group.id);
  console.log(`${group.name}: ${entries.length} — ${entries.map(colour => colour.name).join(', ')}`);
  lines.push(`## ${group.name} (${entries.length})`, '', '| ID | Farbe | HEX | Präfix |', '| --- | --- | --- | --- |');
  for (const colour of entries) lines.push(`| ${colour.id} | ${colour.name} | ${colour.hex} | ${colour.tagPrefix} |`);
  lines.push('');
}
fs.writeFileSync(path.join(root, 'docs/colour-mapping.md'), lines.join('\n') + '\n');
console.log(`Validated ${colours.length} colours and unique prefixes.`);
