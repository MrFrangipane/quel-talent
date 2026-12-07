import { PrimeIcons } from 'primeng/api';

/** Every PrimeIcons class (`pi pi-xxx` → stored as `pi-xxx`, like the legacy data). */
export const ICON_NAMES: string[] = Object.values(PrimeIcons)
  .map((value) => String(value).replace(/^pi /, ''))
  .sort();

export const SEVERITIES = [
  'success',
  'info',
  'warn',
  'danger',
  'help',
  'primary',
  'secondary',
  'contrast',
];
