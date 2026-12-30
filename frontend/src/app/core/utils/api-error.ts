import { ApiException } from '../api/api-client';

/** Not written for users: the generic answers of the API are in English. */
const TECHNICAL =
  /not found$|^no .+ found$|^not authenticated$|^insufficient permissions$|^email not suppressed$/i;

function detailOf(response: string): unknown {
  try {
    return JSON.parse(response)?.detail;
  } catch {
    return undefined; // not JSON: a page of the web server
  }
}

/** Message for the user from an API error: the one the API wrote for them, or a general one. */
export function apiErrorMessage(error: unknown, fallback?: string): string {
  const general = fallback ?? 'Une erreur est survenue';
  if (!ApiException.isApiException(error)) return general;
  const detail = detailOf(error.response);
  if (typeof detail === 'string' && !TECHNICAL.test(detail)) return detail;
  switch (error.status) {
    case 0:
      return 'Le serveur ne répond pas : vérifiez votre connexion';
    case 401:
      return 'Session expirée : reconnectez-vous';
    case 403:
      return "Vous n'avez pas les droits nécessaires";
    case 404:
      return fallback ?? 'Élément introuvable';
    case 413:
      return 'Fichier trop volumineux';
    case 422:
      return fallback ?? 'Certaines informations ne sont pas valides';
    default:
      return general;
  }
}
