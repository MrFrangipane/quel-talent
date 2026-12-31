/**
 * The help is a site of its own, served beside the app (`frontend/help`). A page about a screen is named by the
 * route of that screen: `data: { help: 'page#section' }`.
 */
export const HELP_URL = '/help/';

export function helpUrl(page: string): string {
  return HELP_URL + page;
}
