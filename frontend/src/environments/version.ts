/**
 * Release tag of this build, shown in the user menu. The Docker build overwrites this file with
 * the pushed git tag (build arg APP_VERSION); local builds keep 'dev'.
 */
export const APP_VERSION = 'dev';
