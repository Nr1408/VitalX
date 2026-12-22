import type { TooltipProps } from 'recharts';

type ChartValue = number | string | (number | string)[];
type ChartName = number | string;
type Formatter = NonNullable<TooltipProps<ChartValue, ChartName>['formatter']>;

export const createChartTooltipFormatter = (units: Record<string, string>): Formatter =>
  (value, name, item) => {
    const label = String(name);
    if (typeof value !== 'number' || !Number.isFinite(value)) {
      return [String(value), label];
    }

    const dataKey = String(item.dataKey ?? name);
    const formattedValue = new Intl.NumberFormat(undefined, {
      maximumFractionDigits: 2,
    }).format(value);
    const unit = units[dataKey];
    return [unit ? `${formattedValue} ${unit}` : formattedValue, label];
  };
