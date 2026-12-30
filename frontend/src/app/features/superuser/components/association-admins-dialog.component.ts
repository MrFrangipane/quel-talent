import { Component, inject, input, OnInit, output, signal } from '@angular/core';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import {
  AssociationMemberResponse,
  AssociationResponse,
  AssociationsClient,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { askConfirmation } from '../../../core/utils/confirm';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';

/** Appoints the first admin of an association. Its admins then manage the others themselves. */
@Component({
  selector: 'app-association-admins-dialog',
  imports: [
    ButtonModule,
    DialogModule,
    TableModule,
    TagModule,
    DialogDirective,
    LoadStateComponent,
  ],
  template: `
    <p-dialog
      appDialog="md"
      [header]="'Administrateurs de ' + association().name"
      [visible]="true"
      (visibleChange)="closed.emit()"
    >
      <app-load-state [state]="state" shape="table" (retry)="load()">
        <ng-template>
          <p-table [value]="members()" [stripedRows]="true" styleClass="text-sm">
            <ng-template #header>
              <tr>
                <th>Nom</th>
                <th class="hidden md:table-cell">Email</th>
                <th style="width: 11rem"></th>
              </tr>
            </ng-template>
            <ng-template #body let-member>
              <tr>
                <td>{{ member.name }}</td>
                <td class="hidden md:table-cell">{{ member.email }}</td>
                <td class="text-right">
                  @if (member.is_admin) {
                    <p-tag value="Administrateur" severity="info" />
                  } @else {
                    <p-button
                      label="Nommer admin"
                      [ariaLabel]="'Nommer ' + member.name + ' administrateur'"
                      size="small"
                      styleClass="white-space-nowrap"
                      severity="secondary"
                      [loading]="appointing() === member.id"
                      [disabled]="!!appointing()"
                      (onClick)="confirm(member)"
                    />
                  }
                </td>
              </tr>
            </ng-template>
            <ng-template #emptymessage>
              <tr>
                <td colspan="3" class="empty-message">
                  Personne n'a rejoint cette association pour l'instant : envoyez son lien.
                </td>
              </tr>
            </ng-template>
          </p-table>
        </ng-template>
      </app-load-state>
    </p-dialog>
  `,
})
export class AssociationAdminsDialogComponent implements OnInit {
  private readonly client = inject(AssociationsClient);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly messages = inject(Messages);

  readonly association = input.required<AssociationResponse>();
  readonly closed = output<void>();

  readonly members = signal<AssociationMemberResponse[]>([]);
  readonly state = new LoadState();
  /** Id of the member being appointed. */
  readonly appointing = signal<string | null>(null);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_association_members(this.association().id), (members) =>
      this.members.set(members),
    );
  }

  confirm(member: AssociationMemberResponse): void {
    askConfirmation(this.confirmationService, {
      header: 'Nommer un administrateur ?',
      message:
        `${member.name} (${member.email}) verra et gérera toutes les données de ` +
        `« ${this.association().name} », dont ses membres et leurs rôles.`,
      acceptLabel: 'Nommer admin',
      accept: () => this.appoint(member),
    });
  }

  private appoint(member: AssociationMemberResponse): void {
    this.messages.clear();
    this.appointing.set(member.id);
    this.client.appoint_association_admin(this.association().id, member.id).subscribe({
      next: () => {
        this.appointing.set(null);
        this.load();
      },
      error: (error) => {
        this.appointing.set(null);
        this.messages.error(error);
      },
    });
  }
}
