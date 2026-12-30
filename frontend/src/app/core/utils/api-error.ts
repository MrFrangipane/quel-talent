import { ApiException } from '../api/api-client';

/** Codes of the API whose message is not written for users: the wording is chosen here. */
const TECHNICAL_CODES = new Set(['not_found', 'not_authenticated', 'insufficient_permissions']);

/** What the API answers to a request that failed (`shared/http_errors.py`). */
interface ApiErrorBody {
  /** Stable, unlike the message: the one to test for a particular error. */
  code?: string;
  /** The message, or the list of the invalid fields (422). */
  detail?: unknown;
}

function bodyOf(response: string): ApiErrorBody {
  try {
    return JSON.parse(response) ?? {};
  } catch {
    return {}; // not JSON: a page of the web server
  }
}

/** Message for the user from an API error: the one the API wrote for them, or a general one. */
export function apiErrorMessage(error: unknown, fallback?: string): string {
  const general = fallback ?? 'Une erreur est survenue';
  if (!ApiException.isApiException(error)) return general;
  const { code, detail } = bodyOf(error.response);
  if (typeof detail === 'string' && !TECHNICAL_CODES.has(code ?? '')) return detail;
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
