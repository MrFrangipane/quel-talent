import {
  Component,
  computed,
  DestroyRef,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { MessageModule } from 'primeng/message';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';
import { StepperModule } from 'primeng/stepper';
import { catchError, debounceTime, of, switchMap } from 'rxjs';

import {
  CreateMailCampaignRequest,
  InviteeIdsRequest,
  InviteesClient,
  MailCampaignsClient,
  MailPreviewRequest,
  MailPreviewResponse,
  MailRecipientsSummaryRequest,
  MailRecipientsSummaryResponse,
  MailTemplateResponse,
  MailTemplatesClient,
  MailTemplateSummaryResponse,
  RecipientFilterDto,
  SendTestMailRequest,
} from '../../../core/api/api-client';
import { CurrentOccurrenceStore } from '../../../core/current-occurrence.store';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { MailSenderBadgeComponent } from '../mail-sender-badge.component';
import { newRequestId, plural } from '../mailing-model';
import { TemplatePreviewComponent } from '../templates/template-preview.component';
import { RecipientsSummaryComponent } from './recipients-summary.component';
import { MailSelection, MailSelectionStore } from '../mail-selection.store';

const enum Step {
  Template = 1,
  Send = 2,
}

/** For people chosen in the invite list: template and recipients check → preview, test and send. */
@Component({
  selector: 'app-mail-send',
  imports: [
    FormsModule,
    RouterLink,
    ButtonModule,
    CheckboxModule,
    MessageModule,
    ProgressSpinnerModule,
    SelectModule,
    StepperModule,
    MailSenderBadgeComponent,
    PageFrameComponent,
    RecipientsSummaryComponent,
    TemplatePreviewComponent,
  ],
  template: `
    <app-page-frame title="Nouvel envoi" [wide]="true">
      <div class="flex flex-column gap-3">
        <div class="flex flex-wrap align-items-center justify-content-between gap-2">
          <p-button
            label="Personnes"
            icon="pi pi-arrow-left"
            severity="secondary"
            [text]="true"
            routerLink="/event-dashboard"
            [queryParams]="inviteesParams()"
          />
          @if (occurrence(); as occurrence) {
            <span class="font-semibold">{{ references.occurrenceLabel(occurrence.id) }}</span>
          }
        </div>

        @if (!occurrence()) {
          <div class="flex flex-column align-items-start gap-2">
            <p class="font-italic m-0">
              Choisissez l'édition dont les invités ou les participants recevront l'email.
            </p>
            <p-button
              label="Choisir un évènement"
              icon="pi pi-calendar"
              (onClick)="current.openPicker()"
            />
          </div>
        } @else if (!selection()) {
          <div class="flex flex-column align-items-start gap-2">
            <p class="m-0">
              Les destinataires se choisissent dans Personnes : filtrez la liste ou cochez des
              personnes, puis « Écrire ».
            </p>
            <p-button
              label="Choisir dans Personnes"
              icon="pi pi-users"
              routerLink="/event-dashboard"
              [queryParams]="inviteesParams()"
            />
          </div>
        } @else if (selection(); as selection) {
          <div class="flex flex-wrap align-items-center gap-2 text-sm">
            <span class="text-color-secondary">Destinataires :</span>
            <span class="font-semibold">{{ selection.description }}</span>
            <a routerLink="/event-dashboard" [queryParams]="inviteesParams()">Changer</a>
          </div>
          <p-stepper [(value)]="step" [linear]="true">
            <p-step-list>
              <p-step [value]="1">Modèle et destinataires</p-step>
              <p-step [value]="2" [disabled]="!canSend()">Envoi</p-step>
            </p-step-list>
            <p-step-panels>
              <p-step-panel [value]="1">
                <ng-template #content>
                  <div class="flex flex-column gap-3">
                    @if (!templates().length && !templatesLoading()) {
                      <p class="m-0">
                        Aucun modèle.
                        <a routerLink="/mailing/templates/new" [queryParams]="fromSend"
                          >Créer un modèle</a
                        >
                      </p>
                    }
                    <p-select
                      [options]="templates()"
                      [ngModel]="templateId()"
                      (ngModelChange)="chooseTemplate($event)"
                      optionLabel="name"
                      optionValue="id"
                      [filter]="templates().length > 8"
                      filterBy="name"
                      placeholder="Choisir un modèle"
                      [loading]="templatesLoading()"
                      appendTo="body"
                      styleClass="w-full md:w-30rem"
                    />
                    @if (template(); as template) {
                      <div class="text-sm">
                        <span class="text-color-secondary">Objet :</span> {{ template.subject }}
                        ·
                        <a
                          [routerLink]="['/mailing/templates', template.id]"
                          [queryParams]="fromSend"
                          >Modifier le modèle</a
                        >
                      </div>
                    }
                    @if (selection.offerableInviteeIds.length) {
                      <div class="flex align-items-center gap-2">
                        <p-checkbox
                          inputId="mark-offered"
                          [binary]="true"
                          [ngModel]="markOffered()"
                          (ngModelChange)="markOffered.set($event)"
                        />
                        <label for="mark-offered">{{ markOfferedLabel() }}</label>
                      </div>
                    }
                    <div class="flex flex-column gap-2" [class.opacity-60]="summaryLoading()">
                      @if (summaryError()) {
                        <p-message severity="error" [text]="summaryError()!" />
                      } @else if (summary(); as summary) {
                        <app-recipients-summary [summary]="summary" />
                      } @else if (summaryLoading()) {
                        <p-progress-spinner styleClass="w-2rem h-2rem" />
                      }
                    </div>
                    <div class="flex justify-content-end">
                      <p-button
                        label="Suivant"
                        icon="pi pi-arrow-right"
                        iconPos="right"
                        [disabled]="!canSend()"
                        (onClick)="step.set(2)"
                      />
                    </div>
                  </div>
                </ng-template>
              </p-step-panel>

              <p-step-panel [value]="2">
                <ng-template #content>
                  <div class="flex flex-column gap-3">
                    <div class="font-semibold">{{ sendHeading() }}</div>
                    <app-template-preview
                      [preview]="preview()"
                      [occurrencePicker]="false"
                      [(contactKey)]="previewContactKey"
                    />
                    <div class="flex flex-wrap justify-content-between gap-2">
                      <p-button
                        label="Retour"
                        icon="pi pi-arrow-left"
                        severity="secondary"
                        (onClick)="step.set(1)"
                      />
                      <div class="flex flex-wrap align-items-center gap-2">
                        <app-mail-sender-badge class="mr-2" />
                        <p-button
                          label="M'envoyer un test"
                          icon="pi pi-envelope"
                          severity="secondary"
                          [outlined]="true"
                          [loading]="testing()"
                          (onClick)="sendTest()"
                        />
                        <p-button
                          [label]="'Envoyer à ' + recipientsLabel()"
                          icon="pi pi-send"
                          [loading]="creating()"
                          [disabled]="!canSend() || creating()"
                          (onClick)="confirmSend()"
                        />
                      </div>
                    </div>
                  </div>
                </ng-template>
              </p-step-panel>
            </p-step-panels>
          </p-stepper>
        }
      </div>
    </app-page-frame>
  `,
})
export class MailSendComponent {
  readonly current = inject(CurrentOccurrenceStore);
  readonly references = inject(ReferenceDataStore);
  private readonly templatesClient = inject(MailTemplatesClient);
  private readonly campaignsClient = inject(MailCampaignsClient);
  private readonly inviteesClient = inject(InviteesClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly selectionStore = inject(MailSelectionStore);

  /** One per opened form: a double click or a retried request creates a single campaign. */
  private readonly requestId = newRequestId();

  readonly occurrence = this.current.occurrence;
  readonly step = signal<number>(Step.Template);

  readonly templates = signal<MailTemplateSummaryResponse[]>([]);
  readonly templatesLoading = signal(false);
  /** Query parameter: the id of the chosen template. */
  readonly templateParam = input<string>(undefined, { alias: 'template' });
  /** An unknown one (deleted since) is as none; the only one there is needs no choosing. */
  readonly templateId = computed(() => {
    const templates = this.templates();
    const chosen = templates.find(({ id }) => id === Number(this.templateParam()));
    return (chosen ?? (templates.length === 1 ? templates[0] : null))?.id ?? null;
  });
  readonly template = signal<MailTemplateResponse | null>(null);

  /** Who to email, chosen in the invite list (none: the page sends there first). */
  readonly selection = signal<MailSelection | null>(null);
  readonly markOffered = signal(false);
  /** Tells the template editor to come back here. */
  readonly fromSend = { from: 'send' };
  readonly inviteesParams = computed(() => ({
    occurrence_id: this.occurrence()?.id,
    dashboard_widget: 'people',
    template: this.templateId() ?? this.templateParam(),
  }));
  readonly markOfferedLabel = computed(() => {
    const count = this.selection()?.offerableInviteeIds.length ?? 0;
    return `Après l'envoi, noter « place proposée » pour ${count > 1 ? `les ${count} invités sans billet` : "l'invité sans billet"}`;
  });

  readonly summary = signal<MailRecipientsSummaryResponse | null>(null);
  readonly summaryLoading = signal(false);
  readonly summaryError = signal<string | null>(null);
  private summaryRequests = 0;

  readonly previewContactKey = signal<string | null>(null);
  readonly preview = signal<MailPreviewResponse | null>(null);
  readonly testing = signal(false);
  readonly creating = signal(false);

  readonly canSend = computed(() => {
    const summary = this.summary();
    return (
      !!summary &&
      !this.summaryLoading() &&
      summary.recipient_count > 0 &&
      summary.rendering_failures.length === 0
    );
  });
  readonly sendHeading = computed(() => {
    const template = this.template();
    return template ? `« ${template.name} » à ${this.recipientsLabel()}` : '';
  });
  readonly recipientsLabel = computed(() =>
    plural(this.summary()?.recipient_count ?? 0, 'personne'),
  );

  private readonly filter = computed(() => this.selection()?.filter ?? null);

  constructor() {
    this.references.load();
    this.loadTemplates();
    const startOccurrence = this.occurrence();
    const opened = startOccurrence && this.selectionStore.open(startOccurrence.id);
    if (opened) this.selection.set(opened);

    // Another occurrence: what was chosen for the previous one no longer applies.
    effect(() => {
      const occurrence = this.occurrence();
      untracked(() => {
        if (occurrence?.id !== this.selection()?.occurrenceId) this.selection.set(null);
        this.previewContactKey.set(null);
        this.step.set(Step.Template);
      });
    });

    effect(() => {
      const templateId = this.templateId();
      untracked(() => this.template.set(null));
      if (templateId === null) return;
      this.templatesClient.get_mail_template(templateId).subscribe({
        next: (template) => this.template.set(template),
        error: (error) => this.error(error),
      });
    });

    // The list is checked again whenever what it depends on changes while it is on screen.
    effect(() => {
      const filter = this.filter();
      const template = this.template();
      // The previous list stays on screen (dimmed) until the new one arrives.
      untracked(() => this.summaryError.set(null));
      if (!filter || !template) {
        untracked(() => this.summary.set(null));
        return;
      }
      untracked(() => this.loadSummary(filter, template.id));
    });

    // The preview starts on someone who will receive the email.
    effect(() => {
      const first = this.summary()?.recipients[0]?.contact_key;
      if (this.step() === Step.Send && first && untracked(() => !this.previewContactKey())) {
        untracked(() => this.previewContactKey.set(first));
      }
    });

    this.watchPreview();
  }

  /** Kept in the address: a reload or a detour finds it again. */
  chooseTemplate(template: number): void {
    this.router.navigate([], {
      queryParams: { template },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  sendTest(): void {
    const template = this.template();
    const occurrence = this.occurrence();
    if (!template || !occurrence) return;
    this.testing.set(true);
    const request = new SendTestMailRequest({
      template_id: template.id,
      occurrence_id: occurrence.id,
      contact_key: this.previewContactKey() ?? undefined,
    });
    this.campaignsClient.send_test_mail(request).subscribe({
      next: (result) => {
        this.testing.set(false);
        this.messageService.add({
          severity: 'success',
          summary: 'Test envoyé',
          detail: `À ${result.sent_to}`,
        });
      },
      error: (error) => {
        this.testing.set(false);
        this.error(error);
      },
    });
  }

  confirmSend(): void {
    const summary = this.summary();
    const template = this.template();
    if (!summary || !template || !this.canSend()) return;
    this.confirmationService.confirm({
      header: 'Envoyer la campagne',
      message: `Envoyer « ${template.name} » à ${this.recipientsLabel()} ? L'envoi ne peut pas être repris une fois les emails partis.`,
      icon: 'pi pi-send',
      acceptLabel: `Envoyer à ${this.recipientsLabel()}`,
      rejectLabel: 'Annuler',
      accept: () => this.send(summary.recipient_count, template.id),
    });
  }

  private send(expectedCount: number, templateId: number): void {
    const filter = this.filter();
    if (!filter || this.creating()) return;
    this.creating.set(true);
    const request = new CreateMailCampaignRequest({
      recipient_filter: filter,
      template_id: templateId,
      expected_recipient_count: expectedCount,
      client_request_id: this.requestId,
    });
    this.campaignsClient.create_mail_campaign(request).subscribe({
      next: (campaign) => {
        this.creating.set(false);
        this.selectionStore.clear();
        const offered = this.offeredInviteeIds();
        if (offered.length) this.recordOffers(campaign.id, offered);
        else this.router.navigate(['/mailing/campaigns', campaign.id]);
      },
      error: (error) => {
        this.creating.set(false);
        this.error(error);
        // The list changed since it was shown (409): show the new one.
        const filterNow = this.filter();
        if (filterNow) this.loadSummary(filterNow, templateId);
      },
    });
  }

  /** The selected invitees without a ticket who are among the recipients, when they are to be marked. */
  private offeredInviteeIds(): number[] {
    const selection = this.selection();
    if (!selection || !this.markOffered()) return [];
    const recipients = new Set(this.summary()?.recipients.map((r) => r.contact_key) ?? []);
    return selection.offerableInviteeIds.filter((id) => recipients.has(`invitee:${id}`));
  }

  /** The campaign exists: record the offers, and let the admin retry if that fails. */
  private recordOffers(campaignId: number, inviteeIds: number[]): void {
    const occurrence = this.occurrence();
    const open = () => this.router.navigate(['/mailing/campaigns', campaignId]);
    if (!occurrence) return void open();
    this.inviteesClient
      .mark_offered(occurrence.id, new InviteeIdsRequest({ invitee_ids: inviteeIds }))
      .subscribe({
        next: () => open(),
        error: (error) =>
          this.confirmationService.confirm({
            header: 'Place proposée non enregistrée',
            message: `L'envoi est parti, mais « place proposée » n'a pas pu être enregistré (${apiErrorMessage(error)}).`,
            icon: 'pi pi-exclamation-triangle',
            acceptLabel: 'Réessayer',
            rejectLabel: 'Ignorer',
            accept: () => this.recordOffers(campaignId, inviteeIds),
            reject: () => open(),
          }),
      });
  }

  private loadTemplates(): void {
    this.templatesLoading.set(true);
    this.templatesClient.get_mail_templates().subscribe({
      next: (templates) => {
        this.templates.set(templates);
        this.templatesLoading.set(false);
      },
      error: (error) => {
        this.templatesLoading.set(false);
        this.error(error);
      },
    });
  }

  private loadSummary(filter: RecipientFilterDto, templateId: number): void {
    // Filters change faster than answers come back: only the latest request counts.
    const requestNumber = ++this.summaryRequests;
    this.summaryLoading.set(true);
    this.summaryError.set(null);
    const request = new MailRecipientsSummaryRequest({
      recipient_filter: filter,
      template_id: templateId,
    });
    this.campaignsClient.get_mail_recipients_summary(request).subscribe({
      next: (summary) => {
        if (requestNumber !== this.summaryRequests) return;
        this.summary.set(summary);
        this.summaryLoading.set(false);
      },
      error: (error) => {
        if (requestNumber !== this.summaryRequests) return;
        this.summary.set(null);
        this.summaryLoading.set(false);
        this.summaryError.set(apiErrorMessage(error));
      },
    });
  }

  /** The saved template, rendered for the attendee picked in the preview. */
  private watchPreview(): void {
    const request = computed(() => {
      const template = this.template();
      const occurrence = this.occurrence();
      if (!template || !occurrence || this.step() !== Step.Send) return null;
      return new MailPreviewRequest({
        subject: template.subject,
        body_mjml: template.body_mjml,
        look: template.look,
        occurrence_id: occurrence.id,
        contact_key: this.previewContactKey() ?? undefined,
      });
    });
    toObservable(request)
      .pipe(
        debounceTime(50),
        switchMap((body) =>
          body
            ? this.templatesClient.preview_mail_template(body).pipe(
                catchError((error) => {
                  this.error(error);
                  return of(null);
                }),
              )
            : of(null),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((preview) => this.preview.set(preview));
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
