/** Colours a proof state may have, as p-button knows them. */
export type Severity =
  'success' | 'info' | 'warn' | 'danger' | 'help' | 'primary' | 'secondary' | 'contrast';
export type TagSeverity = 'success' | 'info' | 'warn' | 'danger' | 'secondary' | 'contrast';

export function buttonSeverity(color: string): Severity {
  return (color || 'secondary') as Severity;
}

/** p-tag knows fewer severities than p-button. */
export function tagSeverity(color: string): TagSeverity {
  if (color === 'primary' || color === 'help') return 'info';
  return (color || 'secondary') as TagSeverity;
}
