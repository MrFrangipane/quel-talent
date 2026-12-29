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
    TableModule,
    TagModule,
    TooltipModule,
  ],
  templateUrl: './mailing-widget.component.html',
})
export class MailingWidgetComponent implements OnDestroy {
  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);
  readonly inviteesParams = computed(() => ({
    occurrence_id: this.occurrenceId(),
    dashboard_widget: 'people',
  }));
  private readonly client = inject(MailCampaignsClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly messageService = inject(MessageService);
  private readonly router = inject(Router);

  readonly campaigns = signal<MailCampaignResponse[]>([]);
  /** Team names, to say which teams a campaign was for. */
  private readonly teamNames = signal<ReadonlyMap<number, string>>(new Map());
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
