/**
 * Each landing pad is its own production line (see updateDropQueues in the sim): its orders come
 * down one at a time, oldest first. For the queue strip this works out, per order, which pad's
 * line it is in, whether it waits behind another order on that pad, and how long until it lands.
 */
export interface PadLineOrder {
  id: number;
  padId: number;
  remainingSec: number;
}

export interface PadLineInfo {
  /** 1-based number of the order's pad among the player's pads; absent with a single pad. */
  padNumber?: number;
  /** Behind another order on the same pad (its own clock has not started yet). */
  waiting: boolean;
  /** Seconds until it lands: its own time plus the time of the orders ahead of it on its pad. */
  etaSec: number;
}

/** Line info for each order, in the order given (sort the orders oldest first). */
export function padLines(orders: readonly PadLineOrder[], padIds: readonly number[]): PadLineInfo[] {
  const pads = [...padIds].sort((a, b) => a - b);
  const ahead = new Map<number, number>();
  return orders.map((order) => {
    const before = ahead.get(order.padId);
    ahead.set(order.padId, (before ?? 0) + order.remainingSec);
    const index = pads.indexOf(order.padId);
    return {
      padNumber: pads.length > 1 && index >= 0 ? index + 1 : undefined,
      waiting: before !== undefined,
      etaSec: (before ?? 0) + order.remainingSec,
    };
  });
}
