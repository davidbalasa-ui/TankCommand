import { describe, expect, it } from 'vitest';
import rawManifest from '../../public/assets/manifest.json';
import { applyEdition } from '../../src/assets/edition';
import { parseAssetManifest } from '../../src/assets/manifestSchema';

describe('editions', () => {
  const manifest = parseAssetManifest(rawManifest);

  it('classic keeps the original models', () => {
    expect(applyEdition(manifest, 'classic')).toBe(manifest);
  });

  it('fun swaps in the Fun-edition files and drops their old low-detail files', () => {
    const fun = applyEdition(manifest, 'fun');
    const byId = new Map(fun.assets.map((entry) => [entry.id, entry]));
    expect(byId.get('unit.human.lancer')?.path).toBe('assets/models/fun/xylos_manta.glb');
    expect(byId.get('unit.alien.dragonfly')?.path).toBe('assets/models/fun/dragonfly.glb');
    expect(byId.get('structure.alien.radar')?.path).toBe('assets/models/fun/oracle.glb');
    expect(byId.has('unit.human.lancer.lod')).toBe(false);
    expect(byId.has('unit.human.lancer.fun')).toBe(false);
    expect(byId.has('unit.human.poc_tank')).toBe(true);
  });
});
