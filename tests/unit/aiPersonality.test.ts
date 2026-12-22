import { describe, expect, it } from 'vitest';
import { AI_DATA, aiDataFor } from '../../src/ai/aiData';
import { createSkirmishWorld } from '../../src/data/simData';
import { data, runMatch } from './aiHelpers';

describe('AI personalities', () => {
  it('[AI-18] balanced keeps the difficulty, rusher attacks sooner, turtle builds more towers', () => {
    for (const level of ['easy', 'normal', 'hard'] as const) {
      expect(aiDataFor(level)).toBe(AI_DATA[level]);
      expect(aiDataFor(level, 'rusher').attackThresholdValue).toBeLessThan(AI_DATA[level].attackThresholdValue);
      expect(aiDataFor(level, 'turtle').attackThresholdValue).toBeGreaterThan(AI_DATA[level].attackThresholdValue);
      expect(aiDataFor(level, 'turtle').fightersPerTurret).toBeLessThan(AI_DATA[level].fightersPerTurret);
    }
  });

  it('[AI-19] a skirmish side keeps the personality it was set up with', () => {
    const world = createSkirmishWorld(data, 7, [
      { player: 1, faction: 'human', controller: 'human' },
      { player: 2, faction: 'alien', controller: 'ai', difficulty: 'normal', personality: 'turtle' },
    ]);
    expect(world.aiStates[0]?.personality).toBe('turtle');
  });
});
