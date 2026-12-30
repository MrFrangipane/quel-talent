/** Helpers shared by the charts: chart.js draws on a canvas, out of reach of CSS and pipes. */

const euro = new Intl.NumberFormat('fr-FR', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
});

export function formatEuro(value: number): string {
  return euro.format(value);
}

/** Current value of a theme variable, e.g. `--p-text-color`. */
export function cssColor(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
