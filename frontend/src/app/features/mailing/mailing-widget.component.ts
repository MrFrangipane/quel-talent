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
import { ButtonModule } from 'primeng/button';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import {
  MailCampaignResponse,
  MailCampaignsClient,
  EditionResponse,
  TeamsClient,
} from '../../core/api/api-client';
import { plural } from '../../core/utils/plural';
import { fromApiDateTime } from '../../core/utils/dates';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { MailSenderBadgeComponent } from './mail-sender-badge.component';
import { CAMPAIGN_STATUS, isCampaignActive } from './mailing-model';
import { describeAudience } from './send/send-model';

const REFRESH_MS = 5000;

/** "Gérer un évènement" › Envois: the edition's campaigns, newest first, refreshed while one is sending. */
@Component({
  selector: 'app-mailing-widget',
  imports: [
    DatePipe,
    RouterLink,
    ButtonModule,
    LoadStateComponent,
    MailSenderBadgeComponent,
    TableModule,
    TagModule,
    TooltipModule,
  ],
  templateUrl: './mailing-widget.component.html',
})
export class MailingWidgetComponent implements OnDestroy {
  readonly plural = plural;
  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);
  readonly inviteesParams = computed(() => ({
    edition_id: this.editionId(),
    dashboard_widget: 'people',
  }));
  private readonly client = inject(MailCampaignsClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly router = inject(Router);

  readonly campaigns = signal<MailCampaignResponse[]>([]);
  /** Team names, to say which teams a campaign was for. */
  private readonly teamNames = signal<ReadonlyMap<number, string>>(new Map());
  readonly state = new LoadState();
  private readonly anyActive = computed(() =>
    this.campaigns().some((c) => isCampaignActive(c.status)),
  );
  private timer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      this.editionId();
      untracked(() => {
        this.campaigns.set([]);
        this.teamNames.set(new Map());
        this.state.reset();
        this.load();
        this.loadTeams();
      });
    });
  }

  ngOnDestroy(): void {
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

  /** `quiet`: the page refreshes itself, the user did not ask for it. */
  load(quiet = false): void {
    clearTimeout(this.timer);
    const editionId = this.editionId();
    this.state.run(
      this.client.get_mail_campaigns(),
      (campaigns) => {
        this.campaigns.set(campaigns.filter((c) => c.edition_id === editionId));
        this.scheduleRefresh();
      },
      { quiet },
    );
  }

  private loadTeams(): void {
    const editionId = this.edition().id;
    this.teamsClient.get_teams(editionId).subscribe({
      next: (teams) => {
        if (this.edition().id === editionId) {
          this.teamNames.set(new Map(teams.map((team) => [team.id, team.name])));
        }
      },
      error: () => undefined, // Without names, teams show as "#id": not worth an error.
    });
  }

  private scheduleRefresh(): void {
    clearTimeout(this.timer);
    if (this.anyActive()) {
      this.timer = setTimeout(() => this.load(true), REFRESH_MS);
    }
  }
}
