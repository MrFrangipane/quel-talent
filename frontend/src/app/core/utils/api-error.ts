import { ApiException } from '../api/api-client';

/** Human readable message from an API error (FastAPI `detail`, string or validation list). */
export function apiErrorMessage(error: unknown, fallback = 'Une erreur est survenue'): string {
  if (ApiException.isApiException(error)) {
    try {
      const body = JSON.parse(error.response);
      const detail = body?.detail;
      if (typeof detail === 'string') return detail;
      if (Array.isArray(detail) && detail.length) {
        return detail
          .map((item) => `${(item.loc ?? []).slice(1).join('.')}: ${item.msg}`)
          .join(' — ');
      }
    } catch {
      // not JSON
    }
    if (error.status === 403) return "Vous n'avez pas les droits nécessaires";
    if (error.status === 404) return 'Élément introuvable';
    return error.response || fallback;
  }
  return fallback;
}
