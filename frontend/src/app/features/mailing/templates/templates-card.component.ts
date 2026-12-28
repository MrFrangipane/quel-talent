import { DatePipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import { MailTemplatesClient, MailTemplateSummaryResponse } from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { fromApiDateTime } from '../mailing-model';

/** Configuration › Emails: the email templates, shared by every edition. */
@Component({
  selector: 'app-templates-card',
  imports: [DatePipe, RouterLink, ButtonModule, CardModule, TableModule, TagModule],
  template: `
    <p-card header="Modèles d'email">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <span class="text-sm text-color-secondary">
          Communs à toutes les éditions : une modification vaut pour les prochains envois de
          chacune.
        </span>
        <p-button
          label="Nouveau modèle"
          icon="pi pi-plus"
          size="small"
          routerLink="/mailing/templates/new"
        />
      </div>

      <p-table
        [value]="templates()"
        [loading]="loading() && !templates().length"
        [rowHover]="true"
        [scrollable]="true"
        styleClass="text-sm"
      >
        <ng-template #header>
          <tr>
            <th>Nom</th>
            <th class="hidden md:table-cell">Objet</th>
            <th>Modifié</th>
            <th></th>
          </tr>
        </ng-template>
        <ng-template #body let-template>
          <tr class="cursor-pointer" (click)="open(template)">
            <td>
              <div class="font-semibold">
                {{ template.name }}
                @if (template.preview_scope) {
                  <p-tag
                    [value]="template.preview_scope === 'team' ? scopeTags.team : scopeTags.edition"
                    severity="secondary"
                    styleClass="ml-1"
                  />
                }
              </div>
              <div class="md:hidden text-xs text-color-secondary">{{ template.subject }}</div>
            </td>
            <td class="hidden md:table-cell">{{ template.subject }}</td>
            <td class="white-space-nowrap text-color-secondary">
              {{ updatedAt(template) | date: 'dd/MM/yyyy HH:mm' }}
              @if (template.updated_by_email) {
                <div class="text-xs">{{ template.updated_by_email }}</div>
              }
            </td>
            <td class="text-right white-space-nowrap">
              <p-button
                icon="pi pi-clone"
                severity="secondary"
                [text]="true"
                [rounded]="true"
                [ariaLabel]="'Dupliquer ' + template.name"
                (onClick)="duplicate(template, $event)"
              />
              <p-button
                icon="pi pi-trash"
                severity="danger"
                [text]="true"
                [rounded]="true"
                [ariaLabel]="'Supprimer ' + template.name"
                [loading]="deletingId() === template.id"
                (onClick)="remove(template, $event)"
              />
            </td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="4" class="font-italic text-color-secondary">
              Aucun modèle. Créez-en un pour envoyer un email.
            </td>
          </tr>
        </ng-template>
      </p-table>
    </p-card>
  `,
})
export class TemplatesCardComponent implements OnInit {
  private readonly client = inject(MailTemplatesClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);

  readonly scopeTags = { team: 'Aperçu des équipes', edition: "Aperçu de l'édition" };
  readonly templates = signal<MailTemplateSummaryResponse[]>([]);
  readonly loading = signal(false);
  readonly deletingId = signal<number | null>(null);

  ngOnInit(): void {
    this.loading.set(true);
    this.client.get_mail_templates().subscribe({
      next: (templates) => {
        this.templates.set(templates);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  updatedAt(template: MailTemplateSummaryResponse): Date | null {
    return fromApiDateTime(template.updated_at);
  }

  open(template: MailTemplateSummaryResponse): void {
    this.router.navigate(['/mailing/templates', template.id]);
  }

  duplicate(template: MailTemplateSummaryResponse, event: Event): void {
    event.stopPropagation();
    this.router.navigate(['/mailing/templates/new'], { queryParams: { copy: template.id } });
  }

  remove(template: MailTemplateSummaryResponse, event: Event): void {
    event.stopPropagation();
    this.confirmationService.confirm({
      header: 'Supprimer le modèle',
      message: `Supprimer « ${template.name} » ? Les envois déjà faits en gardent une copie.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => {
        this.deletingId.set(template.id);
        this.client.delete_mail_template(template.id).subscribe({
          next: () => {
            this.deletingId.set(null);
            this.templates.update((items) => items.filter((item) => item.id !== template.id));
          },
          error: (error) => {
            this.deletingId.set(null);
            this.error(error);
          },
        });
      },
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
