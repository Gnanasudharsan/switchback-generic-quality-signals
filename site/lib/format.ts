// Formatting helpers. Every number shown on the site comes from public/data/*.json,
// which `switchback export-site` writes from the repository's results files.

export function pct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "n/a";
  return `${(value * 100).toFixed(digits)}%`;
}

export function points(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "n/a";
  const p = value * 100;
  return `${p > 0 ? "+" : p < 0 ? "−" : ""}${Math.abs(p).toFixed(digits)}`;
}

export function ciPct(ci: number[] | null | undefined, digits = 1): string {
  if (!ci || ci.length !== 2) return "n/a";
  return `${(ci[0] * 100).toFixed(digits)}–${(ci[1] * 100).toFixed(digits)}%`;
}

export function ciPoints(ci: number[] | null | undefined, digits = 1): string {
  if (!ci || ci.length !== 2) return "n/a";
  return `${points(ci[0], digits)} to ${points(ci[1], digits)}`;
}

export function pValue(p: number | null | undefined): string {
  if (p === null || p === undefined) return "n/a";
  if (p < 0.001) return "< 0.001";
  return p.toFixed(3);
}

export function count(n: number): string {
  return n.toLocaleString("en-US");
}

export function weeks(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "n/a";
  return `${value.toFixed(digits)} weeks`;
}

export function magnitude(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "n/a";
  return (Math.abs(value) * 100).toFixed(digits);
}
