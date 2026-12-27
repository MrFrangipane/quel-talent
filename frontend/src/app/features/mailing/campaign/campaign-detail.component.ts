import { DatePipe } from '@angular/common';
import { Component, computed, DestroyRef, inject, input, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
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
import { Observable } from 'rxjs';

import {
  CampaignStatus,
  DeliveryStatus,
  MailCampaignDetailResponse,
  MailCampaignResponse,
  MailCampaignsClient,
  MailDeliveryContentResponse,
  MailDeliveryResponse,
} from '../../../core/api/api-client';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { MailFrameComponent } from '../mail-frame.component';
import {
  CAMPAIGN_STATUS,
  DELIVERY_STATUS,
  fromApiDateTime,
  isCampaignActive,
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
    MailFrameComponent,
    PageFrameComponent,
  ],
  template: `
    <app-page-frame title="Envoi">
      <div class="flex flex-column gap-3">
        <div class="flex flex-wrap align-items-center justify-content-between gap-2">
          <p-button
            label="Mailing"
            icon="pi pi-arrow-left"
            severity="secondary"
            [text]="true"
            routerLink="/mailing"
          />
          @if (campaign(); as campaign) {
            <div class="flex flex-wrap gap-2">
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
            </div>
            <span class="text-sm text-color-secondary">
              {{ references.occurrenceLabel(campaign.occurrence_id) }} · le
              {{ createdAt() | date: 'dd/MM/yyyy à HH:mm' }} par {{ campaign.created_by_email }}
            </span>
            <span class="text-sm">
              <span class="text-color-secondary">Objet :</span> {{ campaign.subject_source }}
            </span>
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
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly destroyRef = inject(DestroyRef);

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
  readonly loading = signal(false);
  readonly busy = signal(false);
  readonly deliveryFilter = signal<DeliveryFilter>('all');
  readonly search = signal('');
  readonly openingId = signal<number | null>(null);
  readonly openedDelivery = signal<MailDeliveryContentResponse | null>(null);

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

  ngOnInit(): void {
    this.references.load();
    this.destroyRef.onDestroy(() => {
      this.destroyed = true;
      clearTimeout(this.timer);
    });
    this.loading.set(true);
    this.load();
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
