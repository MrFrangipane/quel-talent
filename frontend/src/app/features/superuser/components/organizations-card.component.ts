import { Component, computed, inject, input, OnDestroy, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { ToggleSwitchModule } from 'primeng/toggleswitch';
import { TooltipModule } from 'primeng/tooltip';
import { catchError, map, Observable, of, switchMap } from 'rxjs';

import {
  OrganizationResponse,
  OrganizationsClient,
  CreateOrganizationRequest,
  DeleteOrganizationRequest,
  SandboxesClient,
  UpdateOrganizationRequest,
} from '../../../core/api/api-client';
import { joinUrl } from '../../../core/organization/join-link';
import { Messages } from '../../../core/messages.service';
import { askConfirmation, confirmDelete } from '../../../core/utils/confirm';
import { FormSnapshot } from '../../../core/utils/form-snapshot';
import { LoadState } from '../../../core/utils/load-state';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { DeleteOrganizationDialogComponent } from './delete-organization-dialog.component';
import { OrganizationAdminsDialogComponent } from './organization-admins-dialog.component';

/** `logoUrl`: of the chosen file, to show it. */
const EMPTY = { name: '', slug: '', isActive: true, isSandbox: false, logoUrl: '' };

/** « Les Copains d'abord » → « les-copains-d-abord » */
function slugOf(name: string): string {
  return name
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .slice(0, 60)
    .replace(/^-+|-+$/g, '');
}

@Component({
  selector: 'app-organizations-card',
  imports: [
    TooltipModule,
    FormsModule,
    ButtonModule,
    CardModule,
    CheckboxModule,
    DialogModule,
    InputTextModule,
    TableModule,
    TagModule,
    ToggleSwitchModule,
    OrganizationAdminsDialogComponent,
    DeleteOrganizationDialogComponent,
    DialogDirective,
    DialogFooterComponent,
    LoadStateComponent,
  ],
  template: `
    <p-card header="Organisations">
      <div class="flex flex-wrap gap-2 justify-content-between align-items-center mb-3">
        <small class="text-color-secondary">
          Pour une nouvelle organisation : créez-la, envoyez son lien à ses membres, puis nommez son
          premier administrateur parmi ceux qui l'ont rejointe.
        </small>
        <p-button
          label="Nouvelle organisation"
          icon="pi pi-plus"
          size="small"
          (onClick)="open(null)"
        />
      </div>
      <app-load-state [state]="state()" shape="table" (retry)="retry.emit()">
        <ng-template>
          <p-table [value]="items()" [stripedRows]="true" [scrollable]="true" styleClass="text-sm">
            <ng-template #header>
              <tr>
                <th>Nom</th>
                <th class="hidden md:table-cell">Adresse</th>
                <th pFrozenColumn alignFrozen="right" style="width: 12rem"></th>
              </tr>
            </ng-template>
            <ng-template #body let-item>
              <tr>
                <td>
                  <span [class.opacity-50]="!item.is_active">{{ item.name }}</span>
                  @if (!item.is_active) {
                    <p-tag value="Désactivée" severity="secondary" styleClass="ml-2" />
                  }
                  @if (item.is_sandbox) {
                    <p-tag value="Bac à sable" severity="warn" styleClass="ml-2" />
                  }
                </td>
                <td class="hidden md:table-cell">/a/{{ item.slug }}</td>
                <td pFrozenColumn alignFrozen="right" class="white-space-nowrap text-right">
                  @if (item.is_sandbox) {
                    <p-button
                      pTooltip="Réinitialiser"
                      tooltipPosition="top"
                      [ariaLabel]="'Réinitialiser ' + item.name"
                      icon="pi pi-refresh"
                      severity="secondary"
                      [text]="true"
                      [rounded]="true"
                      [loading]="resetting() === item.id"
                      [disabled]="resetting() !== null"
                      (onClick)="reset(item)"
                    />
                  }
                  <p-button
                    pTooltip="Copier le lien pour la rejoindre"
                    tooltipPosition="top"
                    [ariaLabel]="'Copier le lien pour rejoindre ' + item.name"
                    icon="pi pi-copy"
                    severity="secondary"
                    [text]="true"
                    [rounded]="true"
                    [disabled]="!item.is_active"
                    (onClick)="copyLink(item)"
                  />
                  <p-button
                    pTooltip="Administrateurs"
                    tooltipPosition="top"
                    [ariaLabel]="'Administrateurs de ' + item.name"
                    icon="pi pi-users"
                    severity="secondary"
                    [text]="true"
                    [rounded]="true"
                    (onClick)="managed.set(item)"
                  />
                  <p-button
                    pTooltip="Modifier"
                    tooltipPosition="top"
                    [ariaLabel]="'Modifier ' + item.name"
                    icon="pi pi-pencil"
                    severity="secondary"
                    [text]="true"
                    [rounded]="true"
                    (onClick)="open(item)"
                  />
                </td>
              </tr>
            </ng-template>
            <ng-template #emptymessage>
              <tr>
                <td colspan="3" class="empty-message">
                  Aucune organisation pour l'instant : créez la première.
                </td>
              </tr>
            </ng-template>
          </p-table>
        </ng-template>
      </app-load-state>
    </p-card>

    <p-dialog
      appDialog="sm"
      [unsavedChanges]="snapshot.changed()"
      [header]="dialogHeader()"
      [visible]="dialogVisible()"
      (visibleChange)="dialogVisible.set($event)"
    >
      <div class="flex flex-column gap-3">
        <label class="flex flex-column gap-1">
          <span>Nom</span>
          <input
            pInputText
            maxlength="255"
            [ngModel]="form().name"
            (ngModelChange)="setName($event)"
          />
        </label>
        @if (editing()) {
          <div class="flex align-items-center gap-2">
            <p-toggleswitch
              inputId="organization-active"
              [ngModel]="form().isActive"
              (ngModelChange)="set({ isActive: $event })"
            />
            <label for="organization-active">Active</label>
          </div>
          @if (!form().isActive) {
            <small class="text-color-secondary">
              Ses membres n'y ont plus accès, ses questionnaires sont fermés et ses emails ne
              partent plus. Ses données sont conservées : vous pourrez la réactiver, ou la
              supprimer.
            </small>
          }
        } @else {
          <label class="flex flex-column gap-1">
            <span>Adresse</span>
            <input
              pInputText
              maxlength="60"
              [invalid]="!!form().slug && !slugValid()"
              [ngModel]="form().slug"
              (ngModelChange)="setSlug($event)"
            />
            <small class="text-color-secondary">
              Lettres sans accent, chiffres et tirets. Elle ne pourra plus changer.
            </small>
          </label>
          <div class="flex flex-column gap-1">
            <span>Logo (facultatif)</span>
            <div class="flex flex-wrap align-items-center gap-2">
              @if (form().logoUrl) {
                <img [src]="form().logoUrl" alt="Logo" style="height: 3rem; max-width: 9rem" />
              }
              <input
                #file
                type="file"
                hidden
                accept="image/png,image/jpeg,image/webp"
                (change)="chooseLogo(file)"
              />
              <p-button
                [label]="form().logoUrl ? 'Changer' : 'Choisir un logo'"
                icon="pi pi-upload"
                severity="secondary"
                size="small"
                [disabled]="saving()"
                (onClick)="file.click()"
              />
              @if (form().logoUrl) {
                <p-button
                  label="Retirer"
                  icon="pi pi-times"
                  severity="secondary"
                  size="small"
                  [text]="true"
                  [disabled]="saving()"
                  (onClick)="setLogo(null)"
                />
              }
            </div>
          </div>
          <div class="flex flex-column gap-1">
            <div class="flex align-items-center gap-2">
              <p-checkbox
                inputId="organization-sandbox"
                [binary]="true"
                [ngModel]="form().isSandbox"
                (ngModelChange)="set({ isSandbox: $event })"
              />
              <label for="organization-sandbox">Bac à sable</label>
            </div>
            <small class="text-color-secondary">
              Pour essayer l'application : remplie de données fictives, aucun email ne part, et ceux
              qui la rejoignent peuvent presque tout y faire. Ce choix est définitif.
            </small>
          </div>
        }
      </div>
      <ng-template #footer>
        <app-dialog-footer
          [saveLabel]="editing() ? 'Enregistrer' : 'Créer'"
          [saving]="saving()"
          [disabled]="!valid()"
          [deleteLabel]="deletable() ? 'Supprimer' : ''"
          (delete)="askDeletion()"
          (save)="save()"
        />
      </ng-template>
    </p-dialog>

    @if (managed(); as organization) {
      <app-organization-admins-dialog [organization]="organization" (closed)="managed.set(null)" />
    }
    @if (toDelete(); as organization) {
      <app-delete-organization-dialog
        [organization]="organization"
        (closed)="toDelete.set(null)"
        (deleted)="afterDeletion(organization)"
      />
    }
  `,
})
export class OrganizationsCardComponent implements OnDestroy {
  private readonly client = inject(OrganizationsClient);
  private readonly sandboxes = inject(SandboxesClient);
  private readonly confirmation = inject(ConfirmationService);
  private readonly messages = inject(Messages);

  readonly items = input.required<OrganizationResponse[]>();
  readonly state = input.required<LoadState>();
  readonly retry = output<void>();
  readonly changed = output<void>();
  readonly deleted = output<void>();

  readonly managed = signal<OrganizationResponse | null>(null);
  readonly editing = signal<OrganizationResponse | null>(null);
  /** A real organization about to be deleted. */
  readonly toDelete = signal<OrganizationResponse | null>(null);
  readonly dialogVisible = signal(false);
  readonly saving = signal(false);
  /** The sandbox being reset: it takes several seconds. */
  readonly resetting = signal<number | null>(null);
  readonly form = signal(EMPTY);
  private logo: File | null = null;
  /** The address follows the name until it is typed. */
  private slugTyped = false;
  readonly snapshot = new FormSnapshot(() => this.form());

  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'organisation" : 'Nouvelle organisation',
  );
  /** As saved: a real organization is deactivated first. */
  readonly deletable = computed(() => {
    const editing = this.editing();
    return !!editing && (editing.is_sandbox || !editing.is_active);
  });
  readonly slugValid = computed(() => /^[a-z0-9]+(-[a-z0-9]+)*$/.test(this.form().slug));
  readonly valid = computed(
    () =>
      !!this.form().name.trim() &&
      (!!this.editing() || (this.slugValid() && this.form().slug.length >= 2)),
  );

  ngOnDestroy(): void {
    this.setLogo(null);
  }

  open(item: OrganizationResponse | null): void {
    this.setLogo(null);
    this.editing.set(item);
    this.slugTyped = false;
    this.form.set(
      item ? { ...EMPTY, name: item.name, slug: item.slug, isActive: item.is_active } : EMPTY,
    );
    this.snapshot.take();
    this.dialogVisible.set(true);
  }

  set(change: Partial<typeof EMPTY>): void {
    this.form.update((form) => ({ ...form, ...change }));
  }

  setName(name: string): void {
    this.set(this.editing() || this.slugTyped ? { name } : { name, slug: slugOf(name) });
  }

  setSlug(slug: string): void {
    this.slugTyped = !!slug;
    this.set({ slug });
  }

  chooseLogo(input: HTMLInputElement): void {
    const file = input.files?.[0];
    input.value = ''; // the same file can be chosen again
    if (file) this.setLogo(file);
  }

  setLogo(file: File | null): void {
    URL.revokeObjectURL(this.form().logoUrl);
    this.logo = file;
    this.set({ logoUrl: file ? URL.createObjectURL(file) : '' });
  }

  save(): void {
    const editing = this.editing();
    const { slug, isActive, isSandbox } = this.form();
    const name = this.form().name.trim();
    const request: Observable<unknown> = editing
      ? this.client.update_organization(
          editing.id,
          new UpdateOrganizationRequest({ name, is_active: isActive }),
        )
      : this.create(new CreateOrganizationRequest({ name, slug }), isSandbox);
    this.saving.set(true);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.dialogVisible.set(false);
        this.changed.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error, { fallback: "Impossible d'enregistrer l'organisation" });
      },
    });
  }

  /** The logo goes after: without it the organization exists all the same. */
  private create(body: CreateOrganizationRequest, isSandbox: boolean): Observable<unknown> {
    const logo = this.logo;
    const created = isSandbox
      ? this.sandboxes.create_sandbox(body)
      : this.client.create_organization(body);
    if (!logo) return created;
    return created.pipe(
      switchMap(({ id }) =>
        this.client.save_logo_of_organization(id, { data: logo, fileName: logo.name }).pipe(
          map(() => undefined),
          catchError((error) => {
            this.messages.error(error, {
              fallback: "Impossible d'enregistrer le logo",
              detail:
                "L'organisation est créée, sans son logo. Ses administrateurs pourront l'ajouter dans " +
                'Configuration › Organisation.',
            });
            return of(undefined);
          }),
        ),
      ),
    );
  }

  askDeletion(): void {
    const item = this.editing()!;
    if (!item.is_sandbox) {
      this.dialogVisible.set(false);
      this.toDelete.set(item);
      return;
    }
    confirmDelete(this.confirmation, {
      header: `Supprimer « ${item.name} » ?`,
      message: 'Ce bac à sable et tout ce qui y a été ajouté seront effacés définitivement.',
      accept: () => {
        this.saving.set(true);
        const body = new DeleteOrganizationRequest({ name: item.name });
        this.client.delete_organization(item.id, body).subscribe({
          next: () => {
            this.saving.set(false);
            this.dialogVisible.set(false);
            this.afterDeletion(item);
          },
          error: (error) => {
            this.saving.set(false);
            this.messages.error(error, { fallback: "Impossible de supprimer l'organisation" });
          },
        });
      },
    });
  }

  afterDeletion(item: OrganizationResponse): void {
    this.toDelete.set(null);
    this.messages.success(`« ${item.name} » supprimée`);
    this.deleted.emit();
  }

  reset(item: OrganizationResponse): void {
    askConfirmation(this.confirmation, {
      header: `Réinitialiser « ${item.name} » ?`,
      message:
        'Tout ce qui y a été ajouté sera effacé définitivement, et remplacé par de nouvelles données ' +
        'fictives. Ses membres, leurs rôles et son lien sont conservés.',
      acceptLabel: 'Réinitialiser',
      danger: true,
      accept: () => {
        this.resetting.set(item.id);
        this.sandboxes.reset_sandbox(item.id).subscribe({
          next: () => {
            this.resetting.set(null);
            this.messages.success(`« ${item.name} » réinitialisée`);
          },
          error: (error) => {
            this.resetting.set(null);
            this.messages.error(error, { fallback: "Impossible de réinitialiser l'organisation" });
          },
        });
      },
    });
  }

  copyLink(item: OrganizationResponse): void {
    this.messages.copy(joinUrl(item.join_secret), 'Lien copié');
  }
}
