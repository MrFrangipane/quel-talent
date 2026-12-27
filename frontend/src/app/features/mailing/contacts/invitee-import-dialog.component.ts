import { Component, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { TextareaModule } from 'primeng/textarea';

import {
  InviteeImportRequest,
  InviteeImportResponse,
  InviteesClient,
} from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { plural } from '../mailing-model';
import { readImportFile } from './contacts-model';

/** Paste a list (or pick a CSV file) and add it to the invite list, then show what happened. */
@Component({
  selector: 'app-invitee-import-dialog',
  imports: [
    FormsModule,
    BackClosesDialogDirective,
    ButtonModule,
    DialogModule,
    InputTextModule,
    MessageModule,
    TextareaModule,
  ],
  template: `
    <p-dialog
      header="Ajouter des invités"
      [modal]="true"
      [visible]="visible()"
      (visibleChange)="!$event && close()"
      appBackCloses
      styleClass="phone-fullscreen phone-fullscreen--lg"
      [focusOnShow]="false"
    >
      @if (result(); as result) {
        <div class="flex flex-column gap-3">
          <p-message severity="success" styleClass="w-full">
            {{ plural(result.added, 'invité ajouté', 'invités ajoutés') }}
            @if (result.already_invited) {
              · {{ result.already_invited }} déjà sur la liste (inchangés)
            }
          </p-message>
          @if (result.rejected.length) {
            <div class="flex flex-column gap-1">
              <span class="font-semibold text-sm">
                {{ plural(result.rejected.length, 'ligne ignorée', 'lignes ignorées') }}
              </span>
              <ul class="m-0 pl-3 text-sm" style="max-height: 16rem; overflow: auto">
                @for (line of result.rejected; track line.line) {
                  <li>
                    Ligne {{ line.line }} : <code>{{ line.text }}</code> —
                    <span class="text-red-500">{{ line.reason }}</span>
                  </li>
                }
              </ul>
            </div>
          }
          <div class="flex justify-content-end gap-2">
            <p-button
              label="Ajouter d'autres"
              severity="secondary"
              [text]="true"
              (onClick)="reset()"
            />
            <p-button label="Fermer" (onClick)="close()" />
          </div>
        </div>
      } @else {
        <div class="flex flex-column gap-3">
          <span class="text-sm text-color-secondary">
            Une personne par ligne : <code>email</code>, <code>email;prénom;nom</code>,
            <code>prénom;nom;email</code> ou <code>Prénom Nom &lt;email&gt;</code>. Séparateurs
            <code>;</code>, <code>,</code> ou tabulation. Une première ligne d'en-tête est ignorée.
          </span>
          <textarea
            pTextarea
            rows="10"
            class="w-full font-monospace text-sm"
            placeholder="alice@example.org;Alice;Martin"
            [ngModel]="text()"
            (ngModelChange)="text.set($event)"
            aria-label="Liste des invités"
          ></textarea>
          <div class="flex flex-wrap align-items-center gap-2">
            <label class="p-button p-button-secondary p-button-outlined p-button-sm cursor-pointer">
              <i class="pi pi-file-import mr-2"></i>Lire un fichier CSV
              <input
                type="file"
                accept=".csv,.txt,text/csv,text/plain"
                hidden
                (change)="pick($event)"
              />
            </label>
            @if (fileName()) {
              <span class="text-sm text-color-secondary">{{ fileName() }}</span>
            }
          </div>
          <div class="flex flex-column gap-1">
            <label for="import-group" class="text-sm font-semibold">Groupe</label>
            <input
              pInputText
              id="import-group"
              list="import-groups"
              maxlength="64"
              placeholder="Vague 1, Ajouts mars…"
              [ngModel]="group()"
              (ngModelChange)="group.set($event)"
            />
            <datalist id="import-groups">
              @for (existing of groups(); track existing) {
                <option [value]="existing"></option>
              }
            </datalist>
            <span class="text-xs text-color-secondary">
              Facultatif : pour retrouver une vague d'invitations ou leur origine.
            </span>
          </div>
          <div class="flex justify-content-end gap-2">
            <p-button label="Annuler" severity="secondary" [text]="true" (onClick)="close()" />
            <p-button
              label="Ajouter"
              icon="pi pi-user-plus"
              [disabled]="!text().trim()"
              [loading]="saving()"
              (onClick)="save()"
            />
          </div>
        </div>
      }
    </p-dialog>
  `,
})
export class InviteeImportDialogComponent {
  private readonly client = inject(InviteesClient);
  private readonly messageService = inject(MessageService);

  readonly visible = model(false);
  readonly occurrenceId = input.required<number>();
  readonly groups = input<string[]>([]);
  /** After an import that added or found people: the page reloads its list. */
  readonly imported = output<void>();

  readonly plural = plural;
  readonly text = signal('');
  readonly group = signal('');
  readonly fileName = signal('');
  readonly saving = signal(false);
  readonly result = signal<InviteeImportResponse | null>(null);

  async pick(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.fileName.set(file.name);
    this.text.set(await readImportFile(file));
  }

  save(): void {
    this.saving.set(true);
    const body = new InviteeImportRequest({ text: this.text(), group: this.group().trim() });
    this.client.import_invitees(this.occurrenceId(), body).subscribe({
      next: (result) => {
        this.saving.set(false);
        this.result.set(result);
        this.imported.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  reset(): void {
    this.result.set(null);
    this.text.set('');
    this.fileName.set('');
  }

  close(): void {
    this.visible.set(false);
    this.reset();
    this.group.set('');
  }
}
