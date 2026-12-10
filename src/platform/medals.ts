import type { CampaignDifficulty, MissionRecord } from './progress';

/** A won mission's medal, worked out from what the progress already keeps (best time, hardest win). */
export type Medal = 'bronze' | 'silver' | 'gold';

export const MEDAL_LABELS: Record<Medal, string> = { bronze: 'Bronze', silver: 'Silver', gold: 'Gold' };

/** What a medal needs to know about the mission. */
export interface MedalMission {
  campaign: 'training' | 'human' | 'alien';
  order: number;
  /** The mission's own time limit, when it has one. */
  timeLimitSec?: number;
}

const TIER: Record<CampaignDifficulty, number> = { easy: 0, normal: 1, hard: 2 };
const MEDALS: readonly Medal[] = ['bronze', 'silver', 'gold'];

/**
 * Par time: a quick but fair win. Missions with a time limit use 60% of it; training lessons get
 * five minutes; story missions get 12 minutes plus a minute per step into the campaign.
 */
export function parTimeSec(mission: MedalMission): number {
  if (mission.timeLimitSec !== undefined) {
    return Math.round(mission.timeLimitSec * 0.6);
  }
  if (mission.campaign === 'training') {
    return 300;
  }
  return 720 + 60 * Math.max(0, mission.order - 1);
}

/**
 * Story missions: Easy wins bronze, Normal silver, Hard gold, and beating par lifts the medal one
 * step. Training (one difficulty): a win is silver, under par is gold. No win, no medal.
 */
export function medalFor(record: MissionRecord | undefined, mission: MedalMission): Medal | null {
  if (!record || record.wins <= 0) {
    return null;
  }
  const fast = record.bestTimeSec <= parTimeSec(mission);
  const base = mission.campaign === 'training' ? 1 : TIER[record.bestDifficulty ?? 'normal'];
  return MEDALS[Math.min(2, base + (fast ? 1 : 0))] ?? 'bronze';
}

/** True when `next` is a better medal than `previous` (for a "new medal" line on the results). */
export function betterMedal(next: Medal | null, previous: Medal | null): boolean {
  if (next === null) {
    return false;
  }
  return previous === null || MEDALS.indexOf(next) > MEDALS.indexOf(previous);
}
