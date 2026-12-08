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

const FUN_NAMES: ReadonlyArray<[RegExp, string]> = [
  [/\bTerran Coalition\b/g, 'Xylos'],
  [/\bTerrans\b/g, 'Xylos'],
  [/\bTerran\b/g, 'Xylos'],
  [/\bterrans\b/g, 'Xylos'],
  [/\bterran\b/g, 'Xylos'],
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
  return result;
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
