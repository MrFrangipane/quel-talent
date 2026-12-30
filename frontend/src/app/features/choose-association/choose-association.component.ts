import { Component, computed, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { MessageModule } from 'primeng/message';

import { associationPath, lastAssociation, leaveTo } from '../../core/association/association-path';
import { AuthService } from '../../core/auth/auth.service';
import { PublicBrandComponent } from '../../shared/components/public-brand.component';

/** `/` → the association of the user: the only one, or the last one opened. Otherwise, a choice. */
@Component({
  selector: 'app-choose-association',
  imports: [ButtonModule, CardModule, MessageModule, PublicBrandComponent, RouterLink],
  template: `
    @if (!leaving) {
      <div class="flex align-items-center justify-content-center min-h-screen p-3">
        <p-card [style]="{ width: '28rem', maxWidth: '100%' }">
          <div class="flex flex-column gap-3">
            <app-public-brand />
            @if (refused) {
              <p-message
                severity="warn"
                text="Cette association n'existe pas, ou vous n'y avez pas accès."
              />
            }
            @if (associations().length) {
              <p class="m-0">Choisissez votre association :</p>
              @for (item of associations(); track item.slug) {
                <a class="association" [href]="pathOf(item.slug)">
                  <img [src]="item.logo_url" alt="" />
                  <span>{{ item.name }}</span>
                </a>
              }
            } @else {
              <p class="m-0">
                Vous n'êtes membre d'aucune association pour l'instant. Demandez à la vôtre le lien
                pour la rejoindre, puis ouvrez-le.
              </p>
            }
            <div class="flex flex-wrap gap-2 justify-content-between">
              <p-button
                label="Se déconnecter"
                icon="pi pi-sign-out"
                severity="secondary"
                [text]="true"
                (onClick)="authService.logout()"
              />
              @if (authService.currentUser()?.is_superuser) {
                <p-button
                  label="Gérer les associations"
                  icon="pi pi-building"
                  severity="secondary"
                  routerLink="/associations"
                />
              }
            </div>
          </div>
        </p-card>
      </div>
    }
  `,
  styles: `
    .association {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      padding: 0.75rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-content-border-radius);
      color: inherit;
      font-weight: 600;
      text-decoration: none;

      &:hover {
        background: var(--p-surface-100);
      }

      img {
        height: 2rem;
      }
    }
  `,
})
export class ChooseAssociationComponent {
  readonly authService = inject(AuthService);

  /** Sent back here from an association they may not open: say so rather than open another. */
  readonly refused = inject(ActivatedRoute).snapshot.queryParamMap.has('refused');
  readonly associations = computed(() => this.authService.currentUser()?.associations ?? []);
  readonly pathOf = associationPath;
  readonly leaving = this.openDefault();

  private openDefault(): boolean {
    if (this.refused) return false;
    const slugs = this.associations().map((item) => item.slug);
    const last = lastAssociation.read();
    const slug = slugs.length === 1 ? slugs[0] : slugs.find((item) => item === last);
    if (!slug) return false;
    leaveTo(associationPath(slug), { replace: true });
    return true;
  }
}
