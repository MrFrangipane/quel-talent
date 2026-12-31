/** Tells this page from the others, those of the same user included: the server does not send it back the changes it
 * made itself. Drawn each time the app loads. Not `randomUUID()`, which is missing without https. */
export const PAGE_ID = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
  byte.toString(16).padStart(2, '0'),
).join('');
