import { it } from 'vitest';
import { createSkirmishWorld } from '../../src/data/simData';
import { aiMatch, data, runMatch, stepWithAi } from '../unit/aiHelpers';
import type { AiDifficulty, WorldState } from '../../src/sim/types';

// Not part of CI.
//   `MATCHES=20 SEED=100 npm run ai:soak`          difficulty round robin on the default map
//   `MAPS=all PAIR=normal-normal MATCHES=2 npm run ai:soak`   each skirmish map, with a unit mix
// Prints winner, length, first contact, units bought per side and ore left banked.
const MATCHES = Number(process.env.MATCHES ?? '10');
const SEED = Number(process.env.SEED ?? '1');
const LIMIT_MIN = Number(process.env.LIMIT ?? '45');
const LEVELS = ['easy', 'normal', 'hard'] as const;

interface MatchReport {
  winner: string;
  minutes: number;
  firstContactMin: number | null;
  firstFighterMin: Record<number, number | null>;
  bought: Record<number, Record<string, number>>;
  oreLeft: Record<number, number>;
  bankedMinutes: Record<number, number>;
  stuck: number;
}

function shortName(typeId: string): string {
  return typeId.replace(/^(unit|structure)\.(human|alien)\./, '');
}

function play(world: WorldState, maxMinutes: number): MatchReport {
  let state = world;
  const limit = maxMinutes * 60 * 20;
  const seen = new Set(state.units.map((u) => u.id));
  const seenStructures = new Set(state.structures.map((s) => s.id));
  const hp = new Map(state.units.map((u) => [u.id, u.hp]));
  const bought: Record<number, Record<string, number>> = {};
  const firstFighterMin: Record<number, number | null> = {};
  const bankedTicks: Record<number, number> = {};
  for (const side of state.factions) {
    bought[side.player] = {};
    firstFighterMin[side.player] = null;
    bankedTicks[side.player] = 0;
  }
  let firstContact: number | null = null;
  while (state.result === null && state.tick < limit) {
    state = stepWithAi(state);
    const minute = state.tick / 1200;
    for (const unit of state.units) {
      if (!seen.has(unit.id)) {
        seen.add(unit.id);
        const type = state.unitTypes.get(unit.typeId);
        if (type?.deploysTo) {
          continue;
        }
        const tally = (bought[unit.owner] ??= {});
        tally[shortName(unit.typeId)] = (tally[shortName(unit.typeId)] ?? 0) + 1;
        if (type?.weapon && type.workerKind === null && firstFighterMin[unit.owner] === null) {
          firstFighterMin[unit.owner] = minute;
        }
      }
      const before = hp.get(unit.id);
      if (firstContact === null && before !== undefined && unit.hp < before) {
        firstContact = minute;
      }
      hp.set(unit.id, unit.hp);
    }
    for (const structure of state.structures) {
      if (!seenStructures.has(structure.id)) {
        seenStructures.add(structure.id);
        const tally = (bought[structure.owner] ??= {});
        const name = shortName(structure.typeId);
        tally[name] = (tally[name] ?? 0) + 1;
      }
    }
    if (state.tick % 20 === 0) {
      for (const res of state.resources) {
        if (res.ore >= 400) {
          bankedTicks[res.player] = (bankedTicks[res.player] ?? 0) + 20;
        }
      }
    }
  }
  const oreLeft: Record<number, number> = {};
  const bankedMinutes: Record<number, number> = {};
  for (const res of state.resources) {
    oreLeft[res.player] = Math.round(res.ore);
    bankedMinutes[res.player] = Number(((bankedTicks[res.player] ?? 0) / 1200).toFixed(1));
  }
  return {
    winner: String(state.result?.winner ?? 'none'),
    minutes: Number((state.tick / 1200).toFixed(1)),
    firstContactMin: firstContact === null ? null : Number(firstContact.toFixed(2)),
    firstFighterMin,
    bought,
    oreLeft,
    bankedMinutes,
    stuck: state.units.filter((unit) => unit.stuckTicks > 600).length,
  };
}

function describe(report: MatchReport): string {
  const sides = Object.keys(report.bought)
    .map((player) => {
      const mix = Object.entries(report.bought[Number(player)] ?? {})
        .sort((a, b) => b[1] - a[1])
        .map(([name, count]) => `${name}x${count}`)
        .join(' ');
      const first = report.firstFighterMin[Number(player)];
      return `  p${player}: first fighter ${first === null || first === undefined ? '-' : first.toFixed(2)} min, ore left ${report.oreLeft[Number(player)]}, banked>=400 for ${report.bankedMinutes[Number(player)]} min | ${mix}`;
    })
    .join('\n');
  return `winner ${report.winner} after ${report.minutes} min, first contact ${report.firstContactMin ?? '-'} min, stuck ${report.stuck}\n${sides}`;
}

it('AI soak', () => {
  if (process.env.MAPS) {
    const ids = process.env.MAPS === 'all' ? data.mapRows.map((row) => row.id) : process.env.MAPS.split(',');
    const [a, b] = (process.env.PAIR ?? 'normal-normal').split('-') as [AiDifficulty, AiDifficulty];
    for (const mapId of ids) {
      for (let i = 0; i < MATCHES; i += 1) {
        const world = createSkirmishWorld(
          data,
          SEED + i,
          [
            { player: 1, faction: 'human', controller: 'ai', difficulty: a },
            { player: 2, faction: 'alien', controller: 'ai', difficulty: b },
          ],
          { fog: true, mapId },
        );
        console.log(`${mapId} seed ${SEED + i} ${a}-vs-${b}: ${describe(play(world, LIMIT_MIN))}`);
      }
    }
    return;
  }
  for (let i = 0; i < MATCHES; i += 1) {
    const a = LEVELS[i % 3] ?? 'normal';
    const b = LEVELS[(i + 1) % 3] ?? 'normal';
    if (process.env.DETAIL) {
      console.log(`seed ${SEED + i} ${a}-vs-${b}: ${describe(play(aiMatch(SEED + i, a, b), LIMIT_MIN))}`);
      continue;
    }
    const { world, tick } = runMatch(aiMatch(SEED + i, a, b), LIMIT_MIN);
    const stuck = world.units.filter((unit) => unit.stuckTicks > 600).length;
    console.log(
      `seed ${SEED + i} ${a}-vs-${b}: winner ${String(world.result?.winner ?? 'none')} after ${(tick / 1200).toFixed(1)} min, stuck units ${stuck}`,
    );
  }
});
