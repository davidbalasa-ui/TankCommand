import { describe, expect, it } from 'vitest';
import { MISSIONS, missionsOf } from '../../src/data/missions';
import type { Action, Condition, MissionRow, Trigger } from '../../src/sim/missionSchema';
import { wordCount } from '../../src/ui/textLimits';

const CAMPAIGNS = ['human', 'alien'] as const;
const SEC = 20;

/** Each campaign's radio: its commander (who also speaks the briefing), a front-line voice, a
 *  rear voice, the other campaign's commander overheard, and UI coaching under "Hint". */
const VOICES: Record<(typeof CAMPAIGNS)[number], string[]> = {
  human: ['Col. Daska', 'Sgt. Brann', 'Ops', 'Matriarch', 'Hint'],
  alien: ['Matriarch', 'Thorn', 'Hive', 'Col. Daska', 'Hint'],
};

type Message = Extract<Action, { t: 'message' }>;

function messages(row: MissionRow): Array<{ trigger: Trigger; message: Message }> {
  return row.triggers.flatMap((trigger) =>
    trigger.do.filter((a): a is Message => a.t === 'message').map((message) => ({ trigger, message })),
  );
}

function playerStart(row: MissionRow): { x: number; z: number } {
  const pad = row.structures.find((s) => s.side === 1 && s.structureType.endsWith('landing_pad'));
  const unit = row.units.find((u) => u.side === 1);
  return pad ?? unit ?? { x: 0, z: 0 };
}

/** The fixed tick a trigger waits for, when its condition is a plain time. */
function fixedTick(cond: Condition): number | null {
  return cond.t === 'time' ? cond.tick : null;
}

describe('[CMP-02] campaign story and roster', () => {
  for (const campaign of CAMPAIGNS) {
    const rows = missionsOf(campaign);

    it(`[CMP-02] ${campaign}: the buy list only grows from mission to mission`, () => {
      let before: string[] = [];
      for (const row of rows) {
        const player = row.sides.find((side) => side.controller === 'human');
        const now = player?.available ?? [];
        const lost = before.filter((item) => !now.includes(item));
        expect(lost, `${row.id} drops items the previous mission sold`).toEqual([]);
        before = now;
      }
    });

    it(`[CMP-02] ${campaign}: only the last mission carries the epilogue`, () => {
      const last = rows[rows.length - 1];
      expect(last?.epilogue?.length ?? 0).toBeGreaterThan(0);
      expect(rows.slice(0, -1).filter((row) => row.epilogue !== undefined).map((row) => row.id)).toEqual([]);
    });

    it(`[CMP-02] ${campaign}: the last three missions use hard AI`, () => {
      for (const row of rows.slice(-3)) {
        const ai = row.sides.filter((side) => side.controller === 'ai');
        expect(ai.length, row.id).toBeGreaterThan(0);
        expect(ai.some((side) => side.difficulty === 'hard'), row.id).toBe(true);
      }
    });

    it(`[CMP-03] ${campaign}: the radio uses the campaign's voices, and the commander opens every mission`, () => {
      const voices = new Set<string>();
      for (const row of rows) {
        const all = messages(row);
        all.forEach(({ message }) => voices.add(message.speaker ?? ''));
        const intro = all.find(({ trigger }) => trigger.id === 'intro');
        expect(intro?.message.speaker, row.id).toBe(VOICES[campaign][0]);
      }
      expect([...voices].sort()).toEqual([...VOICES[campaign]].sort());
    });

    it(`[CMP-03] ${campaign}: every mission has reactive radio from more than one voice`, () => {
      for (const row of rows) {
        const story = messages(row).filter(({ message }) => message.speaker !== 'Hint');
        // The intro plus at least three more lines.
        expect(story.length, row.id).toBeGreaterThanOrEqual(4);
        expect(new Set(story.map(({ message }) => message.speaker)).size, row.id).toBeGreaterThanOrEqual(2);
        // A line for the first loss of the starting army.
        expect(row.triggers.some((t) => t.id === 'rFirstLoss'), row.id).toBe(true);
      }
    });

    it(`[CMP-03] ${campaign}: radio lines are short, and UI coaching goes to the Hint speaker`, () => {
      for (const row of rows) {
        for (const { message } of messages(row)) {
          if (message.speaker === 'Hint') {
            continue;
          }
          expect(wordCount(message.text), `${row.id}: ${message.text}`).toBeLessThanOrEqual(14);
          expect(/\btap\b/i.test(message.text), `${row.id} coaches in a story voice: ${message.text}`).toBe(false);
        }
      }
    });

    it(`[CMP-04] ${campaign}: every mission has a debrief of one or two sentences`, () => {
      for (const row of rows) {
        expect(row.debrief, row.id).toBeTruthy();
        const sentences = (row.debrief ?? '').split(/[.!?](\s|$)/).filter((part) => part.trim().length > 1);
        expect(sentences.length, `${row.id}: ${row.debrief}`).toBeLessThanOrEqual(2);
      }
    });

    it(`[CMP-05] ${campaign}: a mission with a time limit says so in its briefing and objectives`, () => {
      const words = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
      for (const row of rows.filter((r) => r.timeLimitSec !== undefined)) {
        const minutes = Math.round((row.timeLimitSec ?? 0) / 60);
        expect(row.briefing.toLowerCase(), row.id).toContain(`${words[minutes] ?? minutes} minutes`);
        expect(row.objectives.some((o) => o.text.includes(`${minutes} minutes`)), row.id).toBe(true);
      }
    });
  }

  it('[CMP-03] no two radio lines are scheduled for the same moment', () => {
    for (const row of MISSIONS) {
      for (const trigger of row.triggers) {
        const count = trigger.do.filter((a) => a.t === 'message').length;
        expect(count, `${row.id} ${trigger.id}`).toBeLessThanOrEqual(1);
      }
      const ticks = row.triggers
        .filter((t) => t.do.some((a) => a.t === 'message'))
        .map((t) => fixedTick(t.when))
        .filter((tick): tick is number => tick !== null)
        .sort((a, b) => a - b);
      for (let i = 1; i < ticks.length; i += 1) {
        expect((ticks[i] ?? 0) - (ticks[i - 1] ?? 0), `${row.id} lines at ${ticks[i]}`).toBeGreaterThanOrEqual(2 * SEC);
      }
    }
  });

  it('[CMP-06] no Arcadian mission is a copy of the Terran one with the same number', () => {
    for (const alien of missionsOf('alien')) {
      const human = missionsOf('human').find((row) => row.order === alien.order);
      expect(human, alien.id).toBeDefined();
      if (!human) {
        continue;
      }
      const a = playerStart(alien);
      const h = playerStart(human);
      const sameStart = alien.mapId === human.mapId && Math.hypot(a.x - h.x, a.z - h.z) < 20;
      const spawnTimes = (row: MissionRow): string =>
        row.triggers
          .filter((t) => t.do.some((x) => x.t === 'spawn' && x.side !== 1))
          .map((t) => JSON.stringify(t.when))
          .join('|');
      const sameWaves = spawnTimes(alien) === spawnTimes(human) && spawnTimes(alien) !== '';
      const objectives = (row: MissionRow): string => row.objectives.map((o) => o.text).join('|');
      expect(alien.briefing, alien.id).not.toBe(human.briefing);
      expect(objectives(alien) === objectives(human) && (sameStart || sameWaves), alien.id).toBe(false);
      // At least two of: another start, other enemy timings, another objective set.
      const differences = [!sameStart, !sameWaves, objectives(alien) !== objectives(human)].filter(Boolean).length;
      expect(differences, alien.id).toBeGreaterThanOrEqual(2);
    }
  });

  it('[CMP-03] training top-ups grant ore without a line of their own', () => {
    for (const row of missionsOf('training')) {
      for (const trigger of row.triggers.filter((t) => t.id.includes('TopUp'))) {
        expect(trigger.do.some((a) => a.t === 'message'), `${row.id} ${trigger.id}`).toBe(false);
      }
      expect(row.debrief, row.id).toBeTruthy();
    }
  });
});
