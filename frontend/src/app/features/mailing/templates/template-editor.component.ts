import {
  Component,
  computed,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  input,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { TextareaModule } from 'primeng/textarea';
import { catchError, debounceTime, distinctUntilChanged, of, switchMap } from 'rxjs';

import {
  MailPreviewRequest,
  MailPreviewResponse,
  MailTemplateRequest,
  MailTemplatesClient,
} from '../../../core/api/api-client';
import { CurrentOccurrenceStore } from '../../../core/current-occurrence.store';
import { HasUnsavedChanges } from '../../../core/guards/unsaved-changes.guard';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { MailSelectionStore } from '../mail-selection.store';
import { MJML_BLOCKS, STARTER_TEMPLATES, StarterTemplate } from './starter-templates';
import { TemplatePreviewComponent } from './template-preview.component';
import { VariableChipsComponent } from './variable-chips.component';

const PREVIEW_DELAY_MS = 400;
const STARTER_BODY = STARTER_TEMPLATES[0].body;

interface Draft {
  name: string;
  subject: string;
  body: string;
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
    MessageModule,
    TextareaModule,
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
          <div class="flex align-items-center gap-2">
            @if (dirty()) {
              <span class="text-sm text-color-secondary">Modifications non enregistrées</span>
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
          <div class="col-12 md:col-4 flex flex-column gap-1">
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
          <div class="col-12 md:col-8 flex flex-column gap-1">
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
        </div>

        <div class="flex flex-column gap-1">
          <span class="text-sm text-color-secondary">
            Variables : un clic l'insère dans
            <span class="font-semibold text-color">{{
              target() === 'subject' ? "l'objet" : 'le contenu'
            }}</span>
            (le dernier champ utilisé).
          </span>
          <app-variable-chips (insert)="insert($event)" />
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
            <span class="text-sm font-semibold">Contenu (MJML)</span>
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
              L'en-tête (logo) et le pied de page sont ajoutés à l'envoi. Conditions :
              <code>{{ conditionExample }}</code>.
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
export class TemplateEditorComponent implements OnInit, HasUnsavedChanges {
  private readonly client = inject(MailTemplatesClient);
  private readonly current = inject(CurrentOccurrenceStore);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);
  private readonly selectionStore = inject(MailSelectionStore);
  private readonly destroyRef = inject(DestroyRef);

  /** Route parameter: `new` or a template id. */
  readonly id = input.required<string>();
  /** Query parameter: `send` when opened while writing an email, to go back to it. */
  readonly from = input<string>();
  readonly back = computed(() =>
    this.from() === 'send'
      ? { label: 'Nouvel envoi', link: '/mailing/new', queryParams: {} }
      : { label: 'Modèles', link: '/admin', queryParams: { tab: 'emails' } },
  );
  readonly isNew = computed(() => this.id() === 'new');

  readonly starters = STARTER_TEMPLATES;
  readonly blocks = MJML_BLOCKS;
  readonly conditionExample = '{% if team %}…{% endif %}';
  readonly subjectExample = 'Ex. {{ event.name }} : ton équipe';

  readonly name = signal('');
  readonly subject = signal('');
  readonly body = signal(STARTER_BODY);
  readonly contactKey = signal<string | null>(null);
  private readonly saved = signal<Draft>({ name: '', subject: '', body: STARTER_BODY });

  readonly saving = signal(false);
  readonly saveErrors = signal<string[]>([]);
  readonly preview = signal<MailPreviewResponse | null>(null);

  private readonly bodyInput = viewChild.required<ElementRef<HTMLTextAreaElement>>('bodyInput');
  private readonly subjectInput = viewChild.required<ElementRef<HTMLInputElement>>('subjectInput');
  /** Where the variable buttons insert: the field used last. */
  readonly target = signal<'subject' | 'body'>('body');

  readonly dirty = computed(() => {
    const saved = this.saved();
    return (
      this.name() !== saved.name || this.subject() !== saved.subject || this.body() !== saved.body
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

  ngOnInit(): void {
    if (this.isNew()) return;
    this.client.get_mail_template(Number(this.id())).subscribe({
      next: (template) => {
        const draft = { name: template.name, subject: template.subject, body: template.body_mjml };
        this.apply(draft);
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

  /** Adds a complete section at the end, and selects it. */
  addBlock(code: string): void {
    const before = this.body().trimEnd();
    const start = before ? before.length + 2 : 0;
    this.body.set(before ? `${before}\n\n${code}` : code);
    this.target.set('body');
    requestAnimationFrame(() => {
      const field = this.bodyInput().nativeElement;
      field.focus();
      field.setSelectionRange(start, start + code.length);
      field.scrollTop = field.scrollHeight;
    });
  }

  /** Puts a variable where the cursor was in the field used last (or replaces its selection). */
  insert(snippet: string): void {
    const inSubject = this.target() === 'subject';
    const field = inSubject ? this.subjectInput().nativeElement : this.bodyInput().nativeElement;
    const value = inSubject ? this.subject() : this.body();
    const start = field.selectionStart ?? value.length;
    const end = field.selectionEnd ?? start;
    (inSubject ? this.subject : this.body).set(value.slice(0, start) + snippet + value.slice(end));
    requestAnimationFrame(() => {
      field.focus();
      field.setSelectionRange(start + snippet.length, start + snippet.length);
    });
  }

  save(): void {
    if (!this.canSave()) return;
    const request = new MailTemplateRequest({
      name: this.name().trim(),
      subject: this.subject(),
      body_mjml: this.body(),
    });
    this.saving.set(true);
    this.saveErrors.set([]);
    const call = this.isNew()
      ? this.client.create_mail_template(request)
      : this.client.update_mail_template(Number(this.id()), request);
    call.subscribe({
      next: (template) => {
        this.saving.set(false);
        this.apply({ name: template.name, subject: template.subject, body: template.body_mjml });
        this.messageService.add({ severity: 'success', summary: 'Modèle enregistré' });
        if (this.isNew()) {
          // Created while writing an email: it is the template of that email.
          if (this.from() === 'send') this.selectionStore.keepTemplate(template.id);
          this.router.navigate(['/mailing/templates', template.id], {
            replaceUrl: true,
            queryParamsHandling: 'preserve',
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
    this.saved.set(draft);
  }
}
