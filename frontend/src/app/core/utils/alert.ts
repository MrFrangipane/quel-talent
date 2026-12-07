import { ConfirmationService } from 'primeng/api';

/** One-button dialog, like the legacy `confirm({ rejectVisible: false })` alerts. */
export function showAlert(
  confirmationService: ConfirmationService,
  header: string,
  message: string,
  options: { icon?: string; acceptLabel?: string; accept?: () => void } = {},
): void {
  confirmationService.confirm({
    header,
    message,
    icon: options.icon ?? 'pi pi-exclamation-triangle',
    rejectVisible: false,
    acceptLabel: options.acceptLabel ?? 'OK',
    accept: options.accept,
  });
}
