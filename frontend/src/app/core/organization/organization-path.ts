/**
 * The organization being looked at is in the address: `/a/<slug>/planning`. The router works inside
 * `/a/<slug>` (see `APP_BASE_HREF` in app.config.ts), so routes and links never mention it.
 *
 * It is read once: going to another organization, or leaving it for a page that belongs to none,
 * loads the app again. Nothing of the previous one is kept, whatever a store remembers.
 */
export const ORGANIZATION_SLUG: string | null =
  /^\/a\/([a-z0-9-]+)(?:\/|$)/.exec(window.location.pathname)?.[1] ?? null;

/** What the router's addresses are relative to. */
export const ROUTER_BASE = ORGANIZATION_SLUG ? organizationPath(ORGANIZATION_SLUG) : '/';

export function organizationPath(slug: string): string {
  return `/a/${slug}/`;
}

/** Opens a page out of the current organization (or of none). */
export function leaveTo(path: string, { replace = false } = {}): void {
  if (replace) window.location.replace(path);
  else window.location.assign(path);
}

const LAST_KEY = 'last_organization';

/** The one to open first the next time. */
export const lastOrganization = {
  read: (): string | null => localStorage.getItem(LAST_KEY),
  write: (slug: string): void => localStorage.setItem(LAST_KEY, slug),
};
