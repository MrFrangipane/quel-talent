/**
 * The help is a site of its own, served beside the app (`frontend/help`). A page about a screen is named by the
 * route of that screen: `data: { help: 'page#section' }`. One with tabs also says which are theirs, with `helpTabs`.
 */
export const HELP_URL = '/help/';

/** The pages of the help about the tabs of a screen, which its address names in a query parameter. */
export interface HelpTabs {
  param: string;
  pages: Record<string, string>;
}

export function helpUrl(page: string): string {
  return HELP_URL + page;
}
