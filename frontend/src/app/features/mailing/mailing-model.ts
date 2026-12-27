import { CampaignStatus, DeliveryStatus, StaffFilter } from '../../core/api/api-client';

type Severity = 'success' | 'info' | 'warn' | 'danger' | 'secondary';

export const CAMPAIGN_STATUS: Record<CampaignStatus, { label: string; severity: Severity }> = {
  [CampaignStatus.Queued]: { label: 'En attente', severity: 'secondary' },
  [CampaignStatus.Sending]: { label: 'En cours', severity: 'info' },
  [CampaignStatus.Done]: { label: 'Terminée', severity: 'success' },
  [CampaignStatus.Cancelled]: { label: 'Annulée', severity: 'warn' },
};

export const DELIVERY_STATUS: Record<DeliveryStatus, { label: string; severity: Severity }> = {
  [DeliveryStatus.Queued]: { label: 'En attente', severity: 'secondary' },
  [DeliveryStatus.Sending]: { label: 'En cours', severity: 'info' },
  [DeliveryStatus.Sent]: { label: 'Envoyé', severity: 'success' },
  [DeliveryStatus.Failed]: { label: 'Échec', severity: 'danger' },
  [DeliveryStatus.Cancelled]: { label: 'Annulé', severity: 'warn' },
};

export const STAFF_OPTIONS = [
  { label: 'Tous', value: StaffFilter.All },
  { label: 'Staff seulement', value: StaffFilter.Only },
  { label: 'Sans le staff', value: StaffFilter.Exclude },
];

/** Still being sent: worth refreshing. */
export function isCampaignActive(status: CampaignStatus): boolean {
  return status === CampaignStatus.Queued || status === CampaignStatus.Sending;
}

/** The API's datetimes are UTC without an offset: read them as UTC, not as local time. */
export function fromApiDateTime(value: string | null | undefined): Date | null {
  if (!value) return null;
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`);
}

/** One id per opened send form: submitting it twice creates a single campaign. */
export function newRequestId(): string {
  return crypto.randomUUID();
}

export function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return `${count} ${count > 1 ? pluralForm : singular}`;
}
