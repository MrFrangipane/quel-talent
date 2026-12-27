import { DatePipe } from '@angular/common';
import {
  Component,
  computed,
  effect,
  inject,
  input,
  OnDestroy,
  signal,
  untracked,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import {
  MailCampaignResponse,
  MailCampaignsClient,
  OccurrenceResponse,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { MailSenderBadgeComponent } from './mail-sender-badge.component';
import { CAMPAIGN_STATUS, fromApiDateTime, isCampaignActive } from './mailing-model';

const REFRESH_MS = 5000;

/** "Gérer un évènement" › Envois: the edition's campaigns, newest first, refreshed while one is sending. */
@Component({
  selector: 'app-mailing-widget',
  imports: [DatePipe, RouterLink, ButtonModule, MailSenderBadgeComponent, TableModule, TagModule],
  template: `
    <div class="flex flex-column gap-3">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2">
        <div class="flex flex-column gap-1">
          <span class="text-color-secondary text-sm"
            >Emails envoyés aux invités et aux participants de l'édition.</span
          >
          <app-mail-sender-badge />
        </div>
        <div class="flex gap-2">
          <p-button
            label="Modèles"
            icon="pi pi-file-edit"
            severity="secondary"
            [outlined]="true"
            routerLink="/mailing/templates"
          />
          <p-button label="Nouvel envoi" icon="pi pi-send" routerLink="/mailing/new" />
        </div>
      </div>

      <p-table
        [value]="campaigns()"
        [loading]="loading() && !campaigns().length"
        [rowHover]="true"
        [scrollable]="true"
        styleClass="text-sm"
      >
        <ng-template #header>
          <tr>
            <th>Date</th>
            <th>Modèle</th>
            <th>Envois</th>
            <th>Statut</th>
          </tr>
        </ng-template>
        <ng-template #body let-campaign>
          @let status = statusOf(campaign);
          <tr class="cursor-pointer" (click)="open(campaign)">
            <td class="white-space-nowrap">
              {{ createdAt(campaign) | date: 'dd/MM/yyyy HH:mm' }}
            </td>
            <td>
              {{ campaign.template_name }}
              @if (campaign.pass_number > 1) {
                <p-tag
                  [value]="'Passage ' + campaign.pass_number"
                  severity="secondary"
                  styleClass="ml-1"
                />
              }
            </td>
            <td class="white-space-nowrap">
              {{ campaign.counts.sent }} / {{ campaign.counts.total }}
              @if (campaign.counts.failed) {
                <span class="text-red-500 ml-1">· {{ campaign.counts.failed }} échec(s)</span>
              }
            </td>
            <td><p-tag [value]="status.label" [severity]="status.severity" /></td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="4" class="font-italic text-color-secondary">
              Aucun envoi pour l'instant.
            </td>
          </tr>
        </ng-template>
      </p-table>
    </div>
  `,
})
export class MailingWidgetComponent implements OnDestroy {
  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);
  private readonly client = inject(MailCampaignsClient);
  private readonly messageService = inject(MessageService);
  private readonly router = inject(Router);

  readonly campaigns = signal<MailCampaignResponse[]>([]);
  readonly loading = signal(false);
  private readonly anyActive = computed(() =>
    this.campaigns().some((c) => isCampaignActive(c.status)),
  );
  private timer: ReturnType<typeof setTimeout> | undefined;
  private destroyed = false;

  constructor() {
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      this.occurrenceId();
      untracked(() => {
        this.campaigns.set([]);
        this.load();
      });
    });
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    clearTimeout(this.timer);
  }

  statusOf(campaign: MailCampaignResponse) {
    return CAMPAIGN_STATUS[campaign.status];
  }

  createdAt(campaign: MailCampaignResponse): Date | null {
    return fromApiDateTime(campaign.created_at);
  }

  open(campaign: MailCampaignResponse): void {
    this.router.navigate(['/mailing/campaigns', campaign.id]);
  }

  private load(): void {
    this.loading.set(true);
    const occurrenceId = this.occurrence().id;
    this.client.get_mail_campaigns().subscribe({
      next: (campaigns) => {
        if (this.occurrence().id !== occurrenceId) return;
        this.campaigns.set(campaigns.filter((c) => c.occurrence_id === occurrenceId));
        this.loading.set(false);
        this.scheduleRefresh();
      },
      error: (error) => {
        this.loading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  private scheduleRefresh(): void {
    clearTimeout(this.timer);
    if (this.anyActive() && !this.destroyed) {
      this.timer = setTimeout(() => this.load(), REFRESH_MS);
    }
  }
}
