import { DatePipe } from '@angular/common';
import {
  Component,
  computed,
  DestroyRef,
  effect,
  inject,
  input,
  OnInit,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { ProgressBarModule } from 'primeng/progressbar';
import { SelectButtonModule } from 'primeng/selectbutton';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';
import { Observable } from 'rxjs';

import {
  CampaignStatus,
  CreateFollowUpRequest,
  DeliveryStatus,
  MailCampaignDetailResponse,
  MailCampaignResponse,
  MailCampaignsClient,
  MailDeliveryContentResponse,
  MailDeliveryResponse,
  MailRecipientsSummaryResponse,
  TeamsClient,
} from '../../../core/api/api-client';
import { plural } from '../../../core/utils/plural';
import { Messages } from '../../../core/messages.service';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { askConfirmation } from '../../../core/utils/confirm';
import { fromApiDateTime } from '../../../core/utils/dates';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { MailFrameComponent } from '../mail-frame.component';
import { RecipientsSummaryComponent } from '../send/recipients-summary.component';
import { describeAudience } from '../send/send-model';
import { CAMPAIGN_STATUS, DELIVERY_STATUS, isCampaignActive, newRequestId } from '../mailing-model';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { SearchFieldComponent } from '../../../shared/components/search-field.component';

const REFRESH_MS = 3000;

type DeliveryFilter = 'all' | 'failed' | 'pending';

/** Progress of one campaign: counts, who got it, why it failed; retry or cancel. */
@Component({
  selector: 'app-campaign-detail',
  imports: [
    SearchFieldComponent,
    DialogFooterComponent,
    DatePipe,
    FormsModule,
    RouterLink,
    DialogDirective,
    ButtonModule,
    DialogModule,
    LoadStateComponent,
    ProgressBarModule,
    SelectButtonModule,
    TableModule,
    TagModule,
    TooltipModule,
    MailFrameComponent,
    PageFrameComponent,
    RecipientsSummaryComponent,
  ],
  templateUrl: './campaign-detail.component.html',
})
export class CampaignDetailComponent implements OnInit {
  readonly references = inject(ReferenceDataStore);
  private readonly client = inject(MailCampaignsClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly router = inject(Router);

  /** Route parameter. */
  readonly id = input.required<string>();

  readonly plural = plural;
  readonly cancelled = CampaignStatus.Cancelled;
  readonly filters: { label: string; value: DeliveryFilter }[] = [
    { label: 'Tous', value: 'all' },
    { label: 'Échecs', value: 'failed' },
    { label: 'En attente', value: 'pending' },
  ];

  readonly campaign = signal<MailCampaignDetailResponse | null>(null);
  /** Team names of the campaign's edition, to say which teams it was for. */
  private readonly teamNames = signal<ReadonlyMap<number, string>>(new Map());
  private readonly editionId = computed(() => this.campaign()?.edition_id ?? null);
  readonly isHandPicked = computed(() => !!this.campaign()?.recipient_filter.contact_keys?.length);
  readonly audience = computed(() => {
    const campaign = this.campaign();
    return campaign ? describeAudience(campaign.recipient_filter, this.teamNames()) : '';
  });
  readonly state = new LoadState();
  readonly busy = signal(false);
  readonly deliveryFilter = signal<DeliveryFilter>('all');
  readonly search = signal('');
  readonly openingId = signal<number | null>(null);
  readonly openedDelivery = signal<MailDeliveryContentResponse | null>(null);
  readonly followUp = signal<MailRecipientsSummaryResponse | null>(null);
  readonly followUpLoading = signal(false);
  /** Back to "Gérer un évènement" › Envois, on this campaign's edition. */
  readonly backParams = computed(() => ({
    dashboard_widget: 'mailing',
    edition_id: this.campaign()?.edition_id ?? null,
  }));
  readonly followUpTooltip = computed(() =>
    this.campaign()?.template_id
      ? "Le même modèle et les mêmes filtres, à qui ne l'a pas encore reçu"
      : 'Le modèle a été supprimé',
  );
  readonly followUpSending = signal(false);
  /** One per opened follow-up dialog: confirming twice creates a single pass. */
  private followUpRequestId = newRequestId();

  readonly active = computed(() => {
    const campaign = this.campaign();
    return !!campaign && isCampaignActive(campaign.status);
  });
  readonly campaignStatus = computed(() => {
    const campaign = this.campaign();
    return campaign ? CAMPAIGN_STATUS[campaign.status] : null;
  });
  readonly createdAt = computed(() => fromApiDateTime(this.campaign()?.created_at));
  readonly progress = computed(() => {
    const counts = this.campaign()?.counts;
    if (!counts?.total) return 0;
    const finished = counts.sent + counts.failed + counts.cancelled;
    return Math.round((finished / counts.total) * 100);
  });
  readonly deliveries = computed(() => {
    const filter = this.deliveryFilter();
    const search = this.search().trim().toLowerCase();
    return (this.campaign()?.deliveries ?? []).filter((delivery) => {
      if (filter === 'failed' && delivery.status !== DeliveryStatus.Failed) return false;
      if (
        filter === 'pending' &&
        delivery.status !== DeliveryStatus.Queued &&
        delivery.status !== DeliveryStatus.Sending
      ) {
        return false;
      }
      return (
        !search ||
        delivery.full_name.toLowerCase().includes(search) ||
        delivery.email.toLowerCase().includes(search)
      );
    });
  });

  private timer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    // A new pass opens on this same page: follow the route parameter.
    effect(() => {
      this.id();
      untracked(() => {
        this.campaign.set(null);
        this.state.reset();
        this.load();
      });
    });
    // Team names of the campaign's edition (fetched again only if the edition changes).
    effect(() => {
      const editionId = this.editionId();
      untracked(() => this.teamNames.set(new Map()));
      if (editionId === null) return;
      this.teamsClient.get_teams(editionId).subscribe({
        next: (teams) => this.teamNames.set(new Map(teams.map((team) => [team.id, team.name]))),
        error: () => undefined, // Without names, teams show as "#id": not worth an error.
      });
    });
  }

  ngOnInit(): void {
    this.references.load();
    this.destroyRef.onDestroy(() => clearTimeout(this.timer));
  }

  deliveryStatusOf(delivery: MailDeliveryResponse) {
    return DELIVERY_STATUS[delivery.status];
  }

  sentAt(delivery: MailDeliveryResponse): Date | null {
    return fromApiDateTime(delivery.sent_at);
  }

  openDelivery(delivery: MailDeliveryResponse): void {
    this.openingId.set(delivery.id);
    this.client.get_mail_delivery(this.campaignId(), delivery.id).subscribe({
      next: (content) => {
        this.openingId.set(null);
        this.openedDelivery.set(content);
      },
      error: (error) => {
        this.openingId.set(null);
        this.messages.error(error);
      },
    });
  }

  openFollowUp(): void {
    this.followUpLoading.set(true);
    this.client.get_mail_follow_up_summary(this.campaignId()).subscribe({
      next: (summary) => {
        this.followUpLoading.set(false);
        if (!summary.recipient_count && !summary.rendering_failures.length) {
          this.messages.info(
            'Personne de nouveau',
            'Tout le monde a déjà reçu cet envoi (ou va le recevoir).',
          );
          return;
        }
        this.followUpRequestId = newRequestId();
        this.followUp.set(summary);
      },
      error: (error) => {
        this.followUpLoading.set(false);
        this.messages.error(error);
      },
    });
  }

  sendFollowUp(summary: MailRecipientsSummaryResponse): void {
    if (this.followUpSending()) return;
    this.followUpSending.set(true);
    const body = new CreateFollowUpRequest({
      expected_recipient_count: summary.recipient_count,
      client_request_id: this.followUpRequestId,
    });
    this.client.create_mail_follow_up(this.campaignId(), body).subscribe({
      next: (campaign) => {
        this.followUpSending.set(false);
        this.followUp.set(null);
        this.router.navigate(['/mailing/campaigns', campaign.id]);
      },
      error: (error) => {
        this.followUpSending.set(false);
        this.messages.error(error);
        // The list changed since it was shown (409): show the new one.
        this.followUp.set(null);
        this.openFollowUp();
      },
    });
  }

  retry(): void {
    const failed = this.campaign()?.counts.failed ?? 0;
    askConfirmation(this.confirmationService, {
      header: 'Relancer les échecs',
      message: `Renvoyer les ${plural(failed, 'email')} en échec ?`,
      icon: 'pi pi-refresh',
      acceptLabel: 'Relancer',
      accept: () => this.run(this.client.retry_mail_campaign(this.campaignId())),
    });
  }

  cancel(): void {
    askConfirmation(this.confirmationService, {
      header: "Annuler l'envoi",
      message: 'Les emails pas encore partis ne seront pas envoyés. Ceux déjà envoyés le restent.',
      danger: true,
      acceptLabel: "Annuler l'envoi",
      rejectLabel: 'Continuer',
      accept: () => this.run(this.client.cancel_mail_campaign(this.campaignId())),
    });
  }

  private campaignId(): number {
    return Number(this.id());
  }

  private run(request: Observable<MailCampaignResponse>): void {
    this.busy.set(true);
    request.subscribe({
      next: () => {
        this.busy.set(false);
        this.load();
      },
      error: (error) => {
        this.busy.set(false);
        this.messages.error(error);
      },
    });
  }

  /** `quiet`: the page refreshes itself, the user did not ask for it. */
  load(quiet = false): void {
    clearTimeout(this.timer);
    this.state.run(
      this.client.get_mail_campaign(this.campaignId()),
      (campaign) => {
        this.campaign.set(campaign);
        if (isCampaignActive(campaign.status)) {
          this.timer = setTimeout(() => this.load(true), REFRESH_MS);
        }
      },
      { quiet },
    );
  }
}
