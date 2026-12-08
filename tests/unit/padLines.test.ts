import { describe, expect, it } from 'vitest';
import { padLines } from '../../src/ui/padLines';

describe('pad production lines in the queue strip', () => {
  it('[PADS-01] one pad: orders wait in turn and their time counts the ones ahead; no pad number', () => {
    const lines = padLines(
      [
        { id: 1, padId: 9, remainingSec: 4 },
        { id: 2, padId: 9, remainingSec: 6 },
        { id: 3, padId: 9, remainingSec: 10 },
      ],
      [9],
    );
    expect(lines.map((line) => line.waiting)).toEqual([false, true, true]);
    expect(lines.map((line) => line.etaSec)).toEqual([4, 10, 20]);
    expect(lines.every((line) => line.padNumber === undefined)).toBe(true);
  });

  it('[PADS-02] two pads run side by side, numbered by pad id', () => {
    const lines = padLines(
      [
        { id: 1, padId: 13, remainingSec: 3 },
        { id: 2, padId: 9, remainingSec: 3 },
        { id: 3, padId: 13, remainingSec: 10 },
        { id: 4, padId: 9, remainingSec: 6 },
      ],
      [13, 9],
    );
    expect(lines.map((line) => line.padNumber)).toEqual([2, 1, 2, 1]);
    expect(lines.map((line) => line.waiting)).toEqual([false, false, true, true]);
    expect(lines.map((line) => line.etaSec)).toEqual([3, 3, 13, 9]);
  });
});
