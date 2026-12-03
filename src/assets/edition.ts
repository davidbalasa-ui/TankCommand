import type { AssetManifest } from './manifestSchema';

// Two editions share one build. Classic draws the original models; Fun swaps in the Fun-edition
// art (Xylos in place of the Terrans, the reworked Arcadians). An asset `X` with a sibling
// `X.fun` takes the sibling's file in the Fun edition, and its `X.lod` is dropped because the
// Fun models are already phone-sized and have no low-detail file of their own.

export type Edition = 'classic' | 'fun';

const STORAGE_KEY = 'tc.edition';
const FUN_SUFFIX = '.fun';
const LOD_SUFFIX = '.lod';

/** `?edition=fun` (or `classic`) picks the edition and remembers it on this device. */
export function detectEdition(): Edition {
  let edition: Edition = 'classic';
  try {
    const stored = globalThis.localStorage?.getItem(STORAGE_KEY);
    if (stored === 'fun' || stored === 'classic') {
      edition = stored;
    }
    const query = new URLSearchParams(globalThis.location?.search ?? '').get('edition');
    if (query === 'fun' || query === 'classic') {
      edition = query;
      globalThis.localStorage?.setItem(STORAGE_KEY, query);
    }
  } catch {
    // Storage blocked: fall back to the URL or the default.
  }
  return edition;
}

export function applyEdition(manifest: AssetManifest, edition: Edition): AssetManifest {
  const fun = new Map(
    manifest.assets.filter((entry) => entry.id.endsWith(FUN_SUFFIX)).map((entry) => [entry.id, entry]),
  );
  if (edition !== 'fun') {
    return manifest;
  }
  const swapped = new Set<string>();
  const assets = manifest.assets.map((entry) => {
    const alt = fun.get(`${entry.id}${FUN_SUFFIX}`);
    if (!alt) {
      return entry;
    }
    swapped.add(entry.id);
    return { ...entry, path: alt.path, bytes: alt.bytes };
  });
  return {
    ...manifest,
    assets: assets.filter(
      (entry) =>
        !entry.id.endsWith(FUN_SUFFIX) &&
        !(entry.lod && swapped.has(entry.lod.of)) &&
        !(entry.id.endsWith(LOD_SUFFIX) && swapped.has(entry.id.slice(0, -LOD_SUFFIX.length))),
    ),
  };
}
