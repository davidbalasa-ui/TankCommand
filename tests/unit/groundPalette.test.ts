import { describe, expect, it } from 'vitest';
import { groundPalette } from '../../src/render/groundPalette';

describe('groundPalette', () => {
  it('keeps the original land colours in Classic', () => {
    expect(groundPalette('classic').valley).toBe(0x4c6b33);
    expect(groundPalette('classic').far).toBe(0x2f3529);
  });

  it('gives the Fun edition its own land colours for every slot', () => {
    const classic = groundPalette('classic');
    const fun = groundPalette('fun');
    for (const key of Object.keys(classic) as (keyof typeof classic)[]) {
      expect(fun[key]).not.toBe(classic[key]);
    }
  });
});
