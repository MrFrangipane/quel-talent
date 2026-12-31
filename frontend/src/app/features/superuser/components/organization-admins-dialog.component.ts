import { Component, inject, input, OnInit, output, signal } from '@angular/core';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import {
  OrganizationMemberResponse,
  OrganizationResponse,
  OrganizationsClient,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { askConfirmation } from '../../../core/utils/confirm';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { YouTagComponent } from '../../../shared/components/you-tag.component';

/** Appoints the first admin of an organization. Its admins then manage the others themselves. */
@Component({
  selector: 'app-organization-admins-dialog',
  imports: [
    YouTagComponent,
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
      [header]="'Administrateurs de ' + organization().name"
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
                <td>{{ member.name }} <app-you-tag [userId]="member.id" /></td>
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
                  Personne n'a rejoint cette organisation pour l'instant : envoyez son lien.
                </td>
              </tr>
            </ng-template>
          </p-table>
        </ng-template>
      </app-load-state>
    </p-dialog>
  `,
})
export class OrganizationAdminsDialogComponent implements OnInit {
  private readonly client = inject(OrganizationsClient);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly messages = inject(Messages);

  readonly organization = input.required<OrganizationResponse>();
  readonly closed = output<void>();

  readonly members = signal<OrganizationMemberResponse[]>([]);
  readonly state = new LoadState();
  /** Id of the member being appointed. */
  readonly appointing = signal<string | null>(null);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_organization_members(this.organization().id), (members) =>
      this.members.set(members),
    );
  }

  confirm(member: OrganizationMemberResponse): void {
    askConfirmation(this.confirmationService, {
      header: 'Nommer un administrateur ?',
      message:
        `${member.name} (${member.email}) verra et gérera toutes les données de ` +
        `« ${this.organization().name} », dont ses membres et leurs rôles.`,
      acceptLabel: 'Nommer admin',
      accept: () => this.appoint(member),
    });
  }

  private appoint(member: OrganizationMemberResponse): void {
    this.messages.clear();
    this.appointing.set(member.id);
    this.client.appoint_organization_admin(this.organization().id, member.id).subscribe({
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
