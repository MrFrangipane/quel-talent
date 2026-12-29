import {
  Component,
  computed,
  DestroyRef,
  effect,
  inject,
  input,
  model,
  output,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { catchError, debounceTime, EMPTY, Observable, of, switchMap } from 'rxjs';

import {
  ContentClient,
  ContentFieldResponse,
  ContentScope,
  EditionContentRequest,
  EditionContentResponse,
  FieldType,
  MailContentPreviewRequest,
  MailPreviewResponse,
  MailTemplatesClient,
  TeamRequest,
  TeamResponse,
  TeamsClient,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { MailFrameComponent } from '../mailing/mail-frame.component';
import { ColorFieldComponent } from './color-field.component';
import {
  contrast,
  CORE_COLORS,
  CORE_IMAGES,
  CoreKey,
  emptyLabels,
  isHexColor,
  MIN_TEXT_CONTRAST,
  Sheet,
  withHash,
} from './content-model';
import { ImageFieldComponent } from './image-field.component';
import { RichTextFieldComponent } from './rich-text-field.component';

type Core = Record<'name' | CoreKey, string>;

const EMPTY_CORE: Core = {
  name: '',
  color: '',
  secondary_color: '',
  background_color: '',
  text_color: '',
  banner_url: '',
  logo_url: '',
  description: '',
};
const PREVIEW_DELAY_MS = 400;

/** The sheet of a team or of the edition, with the email it gives on its side. */
@Component({
  selector: 'app-sheet-dialog',
  imports: [
    FormsModule,
    BackClosesDialogDirective,
    ButtonModule,
    ColorFieldComponent,
    DialogModule,
    ImageFieldComponent,
    InputTextModule,
    MailFrameComponent,
    MessageModule,
    RichTextFieldComponent,
  ],
  template: `
    <p-dialog
      [header]="isTeam() ? 'Équipe' : 'Édition'"
      [modal]="true"
      [draggable]="false"
      [visible]="!!sheet()"
      (visibleChange)="!$event && sheet.set(null)"
      appBackCloses
      [unsavedChanges]="dirty()"
      styleClass="phone-fullscreen"
      [style]="{ width: '72rem', maxWidth: '96vw' }"
      [focusOnShow]="false"
    >
      @if (sheet(); as opened) {
        <!-- A file dropped beside an image must not replace the page. -->
        <form
          class="grid"
          (ngSubmit)="save()"
          (dragover)="$event.preventDefault()"
          (drop)="$event.preventDefault()"
        >
          <div class="col-12 lg:col-7 flex flex-column gap-3">
            <div class="flex flex-column gap-1">
              <label for="sheet-name" class="text-sm font-semibold">Nom</label>
              <input
                pInputText
                id="sheet-name"
                name="name"
                maxlength="255"
                [ngModel]="core().name"
                (ngModelChange)="set('name', $event)"
              />
            </div>

            <div class="colors">
              @for (color of colors; track color.key) {
                <div class="flex flex-column gap-1">
                  <span class="text-sm font-semibold">{{ color.label }}</span>
                  <app-color-field
                    [label]="color.label"
                    [required]="isTeam() && color.key === 'color'"
                    [placeholder]="
                      !isTeam() && color.key !== 'secondary_color' ? 'Défaut' : 'Aucune'
                    "
                    [value]="core()[color.key]"
                    (valueChange)="set(color.key, $event)"
                  />
                </div>
              }
            </div>
            @if (hardToRead()) {
              <small class="text-orange-600">
                Ce texte sera difficile à lire sur ce fond : choisissez des couleurs plus
                contrastées.
              </small>
            }

            <div class="images">
              @for (image of images; track image.key) {
                <div class="flex flex-column gap-1">
                  <span class="text-sm font-semibold">{{ image.label }}</span>
                  <app-image-field
                    [label]="image.label"
                    [occurrenceId]="opened.content.occurrence_id"
                    [value]="core()[image.key]"
                    (valueChange)="set(image.key, $event)"
                    (uploadingChange)="uploads.set(uploads() + ($event ? 1 : -1))"
                  />
                </div>
              }
            </div>

            <div class="flex flex-column gap-1">
              <span class="text-sm font-semibold">Description</span>
              <app-rich-text-field
                label="Description"
                [value]="core().description"
                (valueChange)="set('description', $event)"
              />
            </div>

            @for (field of fields(); track field.key) {
              <div class="flex flex-column gap-1">
                <span class="text-sm font-semibold">{{ field.label }}</span>
                @switch (field.type) {
                  @case (types.Long_text) {
                    <app-rich-text-field
                      [label]="field.label"
                      [value]="values()[field.key] ?? ''"
                      (valueChange)="setValue(field.key, $event)"
                    />
                  }
                  @case (types.Image) {
                    <app-image-field
                      [label]="field.label"
                      [occurrenceId]="opened.content.occurrence_id"
                      [value]="values()[field.key] ?? ''"
                      (valueChange)="setValue(field.key, $event)"
                      (uploadingChange)="uploads.set(uploads() + ($event ? 1 : -1))"
                    />
                  }
                  @default {
                    <input
                      pInputText
                      [name]="'field-' + field.key"
                      [type]="field.type === types.Link ? 'url' : 'text'"
                      [placeholder]="field.type === types.Link ? 'https://…' : ''"
                      [maxlength]="field.type === types.Link ? 2000 : 500"
                      [attr.aria-label]="field.label"
                      [ngModel]="values()[field.key] ?? ''"
                      (ngModelChange)="setValue(field.key, $event)"
                    />
                  }
                }
              </div>
            }
          </div>

          <div class="col-12 lg:col-5 flex flex-column gap-2 preview">
            <span class="text-sm font-semibold">Aperçu dans un email</span>
            @if (preview(); as mail) {
              @if (mail.errors.length) {
                <p-message severity="warn" styleClass="w-full">
                  Le modèle qui sert d'aperçu ne peut pas être affiché. Votre fiche n'est pas en
                  cause : prévenez la personne qui gère les modèles.
                </p-message>
              } @else {
                <app-mail-frame [html]="mail.html" height="32rem" />
              }
            } @else {
              <span class="text-sm font-italic text-color-secondary">Chargement…</span>
            }
          </div>

          <div class="col-12 flex flex-column gap-2">
            @if (problem(); as problem) {
              <small class="text-red-500">{{ problem }}</small>
            } @else if (missing().length) {
              <small class="text-color-secondary">À compléter : {{ missing().join(', ') }}</small>
            }
            <div class="flex flex-wrap justify-content-between gap-2">
              @if (isTeam()) {
                <p-button
                  label="Supprimer l'équipe"
                  icon="pi pi-trash"
                  severity="danger"
                  [text]="true"
                  (onClick)="remove()"
                />
              } @else {
                <span></span>
              }
              <div class="flex gap-2">
                <p-button
                  label="Annuler"
                  severity="secondary"
                  [text]="true"
                  (onClick)="sheet.set(null)"
                />
                <p-button
                  type="submit"
                  label="Enregistrer"
                  [disabled]="!!problem() || uploads() > 0"
                  [loading]="saving()"
                />
              </div>
            </div>
          </div>
        </form>
      }
    </p-dialog>
  `,
  styles: `
    /* Stays in view beside a long form. */
    @media (min-width: 992px) {
      .preview {
        position: sticky;
        top: 0;
        align-self: flex-start;
      }
    }
    .colors {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(11rem, 1fr));
      gap: 0.75rem;
    }
    .images {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr));
      gap: 0.75rem;
    }
  `,
})
export class SheetDialogComponent {
  private readonly contentClient = inject(ContentClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly mailClient = inject(MailTemplatesClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly destroyRef = inject(DestroyRef);

  /** The sheet being filled in; null closes the dialog. */
  readonly sheet = model<Sheet | null>(null);
  /** The fields the edition added to this kind of sheet. */
  readonly fields = input.required<ContentFieldResponse[]>();
  readonly saved = output<Sheet>();
  readonly deleted = output<TeamResponse>();

  readonly types = FieldType;
  readonly colors = CORE_COLORS;
  readonly images = CORE_IMAGES;

  readonly core = signal<Core>(EMPTY_CORE);
  readonly values = signal<Partial<Record<string, string>>>({});
  readonly uploads = signal(0);
  readonly saving = signal(false);
  readonly preview = signal<MailPreviewResponse | null>(null);

  readonly isTeam = computed(() => this.sheet()?.scope === ContentScope.Team);
  private readonly request = computed(() => {
    const core = this.core();
    return new EditionContentRequest({
      ...core,
      name: core.name.trim(),
      color: withHash(core.color),
      secondary_color: withHash(core.secondary_color),
      background_color: withHash(core.background_color),
      text_color: withHash(core.text_color),
      field_values: Object.fromEntries(
        this.fields().map(({ key }) => [key, (this.values()[key] ?? '').trim()]),
      ),
    });
  });
  private readonly original = signal('');
  readonly dirty = computed(
    () => !!this.sheet() && JSON.stringify(this.request()) !== this.original(),
  );
  readonly missing = computed(() => {
    const sheet = this.sheet();
    return sheet ? emptyLabels(sheet.scope, this.request(), this.fields()) : [];
  });
  readonly problem = computed(() => {
    const request = this.request();
    if (!request.name) return 'Le nom est obligatoire';
    if (this.isTeam() && !request.color) return "La couleur de l'équipe est obligatoire";
    const wrong = CORE_COLORS.find(({ key }) => request[key] && !isHexColor(request[key]!));
    if (wrong) return `${wrong.label} : une couleur s'écrit #rrggbb, par exemple #fcda25`;
    const link = this.fields().find(
      ({ key, type }) =>
        type === FieldType.Link &&
        request.field_values![key] &&
        !/^https?:\/\/\S+$/.test(request.field_values![key]),
    );
    return link
      ? `${link.label} : un lien commence par https:// et ne contient pas d'espace`
      : null;
  });
  readonly hardToRead = computed(() => {
    const { background_color, text_color } = this.request();
    return (
      isHexColor(background_color!) &&
      isHexColor(text_color!) &&
      contrast(text_color!, background_color!) < MIN_TEXT_CONTRAST
    );
  });

  private readonly previewRequest = computed(() => {
    const sheet = this.sheet();
    if (!sheet) return null;
    // While something is being typed the last correct email stays.
    if (this.problem()) return undefined;
    return new MailContentPreviewRequest({
      occurrence_id: sheet.content.occurrence_id,
      scope: sheet.scope,
      team_id: this.isTeam() ? (sheet.content as TeamResponse).id : undefined,
      content: this.request(),
    });
  });

  constructor() {
    effect(() => {
      const sheet = this.sheet();
      if (sheet) untracked(() => this.open(sheet));
    });
    toObservable(this.previewRequest)
      .pipe(
        debounceTime(PREVIEW_DELAY_MS),
        switchMap((request) => {
          if (request === undefined) return EMPTY;
          if (request === null) return of(null);
          return this.mailClient.preview_mail_content(request).pipe(catchError(() => EMPTY));
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((preview) => this.preview.set(preview));
  }

  set(key: keyof Core, value: string): void {
    this.core.update((core) => ({ ...core, [key]: value }));
  }

  setValue(key: string, value: string): void {
    this.values.update((values) => ({ ...values, [key]: value }));
  }

  save(): void {
    const sheet = this.sheet();
    if (!sheet || this.problem() || this.uploads() || this.saving()) return;
    this.saving.set(true);
    const request = this.request();
    const call: Observable<EditionContentResponse | TeamResponse> = this.isTeam()
      ? this.teamsClient.update_team(
          (sheet.content as TeamResponse).id,
          new TeamRequest({ ...request, name: request.name, color: request.color! }),
        )
      : this.contentClient.save_edition_content(sheet.content.occurrence_id, request);
    call.subscribe({
      next: (content) => {
        this.saving.set(false);
        this.sheet.set(null);
        this.saved.emit({ scope: sheet.scope, content });
        this.messageService.add({ severity: 'success', summary: `${content.name} enregistré` });
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  remove(): void {
    const team = this.sheet()!.content as TeamResponse;
    const members =
      team.headcount > 1
        ? `${team.headcount} personnes n'auront plus d'équipe.`
        : team.headcount
          ? "1 personne n'aura plus d'équipe."
          : "Personne n'est dans cette équipe.";
    this.confirmationService.confirm({
      header: 'Supprimer une équipe',
      message: `Supprimer ${team.name} et tout ce qui a été écrit dans sa fiche ? ${members}`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.teamsClient.delete_team(team.id).subscribe({
          next: () => {
            this.sheet.set(null);
            this.deleted.emit(team);
          },
          error: (error) =>
            this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
        }),
    });
  }

  private open(sheet: Sheet): void {
    const core = { ...EMPTY_CORE };
    for (const key of Object.keys(core) as (keyof Core)[]) core[key] = sheet.content[key];
    this.core.set(core);
    this.values.set({ ...sheet.content.field_values });
    this.uploads.set(0);
    this.preview.set(null);
    this.original.set(JSON.stringify(this.request()));
  }
}
