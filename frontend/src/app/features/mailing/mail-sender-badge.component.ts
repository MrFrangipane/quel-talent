import { Component, inject, OnInit, signal } from '@angular/core';
import { TooltipModule } from 'primeng/tooltip';

import { MailCampaignsClient, MailSenderResponse } from '../../core/api/api-client';

/** Which service sends the emails, and a warning when they are only logged. */
@Component({
  selector: 'app-mail-sender-badge',
  imports: [TooltipModule],
  template: `
    @if (sender(); as sender) {
      @if (sender.delivers) {
        <span
          class="inline-flex align-items-center gap-2 text-sm text-color-secondary"
          [pTooltip]="'Expéditeur : ' + sender.from_name + ' <' + sender.from_email + '>'"
          tooltipPosition="top"
        >
          <i class="pi pi-send"></i>
          Envoi via <span class="font-semibold text-color">{{ sender.name }}</span>
        </span>
      } @else {
        <span
          class="inline-flex align-items-center gap-2 text-sm text-orange-600"
          pTooltip="Votre organisation n'a pas de clé Brevo (Configuration › Organisation) : les emails sont seulement écrits dans le journal du serveur."
          tooltipPosition="top"
        >
          <i class="pi pi-exclamation-triangle"></i>
          {{ sender.name }} : aucun email n'est réellement envoyé
        </span>
      }
    }
  `,
})
export class MailSenderBadgeComponent implements OnInit {
  private readonly client = inject(MailCampaignsClient);

  readonly sender = signal<MailSenderResponse | null>(null);

  ngOnInit(): void {
    this.client.get_mail_sender().subscribe((sender) => this.sender.set(sender));
  }
}
