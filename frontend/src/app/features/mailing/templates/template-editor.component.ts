import {
  Component,
  computed,
  DestroyRef,
  effect,
  ElementRef,
  HostListener,
  inject,
  input,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';
import { TextareaModule } from 'primeng/textarea';
import { TooltipModule } from 'primeng/tooltip';
import { catchError, debounceTime, distinctUntilChanged, of, switchMap } from 'rxjs';

import {
  ContentScope,
  MailPreviewRequest,
  MailPreviewResponse,
  MailTemplateRequest,
  MailTemplateResponse,
  MailTemplatesClient,
  MediaFileResponse,
  Permission,
} from '../../../core/api/api-client';
import { AuthService } from '../../../core/auth/auth.service';
import { CurrentOccurrenceStore } from '../../../core/current-occurrence.store';
import { HasUnsavedChanges } from '../../../core/guards/unsaved-changes.guard';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { MediaLibraryDialogComponent } from '../../media/media-library-dialog.component';
import {
  appendSection,
  mediaBlock,
  MJML_BLOCKS,
  STARTER_TEMPLATES,
  StarterTemplate,
} from './starter-templates';
import { TemplatePreviewComponent } from './template-preview.component';
import { VariableChipsComponent } from './variable-chips.component';

const PREVIEW_DELAY_MS = 400;
const STARTER_BODY = STARTER_TEMPLATES[0].body;

function toDraft(template: MailTemplateResponse): Draft {
  return {
    name: template.name,
    subject: template.subject,
    body: template.body_mjml,
    previewScope: template.preview_scope ?? null,
  };
}

interface Draft {
  name: string;
  subject: string;
  body: string;
  previewScope: ContentScope | null;
}

/**
 * MJML on the left, the email as an attendee will receive it on the right. The server renders the
 * preview (the same code as sending), a moment after the last keystroke.
 */
@Component({
  selector: 'app-template-editor',
  imports: [
    FormsModule,
    RouterLink,
    ButtonModule,
    InputTextModule,
    MediaLibraryDialogComponent,
    MessageModule,
    SelectModule,
    TextareaModule,
    TooltipModule,
    PageFrameComponent,
    TemplatePreviewComponent,
    VariableChipsComponent,
  ],
  template: `
    <app-page-frame [title]="isNew() ? 'Nouveau modèle' : 'Modifier le modèle'" [wide]="true">
      <div class="flex flex-column gap-3">
        <div class="flex flex-wrap align-items-center justify-content-between gap-2">
          <p-button
            [label]="back().label"
            icon="pi pi-arrow-left"
            severity="secondary"
            [text]="true"
            [routerLink]="back().link"
            [queryParams]="back().queryParams"
          />
          <div class="flex flex-wrap align-items-center gap-2">
            @if (dirty()) {
              <span class="text-sm text-color-secondary">Modifications non enregistrées</span>
            }
            @if (!isNew()) {
              <p-button
                label="Dupliquer"
                icon="pi pi-clone"
                severity="secondary"
                [outlined]="true"
                routerLink="/mailing/templates/new"
                [queryParams]="{ copy: id() }"
              />
            }
            @if (canStartSend()) {
              <p-button
                label="Créer un envoi"
                styleClass="white-space-nowrap"
                icon="pi pi-send"
                severity="secondary"
                [outlined]="true"
                [disabled]="dirty() || saving()"
                (onClick)="startSend()"
              />
            }
            <p-button
              label="Enregistrer"
              icon="pi pi-save"
              [loading]="saving()"
              [disabled]="!canSave()"
              (onClick)="save()"
            />
          </div>
        </div>

        <div class="grid">
          <div class="col-12 md:col-3 flex flex-column gap-1">
            <label for="template-name" class="text-sm font-semibold">Nom</label>
            <input
              pInputText
              id="template-name"
              [ngModel]="name()"
              (ngModelChange)="name.set($event)"
              maxlength="255"
              placeholder="Ex. Équipes 2026"
            />
          </div>
          <div class="col-12 md:col-6 flex flex-column gap-1">
            <label for="template-subject" class="text-sm font-semibold">Objet</label>
            <input
              pInputText
              id="template-subject"
              #subjectInput
              [ngModel]="subject()"
              (focus)="target.set('subject')"
              (ngModelChange)="subject.set($event)"
              maxlength="500"
              [placeholder]="subjectExample"
            />
          </div>
          <div class="col-12 md:col-3 flex flex-column gap-1">
            <label for="template-scope" class="text-sm font-semibold">Aperçu des fiches</label>
            <p-select
              inputId="template-scope"
              [options]="scopes"
              optionLabel="label"
              optionValue="value"
              [ngModel]="previewScope()"
              (ngModelChange)="previewScope.set($event)"
              pTooltip="L'email montré dans Contenu à qui remplit une fiche. Un seul modèle par type de fiche."
              tooltipPosition="bottom"
              appendTo="body"
              fluid
            />
          </div>
        </div>

        <div class="flex flex-column gap-1">
          <span class="text-sm text-color-secondary">
            Variables : un clic l'insère dans
            <span class="font-semibold text-color">{{ targetLabel() }}</span>
            (le dernier champ utilisé).
          </span>
          <app-variable-chips [occurrenceId]="occurrence()?.id" (insert)="insert($event)" />
        </div>

        @if (isNew()) {
          <div class="flex flex-wrap align-items-center gap-2">
            <span class="text-sm text-color-secondary">Partir de :</span>
            @for (starter of starters; track starter.label) {
              <p-button
                [label]="starter.label"
                size="small"
                severity="secondary"
                [outlined]="true"
                (onClick)="startFrom(starter)"
              />
            }
          </div>
        }

        @if (saveErrors().length) {
          <p-message severity="error" styleClass="w-full">
            <ul class="m-0 pl-3">
              @for (error of saveErrors(); track $index) {
                <li class="white-space-pre-wrap">{{ error }}</li>
              }
            </ul>
          </p-message>
        }

        <div class="grid">
          <div class="col-12 lg:col-6 flex flex-column gap-2">
            <span class="text-sm font-semibold">Email (MJML)</span>
            <div class="flex flex-wrap align-items-center gap-1">
              <span class="text-sm text-color-secondary mr-1">Ajouter à la fin :</span>
              @for (block of blocks; track block.label) {
                <p-button
                  [label]="block.label"
                  [icon]="block.icon"
                  size="small"
                  severity="secondary"
                  [outlined]="true"
                  styleClass="py-1 px-2 text-xs"
                  (onClick)="addBlock(block.code)"
                />
              }
              @if (occurrence(); as occurrence) {
                <p-button
                  label="Médiathèque"
                  icon="pi pi-images"
                  size="small"
                  severity="secondary"
                  [outlined]="true"
                  styleClass="py-1 px-2 text-xs"
                  (onClick)="libraryVisible.set(true)"
                />
                <app-media-library-dialog
                  mode="any"
                  [occurrenceId]="occurrence.id"
                  [(visible)]="libraryVisible"
                  (picked)="addMedia($event)"
                />
              }
            </div>
            <textarea
              #bodyInput
              (focus)="target.set('body')"
              pTextarea
              [ngModel]="body()"
              (ngModelChange)="body.set($event)"
              spellcheck="false"
              class="w-full font-mono text-sm body-input"
              aria-label="Contenu MJML de l'email"
            ></textarea>
            @if (preview()?.errors?.length) {
              <p-message severity="error" styleClass="w-full">
                <ul class="m-0 pl-3">
                  @for (error of preview()!.errors; track $index) {
                    <li class="white-space-pre-wrap">{{ error }}</li>
                  }
                </ul>
              </p-message>
            }
            <span class="text-xs text-color-secondary">
              La police et les couleurs par défaut (Configuration › Emails), celles de l'édition et
              le pied de page de désinscription sont ajoutés automatiquement. Valeur de remplacement
              :
              <code>{{ fallbackExample }}</code>, condition : <code>{{ conditionExample }}</code>,
              noir ou blanc lisible sur une couleur : <code>{{ readableExample }}</code>.
              <a href="https://documentation.mjml.io/#components" target="_blank" rel="noopener"
                >Toutes les balises MJML</a
              >
            </span>
          </div>
          <div class="col-12 lg:col-6 flex flex-column gap-2">
            <span class="text-sm font-semibold">Aperçu</span>
            <app-template-preview
              [preview]="preview()"
              [showErrors]="false"
              [(contactKey)]="contactKey"
            />
          </div>
        </div>
      </div>
    </app-page-frame>
  `,
  styles: `
    .body-input {
      height: 36rem;
      resize: vertical;
      tab-size: 2;
    }
  `,
})
export class TemplateEditorComponent implements HasUnsavedChanges {
  private readonly client = inject(MailTemplatesClient);
  private readonly authService = inject(AuthService);
  private readonly current = inject(CurrentOccurrenceStore);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  /** Route parameter: `new` or a template id. */
  readonly id = input.required<string>();
  /** Query parameter: `send` when opened while writing an email, to go back to it. */
  readonly from = input<string>();
  /** Query parameter: the template a new one starts from. */
  readonly copy = input<string>();
  readonly back = computed(() =>
    this.from() === 'send'
      ? { label: 'Nouvel envoi', link: '/mailing/new', queryParams: { template: this.savedId() } }
      : { label: 'Modèles', link: '/admin', queryParams: { tab: 'emails' } },
  );
  readonly isNew = computed(() => this.id() === 'new');
  /** Undefined until a new template is saved. */
  private readonly savedId = computed(() => (this.isNew() ? undefined : this.id()));

  /** Recipients are chosen in the invite list. An email already being written has its way back. */
  readonly canStartSend = computed(
    () =>
      !this.isNew() &&
      this.from() !== 'send' &&
      this.authService.can(Permission.Manage_invitees) &&
      this.saved().name !== '',
  );

  /** Its files are offered; the template itself belongs to no edition. */
  readonly occurrence = this.current.occurrence;
  readonly libraryVisible = signal(false);
  readonly starters = STARTER_TEMPLATES;
  readonly blocks = MJML_BLOCKS;
  readonly scopes = [
    { label: 'Aucun', value: null },
    { label: 'Fiches des équipes', value: ContentScope.Team },
    { label: "Fiche de l'édition", value: ContentScope.Edition },
  ];
  readonly conditionExample = '{% if team %}…{% endif %}';
  readonly fallbackExample = '{{ team.banner or edition.banner }}';
  readonly readableExample = '{{ team.color|readable }}';
  readonly subjectExample = 'Ex. {{ edition.name }} : ton équipe';

  readonly name = signal('');
  readonly subject = signal('');
  readonly body = signal(STARTER_BODY);
  readonly previewScope = signal<ContentScope | null>(null);
  readonly contactKey = signal<string | null>(null);
  private readonly saved = signal<Draft>({
    name: '',
    subject: '',
    body: STARTER_BODY,
    previewScope: null,
  });

  readonly saving = signal(false);
  /** What the page was filled with, to load it once. */
  private shown = '';
  readonly saveErrors = signal<string[]>([]);
  readonly preview = signal<MailPreviewResponse | null>(null);

  private readonly bodyInput = viewChild.required<ElementRef<HTMLTextAreaElement>>('bodyInput');
  private readonly subjectInput = viewChild.required<ElementRef<HTMLInputElement>>('subjectInput');
  /** Where the variable buttons insert: the field used last. */
  readonly target = signal<'subject' | 'body'>('body');
  readonly targetLabel = computed(() => (this.target() === 'subject' ? "l'objet" : "l'email"));

  readonly dirty = computed(() => {
    const saved = this.saved();
    return (
      this.name() !== saved.name ||
      this.subject() !== saved.subject ||
      this.body() !== saved.body ||
      this.previewScope() !== saved.previewScope
    );
  });
  readonly canSave = computed(
    () => this.name().trim() !== '' && this.subject().trim() !== '' && !this.saving(),
  );

  private readonly previewRequest = computed(() => {
    const occurrence = this.current.occurrence();
    if (!occurrence) return null;
    return new MailPreviewRequest({
      subject: this.subject(),
      body_mjml: this.body(),
      occurrence_id: occurrence.id,
      contact_key: this.contactKey() ?? undefined,
    });
  });

  constructor() {
    // Duplicating or saving a new template changes the address, not the page: it stays loaded.
    effect(() => {
      const id = this.isNew() ? this.copy() : this.id();
      const asCopy = this.isNew();
      const key = `${asCopy ? 'copy' : 'edit'}:${id}`;
      if (!id || key === this.shown) return;
      this.shown = key;
      untracked(() => this.load(id, asCopy));
    });
    toObservable(this.previewRequest)
      .pipe(
        debounceTime(PREVIEW_DELAY_MS),
        distinctUntilChanged((a, b) => JSON.stringify(a) === JSON.stringify(b)),
        switchMap((request) =>
          request
            ? this.client.preview_mail_template(request).pipe(
                catchError((error) => {
                  this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
                  return of(null);
                }),
              )
            : of(null),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((preview) => this.preview.set(preview));
  }

  /** Fills the page with a template, or with a copy of it for a new one. */
  private load(id: string, asCopy: boolean): void {
    this.client.get_mail_template(Number(id)).subscribe({
      next: (template) => {
        const draft = toDraft(template);
        this.apply(draft);
        if (!asCopy) return;
        // A copy has its own name, and the original stays the one shown in Contenu.
        this.saved.set({ name: '', subject: '', body: STARTER_BODY, previewScope: null });
        this.name.set(`${draft.name.slice(0, 247)} (copie)`);
        this.previewScope.set(null);
      },
      error: (error) => {
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
        this.router.navigate(['/admin'], { queryParams: { tab: 'emails' } });
      },
    });
  }

  hasUnsavedChanges(): boolean {
    return this.dirty();
  }

  @HostListener('window:beforeunload', ['$event'])
  warnBeforeClosing(event: BeforeUnloadEvent): void {
    if (this.dirty()) event.preventDefault();
  }

  /** Replaces the content; asks first when it was changed. */
  startFrom(starter: StarterTemplate): void {
    const replace = () => {
      this.body.set(starter.body);
      this.saved.update((saved) => ({ ...saved, body: starter.body }));
    };
    if (this.body() === this.saved().body) return replace();
    this.confirmationService.confirm({
      header: 'Remplacer le contenu',
      message: `Remplacer ce que vous avez écrit par « ${starter.label} » ?`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Remplacer',
      rejectLabel: 'Annuler',
      accept: replace,
    });
  }

  /** Adds a complete section at the end of the email, and selects it. */
  addBlock(code: string): void {
    const { email, start } = appendSection(this.body(), code);
    this.body.set(email);
    this.target.set('body');
    requestAnimationFrame(() => {
      const field = this.bodyInput().nativeElement;
      field.focus();
      field.setSelectionRange(start, start + code.length);
      field.scrollTop = field.scrollHeight;
    });
  }

  addMedia(file: MediaFileResponse): void {
    this.addBlock(mediaBlock(file));
  }

  /** Puts a variable where the cursor was in the field used last (or replaces its selection). */
  insert(snippet: string): void {
    const target = this.target();
    const field = (target === 'subject' ? this.subjectInput() : this.bodyInput()).nativeElement;
    const value = field.value;
    const start = field.selectionStart ?? value.length;
    const end = field.selectionEnd ?? start;
    const changed = value.slice(0, start) + snippet + value.slice(end);
    if (target === 'subject') this.subject.set(changed);
    else this.body.set(changed);
    requestAnimationFrame(() => {
      field.focus();
      field.setSelectionRange(start + snippet.length, start + snippet.length);
    });
  }

  /** Opens the invite list to choose who gets this template, as it is saved. */
  startSend(): void {
    this.router.navigate(['/event-dashboard'], {
      queryParams: {
        occurrence_id: this.occurrence()?.id,
        dashboard_widget: 'people',
        template: this.id(),
      },
    });
  }

  save(): void {
    if (!this.canSave()) return;
    const request = new MailTemplateRequest({
      name: this.name().trim(),
      subject: this.subject(),
      body_mjml: this.body(),
      preview_scope: this.previewScope() ?? undefined,
    });
    this.saving.set(true);
    this.saveErrors.set([]);
    const call = this.isNew()
      ? this.client.create_mail_template(request)
      : this.client.update_mail_template(Number(this.id()), request);
    call.subscribe({
      next: (template) => {
        this.saving.set(false);
        this.apply(toDraft(template));
        this.messageService.add({ severity: 'success', summary: 'Modèle enregistré' });
        if (this.isNew()) {
          this.shown = `edit:${template.id}`;
          this.router.navigate(['/mailing/templates', template.id], {
            replaceUrl: true,
            queryParams: { from: this.from() },
          });
        }
      },
      error: (error) => {
        this.saving.set(false);
        this.saveErrors.set(apiErrorMessage(error).split('\n'));
      },
    });
  }

  private apply(draft: Draft): void {
    this.name.set(draft.name);
    this.subject.set(draft.subject);
    this.body.set(draft.body);
    this.previewScope.set(draft.previewScope);
    this.saved.set(draft);
  }
}
