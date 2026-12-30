/** Below this, body text is hard to read (WCAG AA). */
export const MIN_TEXT_CONTRAST = 4.5;

export function isHexColor(value: string): boolean {
  return /^#?[0-9a-f]{6}$/i.test(value.trim());
}

export function withHash(value: string): string {
  const color = value.trim();
  return !color || color.startsWith('#') ? color : `#${color}`;
}

function luminance(color: string): number {
  const hex = withHash(color).slice(1);
  const [red, green, blue] = [0, 2, 4].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

/** Black or white, as the server picks it (`|readable`). */
export function readableOn(background: string): string {
  return contrast('#ffffff', background) >= 3 ? '#ffffff' : '#18181b';
}

/** WCAG contrast: 1 (the same color) to 21 (black on white). */
export function contrast(one: string, other: string): number {
  const [darker, lighter] = [luminance(one), luminance(other)].sort((a, b) => a - b);
  return (lighter + 0.05) / (darker + 0.05);
}
