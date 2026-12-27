import { DatePipe } from '@angular/common';
import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import { MailCampaignResponse, MailCampaignsClient } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { MailSenderBadgeComponent } from './mail-sender-badge.component';
import { CAMPAIGN_STATUS, fromApiDateTime, isCampaignActive } from './mailing-model';

const REFRESH_MS = 5000;

/** Every campaign sent, newest first, refreshed while one is still being sent. */
@Component({
  selector: 'app-mailing-history',
  imports: [
    DatePipe,
    RouterLink,
    ButtonModule,
    MailSenderBadgeComponent,
    PageFrameComponent,
    TableModule,
    TagModule,
  ],
  template: `
    <app-page-frame title="Mailing">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div class="flex flex-column gap-1">
          <span class="text-color-secondary">Emails envoyés aux participants d'une édition.</span>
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
            <th>Édition</th>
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
            <td>{{ campaign.template_name }}</td>
            <td>{{ references.occurrenceLabel(campaign.occurrence_id) }}</td>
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
            <td colspan="5" class="font-italic text-color-secondary">
              Aucun envoi pour l'instant.
            </td>
          </tr>
        </ng-template>
      </p-table>
    </app-page-frame>
  `,
})
export class MailingHistoryComponent implements OnInit {
  readonly references = inject(ReferenceDataStore);
  private readonly client = inject(MailCampaignsClient);
  private readonly messageService = inject(MessageService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly campaigns = signal<MailCampaignResponse[]>([]);
  readonly loading = signal(false);
  private readonly anyActive = computed(() =>
    this.campaigns().some((c) => isCampaignActive(c.status)),
  );
  private timer: ReturnType<typeof setTimeout> | undefined;
  private destroyed = false;

  ngOnInit(): void {
    this.references.load();
    this.load();
    this.destroyRef.onDestroy(() => {
      this.destroyed = true;
      clearTimeout(this.timer);
    });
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
    this.client.get_mail_campaigns().subscribe({
      next: (campaigns) => {
        this.campaigns.set(campaigns);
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
