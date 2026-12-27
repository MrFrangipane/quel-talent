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
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { IconFieldModule } from 'primeng/iconfield';
import { InputIconModule } from 'primeng/inputicon';
import { InputTextModule } from 'primeng/inputtext';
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
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { MailFrameComponent } from '../mail-frame.component';
import { RecipientsSummaryComponent } from '../send/recipients-summary.component';
import { describeAudience } from '../send/send-model';
import {
  CAMPAIGN_STATUS,
  DELIVERY_STATUS,
  fromApiDateTime,
  isCampaignActive,
  newRequestId,
  plural,
} from '../mailing-model';

const REFRESH_MS = 3000;

type DeliveryFilter = 'all' | 'failed' | 'pending';

/** Progress of one campaign: counts, who got it, why it failed; retry or cancel. */
@Component({
  selector: 'app-campaign-detail',
  imports: [
    DatePipe,
    FormsModule,
    RouterLink,
    BackClosesDialogDirective,
    ButtonModule,
    DialogModule,
    IconFieldModule,
    InputIconModule,
    InputTextModule,
    ProgressBarModule,
    SelectButtonModule,
    TableModule,
    TagModule,
    TooltipModule,
    MailFrameComponent,
    PageFrameComponent,
    RecipientsSummaryComponent,
  ],
  template: `
    <app-page-frame title="Envoi">
      <div class="flex flex-column gap-3">
        <div class="flex flex-wrap align-items-center justify-content-between gap-2">
          <p-button
            label="Envois"
            icon="pi pi-arrow-left"
            severity="secondary"
            [text]="true"
            routerLink="/event-dashboard"
            [queryParams]="backParams()"
          />
          @if (campaign(); as campaign) {
            <div class="flex flex-wrap gap-2">
              <!-- A hand-picked list has nobody new: a follow-up only makes sense for filters. -->
              @if (!isHandPicked()) {
                <p-button
                  label="Envoyer aux nouveaux"
                  icon="pi pi-user-plus"
                  severity="secondary"
                  [disabled]="!campaign.template_id"
                  [pTooltip]="followUpTooltip()"
                  tooltipPosition="bottom"
                  [loading]="followUpLoading()"
                  (onClick)="openFollowUp()"
                />
              }
              @if (campaign.counts.failed && campaign.status !== cancelled) {
                <p-button
                  label="Relancer les échecs"
                  icon="pi pi-refresh"
                  severity="secondary"
                  [loading]="busy()"
                  (onClick)="retry()"
                />
              }
              @if (active()) {
                <p-button
                  label="Annuler l'envoi"
                  icon="pi pi-times"
                  severity="danger"
                  [outlined]="true"
                  [loading]="busy()"
                  (onClick)="cancel()"
                />
              }
            </div>
          }
        </div>

        @if (campaign(); as campaign) {
          @let status = campaignStatus()!;
          <div class="flex flex-column gap-1">
            <div class="flex flex-wrap align-items-center gap-2">
              <span class="text-xl font-semibold">{{ campaign.template_name }}</span>
              <p-tag [value]="status.label" [severity]="status.severity" />
              @if (campaign.pass_number > 1) {
                <p-tag [value]="'Passage ' + campaign.pass_number" severity="secondary" />
              }
            </div>
            <span class="text-sm text-color-secondary">
              {{ references.occurrenceLabel(campaign.occurrence_id) }} · le
              {{ createdAt() | date: 'dd/MM/yyyy à HH:mm' }} par {{ campaign.created_by_email }}
            </span>
            <span class="text-sm">
              <span class="text-color-secondary">Destinataires :</span> {{ audience() }}
            </span>
            <span class="text-sm">
              <span class="text-color-secondary">Objet :</span> {{ campaign.subject_source }}
            </span>
            @if (campaign.pass_number > 1) {
              <a class="text-sm" [routerLink]="['/mailing/campaigns', campaign.series_id]">
                Voir le premier envoi de la série
              </a>
            }
          </div>

          <div class="flex flex-column gap-2">
            <p-progressbar [value]="progress()" [showValue]="false" style="height: 0.5rem" />
            <div class="flex flex-wrap gap-3 text-sm">
              <span
                >{{ plural(campaign.counts.sent, 'envoyé') }} sur {{ campaign.counts.total }}</span
              >
              @if (campaign.counts.queued + campaign.counts.sending) {
                <span class="text-color-secondary">
                  {{ campaign.counts.queued + campaign.counts.sending }} en attente
                </span>
              }
              @if (campaign.counts.failed) {
                <span class="text-red-500">{{ plural(campaign.counts.failed, 'échec') }}</span>
              }
              @if (campaign.counts.cancelled) {
                <span class="text-orange-500">{{
                  plural(campaign.counts.cancelled, 'annulé')
                }}</span>
              }
            </div>
          </div>

          <div class="flex flex-wrap align-items-center gap-2">
            <p-selectbutton
              [options]="filters"
              [ngModel]="deliveryFilter()"
              (ngModelChange)="deliveryFilter.set($event)"
              optionLabel="label"
              optionValue="value"
              [allowEmpty]="false"
              size="small"
            />
            <p-iconfield class="flex-1" style="min-width: 12rem">
              <p-inputicon styleClass="pi pi-search" />
              <input
                pInputText
                type="search"
                pSize="small"
                class="w-full"
                placeholder="Nom ou email"
                [ngModel]="search()"
                (ngModelChange)="search.set($event)"
              />
            </p-iconfield>
          </div>

          <p-table
            [value]="deliveries()"
            [paginator]="deliveries().length > 50"
            [rows]="50"
            [rowHover]="true"
            [scrollable]="true"
            styleClass="text-sm"
          >
            <ng-template #header>
              <tr>
                <th>Nom</th>
                <th>Email</th>
                <th>Statut</th>
                <th>Détail</th>
                <th></th>
              </tr>
            </ng-template>
            <ng-template #body let-delivery>
              @let deliveryStatus = deliveryStatusOf(delivery);
              <tr>
                <td>{{ delivery.full_name }}</td>
                <td>{{ delivery.email }}</td>
                <td>
                  <p-tag [value]="deliveryStatus.label" [severity]="deliveryStatus.severity" />
                </td>
                <td class="text-color-secondary">
                  @if (delivery.error) {
                    <span class="text-red-500 white-space-pre-wrap">{{ delivery.error }}</span>
                  } @else if (delivery.sent_at) {
                    {{ sentAt(delivery) | date: 'dd/MM HH:mm:ss' }}
                  }
                  @if (delivery.attempts > 1) {
                    <span class="text-xs"> ({{ delivery.attempts }} essais)</span>
                  }
                </td>
                <td class="text-right">
                  <p-button
                    icon="pi pi-eye"
                    severity="secondary"
                    [text]="true"
                    [rounded]="true"
                    ariaLabel="Voir l'email"
                    [loading]="openingId() === delivery.id"
                    (onClick)="openDelivery(delivery)"
                  />
                </td>
              </tr>
            </ng-template>
            <ng-template #emptymessage>
              <tr>
                <td colspan="5" class="font-italic text-color-secondary">Aucun email.</td>
              </tr>
            </ng-template>
          </p-table>
        } @else if (loading()) {
          <p-progressbar mode="indeterminate" style="height: 0.25rem" />
        }
      </div>
    </app-page-frame>

    <p-dialog
      header="Envoyer aux nouveaux"
      [modal]="true"
      [visible]="!!followUp()"
      (visibleChange)="!$event && followUp.set(null)"
      appBackCloses
      styleClass="phone-fullscreen phone-fullscreen--lg"
      [focusOnShow]="false"
    >
      @if (followUp(); as summary) {
        <div class="flex flex-column gap-3">
          <span class="text-sm text-color-secondary">
            « {{ campaign()?.template_name }} » (version actuelle du modèle), avec les mêmes
            filtres, à qui ne l'a pas encore reçu : nouveaux invités, nouveaux billets, emails en
            échec ou annulés.
          </span>
          <app-recipients-summary [summary]="summary" />
          <div class="flex justify-content-end gap-2">
            <p-button
              label="Annuler"
              severity="secondary"
              [text]="true"
              (onClick)="followUp.set(null)"
            />
            <p-button
              [label]="'Envoyer à ' + plural(summary.recipient_count, 'personne')"
              icon="pi pi-send"
              [disabled]="!summary.recipient_count || summary.rendering_failures.length > 0"
              [loading]="followUpSending()"
              (onClick)="sendFollowUp(summary)"
            />
          </div>
        </div>
      }
    </p-dialog>

    <p-dialog
      [modal]="true"
      [visible]="!!openedDelivery()"
      (visibleChange)="!$event && openedDelivery.set(null)"
      [header]="openedDelivery()?.subject ?? ''"
      appBackCloses
      styleClass="phone-fullscreen phone-fullscreen--xl"
      [style]="{ width: '50rem' }"
      [focusOnShow]="false"
    >
      @if (openedDelivery(); as delivery) {
        <div class="flex flex-column gap-2">
          <span class="text-sm text-color-secondary">
            À {{ delivery.full_name }} &lt;{{ delivery.email }}&gt;
          </span>
          <app-mail-frame [html]="delivery.html" height="60vh" />
        </div>
      }
    </p-dialog>
  `,
})
export class CampaignDetailComponent implements OnInit {
  readonly references = inject(ReferenceDataStore);
  private readonly client = inject(MailCampaignsClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly messageService = inject(MessageService);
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
  private readonly occurrenceId = computed(() => this.campaign()?.occurrence_id ?? null);
  readonly isHandPicked = computed(() => !!this.campaign()?.recipient_filter.contact_keys?.length);
  readonly audience = computed(() => {
    const campaign = this.campaign();
    return campaign ? describeAudience(campaign.recipient_filter, this.teamNames()) : '';
  });
  readonly loading = signal(false);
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
    occurrence_id: this.campaign()?.occurrence_id ?? null,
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
  private destroyed = false;

  constructor() {
    // A new pass opens on this same page: follow the route parameter.
    effect(() => {
      this.id();
      untracked(() => {
        this.campaign.set(null);
        this.loading.set(true);
        this.load();
      });
    });
    // Team names of the campaign's edition (fetched again only if the edition changes).
    effect(() => {
      const occurrenceId = this.occurrenceId();
      untracked(() => this.teamNames.set(new Map()));
      if (occurrenceId === null) return;
      this.teamsClient.get_teams(occurrenceId).subscribe({
        next: (teams) => this.teamNames.set(new Map(teams.map((team) => [team.id, team.name]))),
        error: () => undefined, // Without names, teams show as "#id": not worth an error.
      });
    });
  }

  ngOnInit(): void {
    this.references.load();
    this.destroyRef.onDestroy(() => {
      this.destroyed = true;
      clearTimeout(this.timer);
    });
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
        this.error(error);
      },
    });
  }

  openFollowUp(): void {
    this.followUpLoading.set(true);
    this.client.get_mail_follow_up_summary(this.campaignId()).subscribe({
      next: (summary) => {
        this.followUpLoading.set(false);
        if (!summary.recipient_count && !summary.rendering_failures.length) {
          this.messageService.add({
            severity: 'info',
            summary: 'Personne de nouveau',
            detail: 'Tout le monde a déjà reçu cet envoi (ou va le recevoir).',
          });
          return;
        }
        this.followUpRequestId = newRequestId();
        this.followUp.set(summary);
      },
      error: (error) => {
        this.followUpLoading.set(false);
        this.error(error);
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
        this.error(error);
        // The list changed since it was shown (409): show the new one.
        this.followUp.set(null);
        this.openFollowUp();
      },
    });
  }

  retry(): void {
    const failed = this.campaign()?.counts.failed ?? 0;
    this.confirmationService.confirm({
      header: 'Relancer les échecs',
      message: `Renvoyer les ${plural(failed, 'email')} en échec ?`,
      icon: 'pi pi-refresh',
      acceptLabel: 'Relancer',
      rejectLabel: 'Annuler',
      accept: () => this.run(this.client.retry_mail_campaign(this.campaignId())),
    });
  }

  cancel(): void {
    this.confirmationService.confirm({
      header: "Annuler l'envoi",
      message: 'Les emails pas encore partis ne seront pas envoyés. Ceux déjà envoyés le restent.',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: "Annuler l'envoi",
      rejectLabel: 'Continuer',
      acceptButtonStyleClass: 'p-button-danger',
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
        this.error(error);
      },
    });
  }

  private load(): void {
    clearTimeout(this.timer);
    this.client.get_mail_campaign(this.campaignId()).subscribe({
      next: (campaign) => {
        this.loading.set(false);
        this.campaign.set(campaign);
        if (isCampaignActive(campaign.status) && !this.destroyed) {
          this.timer = setTimeout(() => this.load(), REFRESH_MS);
        }
      },
      error: (error) => {
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
