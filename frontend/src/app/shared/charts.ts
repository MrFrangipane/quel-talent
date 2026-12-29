/** Helpers shared by the charts: chart.js draws on a canvas, out of reach of CSS and pipes. */

const euro = new Intl.NumberFormat('fr-FR', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
});

export function formatEuro(value: number): string {
  return euro.format(value);
}

/** The app's icons, for the characters the text font does not have. */
export const ICON_FONT = "'Helvetica Neue', Helvetica, Arial, primeicons, sans-serif";

/** A name preceded by its icon, as text: to be drawn with `ICON_FONT`. */
export function iconLabel(icon: string, name: string): string {
  const element = document.createElement('i');
  element.className = `pi ${icon}`;
  document.body.append(element);
  const content = getComputedStyle(element, '::before').content;
  element.remove();
  const glyph = /^"(.+)"$/.exec(content)?.[1];
  return glyph ? `${glyph}  ${name}` : name;
}

/** Current value of a theme variable, e.g. `--p-text-color`. */
export function cssColor(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
