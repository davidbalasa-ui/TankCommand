import { detectEdition, type Edition } from '../assets/edition';

/**
 * Player-facing faction names for the current art edition. In the Fun edition the human side is
 * drawn as purple alien Xylos, so every label, menu line and mission text that says "Terran"
 * goes through here at display time (the data keeps the Classic names).
 */
let cached: Edition | null = null;

export function currentEdition(): Edition {
  cached ??= detectEdition();
  return cached;
}

/** For tests: forget the cached edition (or force one). */
export function setEditionForText(edition: Edition | null): void {
  cached = edition;
}

// Unit and structure names: Classic name, Xylos name. Plurals are handled by the pattern.
// Arcadian names are the same in both editions.
const XYLOS_NAMES: ReadonlyArray<[string, string]> = [
  ['Lancer', 'Manta'],
  ['Outrider', 'Shade'],
  ['Prospector', 'Leech'],
  ['Hauler', 'Coil'],
  ['Mender', 'Suture'],
  ['Watchman', 'Gaze'],
  ['Skimmer', 'Wraith'],
  ['Falcon', 'Razor'],
  ['Condor', 'Brood'],
  ['Bulwark', 'Talon'],
  ['Javelin', 'Lash'],
  ['Longbow', 'Spire'],
  ['Landing Pad', 'Hive Crater'],
  ['Metal Station', 'Stab Pump'],
  ['Bastion Gun', 'Lance Bulb'],
  ['Radar Tower', 'Caged Eye'],
  ['Research Lab', 'Crystal Brain'],
  ['Airfield', 'Tongue Roost'],
  ['Harpoon Battery', 'Quill Mound'],
];

const FUN_NAMES: ReadonlyArray<[RegExp, string]> = [
  ...XYLOS_NAMES.map(([classic, fun]): [RegExp, string] => [new RegExp(`\\b${classic}(s?)\\b`, 'g'), `${fun}$1`]),
  [/\bHarpoon Batteries\b/g, 'Quill Mounds'],
  [/\bBastion\b/g, 'Lance Bulb'],
  [/\bHarpoon\b/g, 'Quill'],
  [/\bWatchmen\b/g, 'Gazes'],
  [/\bTerran Coalition\b/g, 'Xylos'],
  [/\bTerrans\b/g, 'Xylos'],
  [/\bTerran\b/g, 'Xylos'],
  [/\bterrans\b/g, 'Xylos'],
  [/\bterran\b/g, 'Xylos'],
  [/\bCoalition\b/g, 'Xylos'],
];

/** The text with faction names swapped for the current edition (unchanged in Classic). */
export function editionText(text: string, edition: Edition = currentEdition()): string {
  if (edition !== 'fun' || !text) {
    return text;
  }
  let result = text;
  for (const [pattern, name] of FUN_NAMES) {
    result = result.replace(pattern, name);
  }
  // "an Outrider" became "an Shade".
  return result.replace(/\b([Aa])n (?=(?:Manta|Shade|Leech|Coil|Suture|Gaze|Razor|Brood|Talon|Lash|Spire|Lance|Quill)\b)/g, '$1 ');
}

/**
 * Renames unit and structure rows in place for the edition, so cards, panels and alerts show the
 * same names as the mission text. Ids are untouched.
 */
export function renameForEdition(tables: ReadonlyArray<Iterable<{ name: string }>>, edition: Edition = currentEdition()): void {
  for (const table of tables) {
    for (const row of table) {
      row.name = editionText(row.name, edition);
    }
  }
}

/** The player-side faction names shown in menus. */
export function factionNames(edition: Edition = currentEdition()): { human: string; humanShort: string; alien: string } {
  return edition === 'fun'
    ? { human: 'Xylos', humanShort: 'Xylos', alien: 'Arcadians' }
    : { human: 'Terran Coalition', humanShort: 'Terran', alien: 'Arcadians' };
}

/** The colour of the human side's dot and emblem half. */
export function humanTint(edition: Edition = currentEdition()): string {
  return edition === 'fun' ? '#b26bff' : '#3fd8ff';
}
