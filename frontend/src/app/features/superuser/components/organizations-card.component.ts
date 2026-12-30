import { Component, computed, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { ToggleSwitchModule } from 'primeng/toggleswitch';
import { TooltipModule } from 'primeng/tooltip';

import {
  OrganizationResponse,
  OrganizationsClient,
  CreateOrganizationRequest,
  UpdateOrganizationRequest,
} from '../../../core/api/api-client';
import { joinUrl } from '../../../core/organization/join-link';
import { Messages } from '../../../core/messages.service';
import { FormSnapshot } from '../../../core/utils/form-snapshot';
import { LoadState } from '../../../core/utils/load-state';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { OrganizationAdminsDialogComponent } from './organization-admins-dialog.component';

const EMPTY = { name: '', slug: '', isActive: true };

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
    DialogModule,
    InputTextModule,
    TableModule,
    TagModule,
    ToggleSwitchModule,
    OrganizationAdminsDialogComponent,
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
                <th pFrozenColumn alignFrozen="right" style="width: 9rem"></th>
              </tr>
            </ng-template>
            <ng-template #body let-item>
              <tr>
                <td>
                  <span [class.opacity-50]="!item.is_active">{{ item.name }}</span>
                  @if (!item.is_active) {
                    <p-tag value="Désactivée" severity="secondary" styleClass="ml-2" />
                  }
                </td>
                <td class="hidden md:table-cell">/a/{{ item.slug }}</td>
                <td pFrozenColumn alignFrozen="right" class="white-space-nowrap">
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
              partent plus. Ses données sont conservées : vous pourrez la réactiver.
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
        }
      </div>
      <ng-template #footer>
        <app-dialog-footer
          [saveLabel]="editing() ? 'Enregistrer' : 'Créer'"
          [saving]="saving()"
          [disabled]="!valid()"
          (save)="save()"
        />
      </ng-template>
    </p-dialog>

    @if (managed(); as organization) {
      <app-organization-admins-dialog [organization]="organization" (closed)="managed.set(null)" />
    }
  `,
})
export class OrganizationsCardComponent {
  private readonly client = inject(OrganizationsClient);
  private readonly messages = inject(Messages);

  readonly items = input.required<OrganizationResponse[]>();
  readonly state = input.required<LoadState>();
  readonly retry = output<void>();
  readonly changed = output<void>();

  readonly managed = signal<OrganizationResponse | null>(null);
  readonly editing = signal<OrganizationResponse | null>(null);
  readonly dialogVisible = signal(false);
  readonly saving = signal(false);
  readonly form = signal(EMPTY);
  /** The address follows the name until it is typed. */
  private slugTyped = false;
  readonly snapshot = new FormSnapshot(() => this.form());

  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'organisation" : 'Nouvelle organisation',
  );
  readonly slugValid = computed(() => /^[a-z0-9]+(-[a-z0-9]+)*$/.test(this.form().slug));
  readonly valid = computed(
    () =>
      !!this.form().name.trim() &&
      (!!this.editing() || (this.slugValid() && this.form().slug.length >= 2)),
  );

  open(item: OrganizationResponse | null): void {
    this.editing.set(item);
    this.slugTyped = false;
    this.form.set(item ? { name: item.name, slug: item.slug, isActive: item.is_active } : EMPTY);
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

  save(): void {
    const editing = this.editing();
    const { slug, isActive } = this.form();
    const name = this.form().name.trim();
    const request = editing
      ? this.client.update_organization(
          editing.id,
          new UpdateOrganizationRequest({ name, is_active: isActive }),
        )
      : this.client.create_organization(new CreateOrganizationRequest({ name, slug }));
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

  copyLink(item: OrganizationResponse): void {
    this.messages.copy(joinUrl(item.join_secret), 'Lien copié');
  }
}
