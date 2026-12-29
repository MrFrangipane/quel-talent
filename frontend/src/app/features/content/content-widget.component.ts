import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { SkeletonModule } from 'primeng/skeleton';
import { forkJoin } from 'rxjs';

import {
  ContentClient,
  ContentFieldResponse,
  ContentScope,
  EditionContentResponse,
  OccurrenceResponse,
  TeamRequest,
  TeamResponse,
  TeamsClient,
  Permission,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { apiErrorMessage } from '../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { MediaLibraryDialogComponent } from '../media/media-library-dialog.component';
import { ColorFieldComponent } from './color-field.component';
import { ContentFieldsDialogComponent } from './content-fields-dialog.component';
import { emptyLabels, fieldsOf, isHexColor, Sheet, withHash } from './content-model';
import { SheetDialogComponent } from './sheet-dialog.component';

const NEW_TEAM_COLOR = '#ec4899';

/** "Gérer un évènement" › Contenu: what the emails say about the edition and its teams. */
@Component({
  selector: 'app-content-widget',
  imports: [
    FormsModule,
    BackClosesDialogDirective,
    ButtonModule,
    ColorFieldComponent,
    ContentFieldsDialogComponent,
    DialogModule,
    InputTextModule,
    MediaLibraryDialogComponent,
    SheetDialogComponent,
    SkeletonModule,
  ],
  template: `
    <div class="flex flex-column gap-3">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2">
        <span class="text-color-secondary text-sm">
          Une fiche pour l'édition et une par équipe : leurs textes, couleurs et images se
          retrouvent dans les emails.
        </span>
        <div class="flex flex-wrap gap-2">
          <p-button
            label="Médiathèque"
            icon="pi pi-images"
            severity="secondary"
            [outlined]="true"
            (onClick)="libraryVisible.set(true)"
          />
          @if (authService.can(Permission.Manage_configuration)) {
            <p-button
              label="Champs"
              icon="pi pi-list"
              severity="secondary"
              [outlined]="true"
              [disabled]="!edition()"
              (onClick)="fieldsVisible.set(true)"
            />
          }
          <p-button
            label="Nouvelle équipe"
            icon="pi pi-plus"
            [disabled]="!edition()"
            (onClick)="openNewTeam()"
          />
        </div>
      </div>

      @if (loading()) {
        <p-skeleton height="8rem" />
      }
      @for (group of groups(); track group.title) {
        <section class="flex flex-column gap-2">
          <h3 class="m-0 text-base">{{ group.title }}</h3>
          <div class="sheets">
            @for (item of group.items; track item.id) {
              <button type="button" class="sheet" (click)="opened.set(item.sheet)">
                <span class="cover" [style.background-color]="item.sheet.content.color || null">
                  @if (item.sheet.content.banner_url || item.sheet.content.logo_url; as image) {
                    <img
                      [src]="image"
                      alt=""
                      loading="lazy"
                      [class.logo]="!item.sheet.content.banner_url"
                    />
                  }
                </span>
                <span class="flex align-items-center justify-content-between gap-2 p-2">
                  <span class="font-semibold name">{{ item.sheet.content.name }}</span>
                  @if (item.empty.length) {
                    <span
                      class="text-sm text-color-secondary white-space-nowrap"
                      [title]="'À compléter : ' + item.empty.join(', ')"
                      >{{ item.empty.length }} vide{{ item.empty.length > 1 ? 's' : '' }}</span
                    >
                  } @else {
                    <i class="pi pi-check text-green-600" aria-label="Complète"></i>
                  }
                </span>
              </button>
            } @empty {
              <span class="font-italic text-color-secondary">
                Aucune équipe pour l'instant : créez-les ici, puis répartissez les participants dans
                l'onglet Personnes.
              </span>
            }
          </div>
        </section>
      }
    </div>

    <app-sheet-dialog
      [(sheet)]="opened"
      [fields]="openedFields()"
      (saved)="replace($event)"
      (deleted)="removeTeam($event)"
    />
    <app-media-library-dialog [occurrenceId]="occurrence().id" [(visible)]="libraryVisible" />
    <app-content-fields-dialog
      [occurrenceId]="occurrence().id"
      [fields]="fields()"
      [(visible)]="fieldsVisible"
      (saved)="fields.set($event)"
    />
    <p-dialog
      header="Nouvelle équipe"
      [modal]="true"
      [draggable]="false"
      [visible]="newTeamVisible()"
      (visibleChange)="newTeamVisible.set($event)"
      appBackCloses
      [style]="{ width: '24rem' }"
    >
      <form class="flex flex-column gap-3" (ngSubmit)="createTeam()">
        <div class="flex flex-column gap-1">
          <label for="new-team-name" class="text-sm font-semibold">Nom</label>
          <input
            pInputText
            id="new-team-name"
            name="name"
            maxlength="255"
            autocomplete="off"
            [ngModel]="newName()"
            (ngModelChange)="newName.set($event)"
          />
        </div>
        <div class="flex flex-column gap-1">
          <span class="text-sm font-semibold">Couleur</span>
          <app-color-field label="Couleur" [required]="true" [(value)]="newColor" />
        </div>
        <div class="flex justify-content-end gap-2">
          <p-button
            label="Annuler"
            severity="secondary"
            [text]="true"
            (onClick)="newTeamVisible.set(false)"
          />
          <p-button type="submit" label="Créer" [disabled]="!canCreate()" [loading]="creating()" />
        </div>
      </form>
    </p-dialog>
  `,
  styles: `
    .sheets {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr));
      gap: 0.75rem;
    }
    .sheet {
      display: flex;
      flex-direction: column;
      padding: 0;
      overflow: hidden;
      font: inherit;
      color: inherit;
      text-align: left;
      cursor: pointer;
      background: var(--p-content-background);
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-border-radius-md);
    }
    .sheet:hover,
    .sheet:focus-visible {
      border-color: var(--p-primary-color);
    }
    .cover {
      display: flex;
      align-items: center;
      justify-content: center;
      height: 5rem;
      background: var(--p-content-hover-background);
    }
    .cover img {
      width: 100%;
      height: 100%;
      object-fit: cover;
    }
    .cover img.logo {
      padding: 0.5rem;
      object-fit: contain;
    }
    .name {
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
    }
  `,
})
export class ContentWidgetComponent {
  readonly authService = inject(AuthService);
  readonly Permission = Permission;
  private readonly contentClient = inject(ContentClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly messageService = inject(MessageService);

  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);

  readonly edition = signal<EditionContentResponse | null>(null);
  readonly teams = signal<TeamResponse[]>([]);
  readonly fields = signal<ContentFieldResponse[]>([]);
  readonly loading = signal(false);
  readonly fieldsVisible = signal(false);
  readonly libraryVisible = signal(false);

  readonly opened = signal<Sheet | null>(null);
  readonly openedFields = computed(() =>
    fieldsOf(this.opened()?.scope ?? ContentScope.Edition, this.fields()),
  );

  readonly groups = computed(() => {
    const edition = this.edition();
    if (!edition) return [];
    return [
      {
        title: 'Édition',
        items: [this.item({ scope: ContentScope.Edition, content: edition }, 0)],
      },
      {
        title: 'Équipes',
        items: this.teams().map((team) =>
          this.item({ scope: ContentScope.Team, content: team }, team.id),
        ),
      },
    ];
  });

  readonly newTeamVisible = signal(false);
  readonly newName = signal('');
  readonly newColor = signal(NEW_TEAM_COLOR);
  readonly creating = signal(false);
  readonly canCreate = computed(() => !!this.newName().trim() && isHexColor(this.newColor()));

  constructor() {
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      const occurrenceId = this.occurrenceId();
      untracked(() => this.load(occurrenceId));
    });
  }

  openNewTeam(): void {
    this.newName.set('');
    this.newColor.set(NEW_TEAM_COLOR);
    this.newTeamVisible.set(true);
  }

  createTeam(): void {
    if (!this.canCreate() || this.creating()) return;
    this.creating.set(true);
    const request = new TeamRequest({
      name: this.newName().trim(),
      color: withHash(this.newColor()),
    });
    this.teamsClient.create_team(this.occurrenceId(), request).subscribe({
      next: (team) => {
        this.creating.set(false);
        this.newTeamVisible.set(false);
        this.teams.update((teams) => [...teams, team]);
        this.opened.set({ scope: ContentScope.Team, content: team });
      },
      error: (error) => {
        this.creating.set(false);
        this.error(error);
      },
    });
  }

  replace({ scope, content }: Sheet): void {
    if (scope === ContentScope.Edition) {
      this.edition.set(content as EditionContentResponse);
      return;
    }
    const saved = content as TeamResponse;
    this.teams.update((teams) => teams.map((team) => (team.id === saved.id ? saved : team)));
  }

  removeTeam(removed: TeamResponse): void {
    this.teams.update((teams) => teams.filter(({ id }) => id !== removed.id));
  }

  private item(sheet: Sheet, id: number) {
    return {
      id,
      sheet,
      empty: emptyLabels(sheet.scope, sheet.content, fieldsOf(sheet.scope, this.fields())),
    };
  }

  private load(occurrenceId: number): void {
    this.edition.set(null);
    this.opened.set(null);
    this.loading.set(true);
    forkJoin({
      edition: this.contentClient.get_edition_content(occurrenceId),
      teams: this.teamsClient.get_teams(occurrenceId),
      fields: this.contentClient.get_content_fields(occurrenceId),
    }).subscribe({
      next: ({ edition, teams, fields }) => {
        if (this.occurrenceId() !== occurrenceId) return;
        this.teams.set(teams);
        this.fields.set(fields);
        this.edition.set(edition);
        this.loading.set(false);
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
