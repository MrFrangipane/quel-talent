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
import { TooltipModule } from 'primeng/tooltip';

import {
  MailCampaignResponse,
  MailCampaignsClient,
  OccurrenceResponse,
  TeamsClient,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { MediaLibraryDialogComponent } from '../media/media-library-dialog.component';
import { MailSenderBadgeComponent } from './mail-sender-badge.component';
import { CAMPAIGN_STATUS, fromApiDateTime, isCampaignActive } from './mailing-model';
import { describeAudience } from './send/send-model';

const REFRESH_MS = 5000;

/** "Gérer un évènement" › Envois: the edition's campaigns, newest first, refreshed while one is sending. */
@Component({
  selector: 'app-mailing-widget',
  imports: [
    DatePipe,
    RouterLink,
    ButtonModule,
    MailSenderBadgeComponent,
    MediaLibraryDialogComponent,
    TableModule,
    TagModule,
    TooltipModule,
  ],
  template: `
    <div class="flex flex-column gap-3">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2">
        <div class="flex flex-column gap-1">
          <span class="text-color-secondary text-sm"
            >Emails envoyés aux invités et aux participants de l'édition.</span
          >
          <app-mail-sender-badge />
        </div>
        <div class="flex flex-wrap gap-2">
          <p-button
            label="Médiathèque"
            icon="pi pi-images"
            severity="secondary"
            [outlined]="true"
            (onClick)="libraryVisible.set(true)"
          />
          <p-button
            label="Modèles"
            icon="pi pi-file-edit"
            severity="secondary"
            [outlined]="true"
            routerLink="/admin"
            [queryParams]="{ tab: 'emails' }"
          />
          <!-- Recipients are chosen in one place, the invite list, which then opens the new campaign. -->
          <p-button
            label="Nouvel envoi"
            icon="pi pi-send"
            pTooltip="Choisissez les destinataires dans Invités, puis « Écrire »"
            tooltipPosition="bottom"
            routerLink="/event-dashboard"
            [queryParams]="inviteesParams()"
          />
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
            <th class="hidden md:table-cell">Date</th>
            <th>Modèle</th>
            <th class="hidden md:table-cell">Destinataires</th>
            <th>Envois</th>
            <th>Statut</th>
          </tr>
        </ng-template>
        <ng-template #body let-campaign>
          @let status = statusOf(campaign);
          <tr class="cursor-pointer" (click)="open(campaign)">
            <td class="hidden md:table-cell white-space-nowrap">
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
              <!-- On phones the date and audience columns fold in under the template. -->
              <div class="md:hidden text-xs text-color-secondary mt-1">
                {{ createdAt(campaign) | date: 'dd/MM HH:mm' }} · {{ audienceOf(campaign) }}
              </div>
            </td>
            <td class="hidden md:table-cell text-color-secondary">{{ audienceOf(campaign) }}</td>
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
    </div>

    <app-media-library-dialog [occurrenceId]="occurrence().id" [(visible)]="libraryVisible" />
  `,
})
export class MailingWidgetComponent implements OnDestroy {
  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);
  readonly inviteesParams = computed(() => ({
    occurrence_id: this.occurrenceId(),
    dashboard_widget: 'invitees',
  }));
  private readonly client = inject(MailCampaignsClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly messageService = inject(MessageService);
  private readonly router = inject(Router);

  readonly campaigns = signal<MailCampaignResponse[]>([]);
  /** Team names, to say which teams a campaign was for. */
  private readonly teamNames = signal<ReadonlyMap<number, string>>(new Map());
  readonly loading = signal(false);
  readonly libraryVisible = signal(false);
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
        this.teamNames.set(new Map());
        this.load();
        this.loadTeams();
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

  audienceOf(campaign: MailCampaignResponse): string {
    return describeAudience(campaign.recipient_filter, this.teamNames());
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

  private loadTeams(): void {
    const occurrenceId = this.occurrence().id;
    this.teamsClient.get_teams(occurrenceId).subscribe({
      next: (teams) => {
        if (this.occurrence().id === occurrenceId) {
          this.teamNames.set(new Map(teams.map((team) => [team.id, team.name])));
        }
      },
      error: () => undefined, // Without names, teams show as "#id": not worth an error.
    });
  }

  private scheduleRefresh(): void {
    clearTimeout(this.timer);
    if (this.anyActive() && !this.destroyed) {
      this.timer = setTimeout(() => this.load(), REFRESH_MS);
    }
  }
}
