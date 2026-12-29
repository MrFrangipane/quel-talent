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
  templateUrl: './templates-card.component.html',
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
