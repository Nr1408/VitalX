export type ChartPeriod = 'daily' | 'weekly' | 'monthly';

export interface ChartBucket<T> {
  key: string;
  label: string;
  items: T[];
}

export function average(values: (number | null | undefined)[]): number | null {
  const present = values.filter((value): value is number => value != null && Number.isFinite(value));
  return present.length ? present.reduce((total, value) => total + value, 0) / present.length : null;
}

export function groupByPeriod<T>(
  items: T[],
  period: ChartPeriod,
  getDate: (item: T) => string,
): ChartBucket<T>[] {
  const sortedItems = items
    .map((item) => ({ item, day: getDate(item).slice(0, 10) }))
    .filter(({ day }) => !Number.isNaN(Date.parse(`${day}T00:00:00Z`)))
    .sort((a, b) => a.day.localeCompare(b.day));
  const buckets = new Map<string, T[]>();

  for (const { item, day } of sortedItems) {
    const date = new Date(`${day}T00:00:00Z`);
    if (period === 'weekly') {
      date.setUTCDate(date.getUTCDate() - ((date.getUTCDay() + 6) % 7));
    } else if (period === 'monthly') {
      date.setUTCDate(1);
    }

    const key = date.toISOString().slice(0, 10);
    const bucket = buckets.get(key) ?? [];
    bucket.push(item);
    buckets.set(key, bucket);
  }

  return Array.from(buckets, ([key, bucketItems]) => {
    const date = new Date(`${key}T00:00:00Z`);
    const label =
      period === 'daily'
        ? date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' })
        : period === 'weekly'
          ? date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' })
          : date.toLocaleDateString(undefined, { month: 'short', year: '2-digit', timeZone: 'UTC' });
    return { key, label, items: bucketItems };
  });
}
