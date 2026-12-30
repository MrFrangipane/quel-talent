import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TooltipModule } from 'primeng/tooltip';
import { forkJoin } from 'rxjs';

import {
  ContentClient,
  ContentFieldResponse,
  ContentScope,
  EditionContentResponse,
  EditionResponse,
  TeamRequest,
  TeamResponse,
  TeamsClient,
  Permission,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { AuthService } from '../../core/auth/auth.service';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { DialogDirective } from '../../shared/directives/dialog.directive';
import { MediaLibraryDialogComponent } from '../media/media-library-dialog.component';
import { ColorFieldComponent } from '../../shared/components/color-field.component';
import { ContentFieldsDialogComponent } from './content-fields-dialog.component';
import { isHexColor, withHash } from '../../core/utils/colors';
import { emptyLabels, fieldsOf, Sheet, sheetName } from './content-model';
import { SheetDialogComponent } from './sheet-dialog.component';
import { DialogFooterComponent } from '../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../core/utils/form-snapshot';

const NEW_TEAM_COLOR = '#ec4899';

/** "Gérer un évènement" › Contenu: what the emails say about the edition and its teams. */
@Component({
  selector: 'app-content-widget',
  imports: [
    DialogFooterComponent,
    FormsModule,
    DialogDirective,
    ButtonModule,
    ColorFieldComponent,
    ContentFieldsDialogComponent,
    DialogModule,
    InputTextModule,
    LoadStateComponent,
    MediaLibraryDialogComponent,
    SheetDialogComponent,
    TooltipModule,
  ],
  templateUrl: './content-widget.component.html',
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
  private readonly messages = inject(Messages);

  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);

  readonly editionContent = signal<EditionContentResponse | null>(null);
  readonly teams = signal<TeamResponse[]>([]);
  readonly fields = signal<ContentFieldResponse[]>([]);
  readonly state = new LoadState();
  readonly fieldsVisible = signal(false);
  readonly libraryVisible = signal(false);

  readonly opened = signal<Sheet | null>(null);
  readonly openedFields = computed(() =>
    fieldsOf(this.opened()?.scope ?? ContentScope.Edition, this.fields()),
  );

  readonly groups = computed(() => {
    const content = this.editionContent();
    if (!content) return [];
    return [
      {
        title: 'Édition',
        items: [this.item({ scope: ContentScope.Edition, content }, 0)],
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
  readonly newTeam = new FormSnapshot(() => [this.newName(), this.newColor()]);
  readonly creating = signal(false);
  readonly canCreate = computed(() => !!this.newName().trim() && isHexColor(this.newColor()));

  constructor() {
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      this.editionId();
      untracked(() => {
        this.editionContent.set(null);
        this.opened.set(null);
        this.state.reset();
        this.load();
      });
    });
  }

  openNewTeam(): void {
    this.newName.set('');
    this.newColor.set(NEW_TEAM_COLOR);
    this.newTeam.take();
    this.newTeamVisible.set(true);
  }

  createTeam(): void {
    if (!this.canCreate() || this.creating()) return;
    this.creating.set(true);
    const request = new TeamRequest({
      name: this.newName().trim(),
      color: withHash(this.newColor()),
    });
    this.teamsClient.create_team(this.editionId(), request).subscribe({
      next: (team) => {
        this.creating.set(false);
        this.newTeamVisible.set(false);
        this.teams.update((teams) => [...teams, team]);
        this.opened.set({ scope: ContentScope.Team, content: team });
      },
      error: (error) => {
        this.creating.set(false);
        this.messages.error(error);
      },
    });
  }

  replace({ scope, content }: Sheet): void {
    if (scope === ContentScope.Edition) {
      this.editionContent.set(content as EditionContentResponse);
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
      name: sheetName(sheet.content),
      empty: emptyLabels(sheet.scope, sheet.content, fieldsOf(sheet.scope, this.fields())),
    };
  }

  load(): void {
    const editionId = this.editionId();
    const request = forkJoin({
      content: this.contentClient.get_edition_content(editionId),
      teams: this.teamsClient.get_teams(editionId),
      fields: this.contentClient.get_content_fields(editionId),
    });
    this.state.run(request, ({ content, teams, fields }) => {
      this.teams.set(teams);
      this.fields.set(fields);
      this.editionContent.set(content);
    });
  }
}
