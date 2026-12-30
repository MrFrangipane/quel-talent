import { ConfirmationService } from 'primeng/api';

interface Question {
  header: string;
  message: string;
  acceptLabel: string;
  accept: () => void;
  rejectLabel?: string;
  /** Also called when the question is closed without an answer. */
  reject?: () => void;
  icon?: string;
  /** Something is lost: red button, and Enter does not accept. */
  danger?: boolean;
}

/** The one way to ask before doing something: every question looks and answers alike. */
export function askConfirmation(
  confirmationService: ConfirmationService,
  { danger = false, icon, rejectLabel = 'Annuler', ...question }: Question,
): void {
  confirmationService.confirm({
    ...question,
    icon: icon ?? (danger ? 'pi pi-exclamation-triangle' : 'pi pi-question-circle'),
    rejectLabel,
    rejectButtonProps: { severity: 'secondary', text: true },
    acceptButtonProps: { severity: danger ? 'danger' : 'primary' },
    defaultFocus: danger ? 'reject' : 'accept',
  });
}

/** `message` says what goes with it, or that it can be restored. */
export function confirmDelete(
  confirmationService: ConfirmationService,
  question: Pick<Question, 'header' | 'message' | 'accept'>,
): void {
  askConfirmation(confirmationService, { ...question, acceptLabel: 'Supprimer', danger: true });
}

/** Before dropping what was typed. */
export function confirmDiscard(
  confirmationService: ConfirmationService,
  accept: () => void,
  reject?: () => void,
): void {
  askConfirmation(confirmationService, {
    header: 'Modifications non enregistrées',
    message: 'Abandonner les modifications ?',
    acceptLabel: 'Abandonner',
    rejectLabel: 'Continuer la modification',
    accept,
    reject,
    danger: true,
  });
}
