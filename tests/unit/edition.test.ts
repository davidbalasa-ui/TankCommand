import { describe, expect, it } from 'vitest';
import rawManifest from '../../public/assets/manifest.json';
import { applyEdition, setEdition } from '../../src/assets/edition';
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

describe('edition choice in Settings', () => {
  it('stores the choice, drops ?edition= from the address and reloads', () => {
    const stored = new Map<string, string>();
    const urls: string[] = [];
    let reloads = 0;
    const ok = setEdition('fun', {
      storage: { setItem: (key, value) => void stored.set(key, value) },
      location: { href: 'https://tankcommand.vercel.app/?edition=classic&x=1', search: '?edition=classic&x=1' },
      replaceUrl: (url) => void urls.push(url),
      reload: () => {
        reloads += 1;
      },
    });
    expect(ok).toBe(true);
    expect(stored.get('tc.edition')).toBe('fun');
    expect(urls).toEqual(['https://tankcommand.vercel.app/?x=1']);
    expect(reloads).toBe(1);
  });

  it('changes nothing when the choice cannot be stored', () => {
    let reloads = 0;
    const ok = setEdition('fun', {
      storage: {
        setItem: () => {
          throw new Error('blocked');
        },
      },
      reload: () => {
        reloads += 1;
      },
    });
    expect(ok).toBe(false);
    expect(reloads).toBe(0);
  });
});
