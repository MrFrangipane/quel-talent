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
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';
import { TextareaModule } from 'primeng/textarea';
import { TooltipModule } from 'primeng/tooltip';
import { catchError, debounceTime, distinctUntilChanged, of, switchMap, tap } from 'rxjs';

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
import { Messages } from '../../../core/messages.service';
import { AuthService } from '../../../core/auth/auth.service';
import { CurrentEditionStore } from '../../../core/current-edition.store';
import { HasUnsavedChanges } from '../../../core/guards/unsaved-changes.guard';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { askConfirmation } from '../../../core/utils/confirm';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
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
    LoadStateComponent,
    MediaLibraryDialogComponent,
    MessageModule,
    SelectModule,
    TextareaModule,
    TooltipModule,
    PageFrameComponent,
    TemplatePreviewComponent,
    VariableChipsComponent,
  ],
  templateUrl: './template-editor.component.html',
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
  private readonly current = inject(CurrentEditionStore);
  private readonly messages = inject(Messages);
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
  /** The template the page is filled with; no id for a blank one. */
  private readonly source = computed(() => ({
    id: this.isNew() ? this.copy() : this.id(),
    asCopy: this.isNew(),
  }));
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
  readonly edition = this.current.edition;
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

  readonly state = new LoadState();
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
    () =>
      this.state.loaded() &&
      this.name().trim() !== '' &&
      this.subject().trim() !== '' &&
      !this.saving(),
  );

  private readonly previewRequest = computed(() => {
    const edition = this.current.edition();
    if (!edition) return null;
    return new MailPreviewRequest({
      subject: this.subject(),
      body_mjml: this.body(),
      edition_id: edition.id,
      contact_key: this.contactKey() ?? undefined,
    });
  });

  private previewFailed = false;

  constructor() {
    // Duplicating or saving a new template changes the address, not the page: it stays loaded.
    effect(() => {
      const { id, asCopy } = this.source();
      const key = `${asCopy ? 'copy' : 'edit'}:${id}`;
      if (key === this.shown) return;
      this.shown = key;
      untracked(() => this.load());
    });
    toObservable(this.previewRequest)
      .pipe(
        debounceTime(PREVIEW_DELAY_MS),
        distinctUntilChanged((a, b) => JSON.stringify(a) === JSON.stringify(b)),
        switchMap((request) =>
          request
            ? this.client.preview_mail_template(request).pipe(
                tap(() => (this.previewFailed = false)),
                catchError((error) => {
                  // Asked again at every change: said once.
                  if (!this.previewFailed) this.messages.error(error);
                  this.previewFailed = true;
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
  load(): void {
    const { id, asCopy } = this.source();
    // A blank one has nothing to wait for.
    const request = id ? this.client.get_mail_template(Number(id)) : of(null);
    this.state.run(request, (template) => {
      if (!template) return;
      const draft = toDraft(template);
      this.apply(draft);
      if (!asCopy) return;
      // A copy has its own name, and the original stays the one shown in Contenu.
      this.saved.set({ name: '', subject: '', body: STARTER_BODY, previewScope: null });
      this.name.set(`${draft.name.slice(0, 247)} (copie)`);
      this.previewScope.set(null);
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
    askConfirmation(this.confirmationService, {
      header: 'Remplacer le contenu',
      message: `Remplacer ce que vous avez écrit par « ${starter.label} » ?`,
      danger: true,
      acceptLabel: 'Remplacer',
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
        edition_id: this.edition()?.id,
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
    this.messages.clear();
    this.saving.set(true);
    this.saveErrors.set([]);
    const call = this.isNew()
      ? this.client.create_mail_template(request)
      : this.client.update_mail_template(Number(this.id()), request);
    call.subscribe({
      next: (template) => {
        this.saving.set(false);
        this.apply(toDraft(template));
        this.messages.success('Modèle enregistré');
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
