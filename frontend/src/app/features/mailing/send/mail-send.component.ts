import { Component, computed, DestroyRef, effect, inject, signal, untracked } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { MessageModule } from 'primeng/message';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';
import { StepperModule } from 'primeng/stepper';
import { catchError, debounceTime, of, switchMap } from 'rxjs';

import {
  AttendeesClient,
  CreateMailCampaignRequest,
  MailCampaignsClient,
  MailPreviewRequest,
  MailPreviewResponse,
  MailRecipientsSummaryRequest,
  MailRecipientsSummaryResponse,
  MailTemplateResponse,
  MailTemplatesClient,
  MailTemplateSummaryResponse,
  SendTestMailRequest,
  StaffFilter,
  TeamResponse,
  TeamsClient,
} from '../../../core/api/api-client';
import { CurrentOccurrenceStore } from '../../../core/current-occurrence.store';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { MailSenderBadgeComponent } from '../mail-sender-badge.component';
import { newRequestId, plural } from '../mailing-model';
import { TemplatePreviewComponent } from '../templates/template-preview.component';
import { RecipientFilterFormComponent } from './recipient-filter-form.component';
import { RecipientsSummaryComponent } from './recipients-summary.component';
import { paidOptions, toRecipientFilter } from './send-model';

const enum Step {
  Template = 1,
  Recipients = 2,
  Summary = 3,
  Send = 4,
}

/** Template → who → check the list → preview, test and send, for the current occurrence. */
@Component({
  selector: 'app-mail-send',
  imports: [
    FormsModule,
    RouterLink,
    ButtonModule,
    MessageModule,
    ProgressSpinnerModule,
    SelectModule,
    StepperModule,
    MailSenderBadgeComponent,
    PageFrameComponent,
    RecipientFilterFormComponent,
    RecipientsSummaryComponent,
    TemplatePreviewComponent,
  ],
  template: `
    <app-page-frame title="Nouvel envoi" [wide]="true">
      <div class="flex flex-column gap-3">
        <div class="flex flex-wrap align-items-center justify-content-between gap-2">
          <p-button
            label="Mailing"
            icon="pi pi-arrow-left"
            severity="secondary"
            [text]="true"
            routerLink="/mailing"
          />
          @if (occurrence(); as occurrence) {
            <span class="font-semibold">{{ references.occurrenceLabel(occurrence.id) }}</span>
          }
        </div>

        @if (!occurrence()) {
          <div class="flex flex-column align-items-start gap-2">
            <p class="font-italic m-0">
              Choisissez l'édition dont les participants recevront l'email.
            </p>
            <p-button
              label="Choisir un évènement"
              icon="pi pi-calendar"
              (onClick)="current.openPicker()"
            />
          </div>
        } @else {
          <p-stepper [(value)]="step" [linear]="true">
            <p-step-list>
              <p-step [value]="1">Modèle</p-step>
              <p-step [value]="2" [disabled]="!template()">Destinataires</p-step>
              <p-step [value]="3" [disabled]="!template()">Vérification</p-step>
              <p-step [value]="4" [disabled]="!canSend()">Envoi</p-step>
            </p-step-list>
            <p-step-panels>
              <p-step-panel [value]="1">
                <ng-template #content>
                  <div class="flex flex-column gap-3">
                    @if (!templates().length && !templatesLoading()) {
                      <p class="m-0">
                        Aucun modèle.
                        <a routerLink="/mailing/templates/new">Créer un modèle</a>
                      </p>
                    }
                    <p-select
                      [options]="templates()"
                      [ngModel]="templateId()"
                      (ngModelChange)="templateId.set($event)"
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
                        <a [routerLink]="['/mailing/templates', template.id]">Modifier le modèle</a>
                      </div>
                    }
                    <div class="flex justify-content-end">
                      <p-button
                        label="Suivant"
                        icon="pi pi-arrow-right"
                        iconPos="right"
                        [disabled]="!template()"
                        (onClick)="step.set(2)"
                      />
                    </div>
                  </div>
                </ng-template>
              </p-step-panel>

              <p-step-panel [value]="2">
                <ng-template #content>
                  <div class="flex flex-column gap-3">
                    <app-recipient-filter-form
                      [teams]="teams()"
                      [options]="options()"
                      [(teamIds)]="teamIds"
                      [(staff)]="staff"
                      [(optionTitles)]="optionTitles"
                    />
                    <div class="flex justify-content-between">
                      <p-button
                        label="Retour"
                        icon="pi pi-arrow-left"
                        severity="secondary"
                        (onClick)="step.set(1)"
                      />
                      <p-button
                        label="Voir les destinataires"
                        icon="pi pi-arrow-right"
                        iconPos="right"
                        (onClick)="step.set(3)"
                      />
                    </div>
                  </div>
                </ng-template>
              </p-step-panel>

              <p-step-panel [value]="3">
                <ng-template #content>
                  <div class="flex flex-column gap-3">
                    @if (summaryLoading()) {
                      <p-progress-spinner />
                    } @else if (summaryError()) {
                      <p-message severity="error" [text]="summaryError()!" />
                    } @else if (summary(); as summary) {
                      <app-recipients-summary [summary]="summary" />
                    }
                    <div class="flex justify-content-between">
                      <p-button
                        label="Retour"
                        icon="pi pi-arrow-left"
                        severity="secondary"
                        (onClick)="step.set(2)"
                      />
                      <p-button
                        label="Suivant"
                        icon="pi pi-arrow-right"
                        iconPos="right"
                        [disabled]="!canSend()"
                        (onClick)="step.set(4)"
                      />
                    </div>
                  </div>
                </ng-template>
              </p-step-panel>

              <p-step-panel [value]="4">
                <ng-template #content>
                  <div class="flex flex-column gap-3">
                    <app-template-preview
                      [preview]="preview()"
                      [occurrencePicker]="false"
                      [(attendeeId)]="previewAttendeeId"
                    />
                    <div class="flex flex-wrap justify-content-between gap-2">
                      <p-button
                        label="Retour"
                        icon="pi pi-arrow-left"
                        severity="secondary"
                        (onClick)="step.set(3)"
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
  private readonly teamsClient = inject(TeamsClient);
  private readonly attendeesClient = inject(AttendeesClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  /** One per opened form: a double click or a retried request creates a single campaign. */
  private readonly requestId = newRequestId();

  readonly occurrence = this.current.occurrence;
  readonly step = signal<number>(Step.Template);

  readonly templates = signal<MailTemplateSummaryResponse[]>([]);
  readonly templatesLoading = signal(false);
  readonly templateId = signal<number | null>(null);
  readonly template = signal<MailTemplateResponse | null>(null);

  readonly teams = signal<TeamResponse[]>([]);
  readonly options = signal<string[]>([]);
  readonly teamIds = signal<number[]>([]);
  readonly staff = signal<StaffFilter>(StaffFilter.All);
  readonly optionTitles = signal<string[]>([]);

  readonly summary = signal<MailRecipientsSummaryResponse | null>(null);
  readonly summaryLoading = signal(false);
  readonly summaryError = signal<string | null>(null);

  readonly previewAttendeeId = signal<string | null>(null);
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
  readonly recipientsLabel = computed(() =>
    plural(this.summary()?.recipient_count ?? 0, 'personne'),
  );

  /** On the summary or after it: the list must be known (and stay current). */
  private readonly pastFilters = computed(() => this.step() >= Step.Summary);

  private readonly filter = computed(() => {
    const occurrence = this.occurrence();
    if (!occurrence) return null;
    return toRecipientFilter(occurrence.id, {
      teamIds: this.teamIds(),
      staff: this.staff(),
      optionTitles: this.optionTitles(),
    });
  });

  constructor() {
    this.references.load();
    this.loadTemplates();

    // Another occurrence: its teams and options, and nothing chosen for the previous one.
    effect(() => {
      const occurrence = this.occurrence();
      untracked(() => {
        this.teams.set([]);
        this.options.set([]);
        this.teamIds.set([]);
        this.optionTitles.set([]);
        this.previewAttendeeId.set(null);
        if (this.step() > Step.Recipients) this.step.set(Step.Recipients);
      });
      if (!occurrence) return;
      this.teamsClient.get_teams(occurrence.id).subscribe((teams) => this.teams.set(teams));
      this.attendeesClient
        .get_attendees(occurrence.id)
        .subscribe((attendees) => this.options.set(paidOptions(attendees)));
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
      const onSummary = this.pastFilters();
      untracked(() => {
        this.summary.set(null);
        this.summaryError.set(null);
      });
      if (!filter || !template || !onSummary) return;
      untracked(() => this.loadSummary(filter, template.id));
    });

    this.watchPreview();
  }

  sendTest(): void {
    const template = this.template();
    const occurrence = this.occurrence();
    if (!template || !occurrence) return;
    this.testing.set(true);
    const request = new SendTestMailRequest({
      template_id: template.id,
      occurrence_id: occurrence.id,
      attendee_id: this.previewAttendeeId() ?? undefined,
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
        this.router.navigate(['/mailing/campaigns', campaign.id]);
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

  private loadTemplates(): void {
    this.templatesLoading.set(true);
    this.templatesClient.get_mail_templates().subscribe({
      next: (templates) => {
        this.templates.set(templates);
        this.templatesLoading.set(false);
        if (templates.length === 1) this.templateId.set(templates[0].id);
      },
      error: (error) => {
        this.templatesLoading.set(false);
        this.error(error);
      },
    });
  }

  private loadSummary(filter: ReturnType<typeof toRecipientFilter>, templateId: number): void {
    this.summaryLoading.set(true);
    this.summaryError.set(null);
    const request = new MailRecipientsSummaryRequest({
      recipient_filter: filter,
      template_id: templateId,
    });
    this.campaignsClient.get_mail_recipients_summary(request).subscribe({
      next: (summary) => {
        this.summary.set(summary);
        this.summaryLoading.set(false);
      },
      error: (error) => {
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
        body_html: template.body_html,
        occurrence_id: occurrence.id,
        attendee_id: this.previewAttendeeId() ?? undefined,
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
