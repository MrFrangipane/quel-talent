/** What the admins send to the people of their association. */
export function joinUrl(secret: string): string {
  return `${window.location.origin}/join/${secret}`;
}
