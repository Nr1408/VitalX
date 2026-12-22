import type { OverviewResponse } from './types';

export function hasDashboardRecords(data: OverviewResponse): boolean {
  return Object.values(data.counts).some((count) => (count ?? 0) > 0);
}
