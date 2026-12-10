import { existsSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { cutsceneFor } from '../../src/ui/introFilm';

describe('campaign cutscenes', () => {
  it('follow only the act-ending missions of the two story campaigns', () => {
    expect(cutsceneFor('human', 7)).toBe('film/cut-human-7.mp4');
    expect(cutsceneFor('alien', 14)).toBe('film/cut-alien-14.mp4');
    expect(cutsceneFor('alien', 22)).toBe('film/cut-alien-22.mp4');
    expect(cutsceneFor('human', 8)).toBeNull();
    expect(cutsceneFor('training', 7)).toBeNull();
  });

  it('every cutscene file ships for both editions', () => {
    for (const campaign of ['human', 'alien']) {
      for (const order of [7, 14, 22]) {
        for (const suffix of ['', '-fun']) {
          expect(existsSync(`public/film/cut-${campaign}-${order}${suffix}.mp4`), `${campaign} ${order}${suffix}`).toBe(true);
        }
      }
    }
  });
});
