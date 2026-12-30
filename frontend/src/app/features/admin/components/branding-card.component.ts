import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { Observable } from 'rxjs';

import { OrganizationClient, BrandingResponse, ColorRequest } from '../../../core/api/api-client';
import { BrandingService } from '../../../core/organization/branding.service';
import { Messages } from '../../../core/messages.service';
import { contrast, isHexColor, readableOn, withHash } from '../../../core/utils/colors';
import { LoadState } from '../../../core/utils/load-state';
import { ColorFieldComponent } from '../../../shared/components/color-field.component';
import { LoadStateComponent } from '../../../shared/components/load-state.component';

/** Below this, links and titles are hard to read on the white pages (WCAG AA, large text). */
const MIN_CONTRAST = 3;

/** Configuration › Organisation: what its pages, emails and PDFs look like. */
@Component({
  selector: 'app-branding-card',
  imports: [ButtonModule, CardModule, ColorFieldComponent, LoadStateComponent],
  template: `
    <p-card header="Identité">
      <app-load-state [state]="state" shape="text" (retry)="load()">
        <ng-template>
          @if (branding(); as branding) {
            <div class="flex flex-column gap-4">
              <p class="m-0">
                Le nom « {{ branding.name }} », le logo et la couleur apparaissent dans
                l'application, les emails et les notes de frais.
              </p>
              <div class="flex flex-wrap align-items-center gap-3">
                <img [src]="branding.logo_url" alt="Logo" style="height: 4rem; max-width: 12rem" />
                <input #file type="file" hidden [accept]="accept" (change)="upload(file)" />
                <p-button
                  label="Choisir un logo"
                  icon="pi pi-upload"
                  severity="secondary"
                  [loading]="savingLogo()"
                  (onClick)="file.click()"
                />
                @if (branding.has_own_logo) {
                  <p-button
                    label="Retirer le logo"
                    icon="pi pi-times"
                    severity="secondary"
                    [text]="true"
                    [disabled]="savingLogo()"
                    (onClick)="removeLogo()"
                  />
                }
              </div>
              <div class="flex flex-wrap align-items-center gap-3">
                <span>Couleur</span>
                <app-color-field
                  label="Couleur de l'organisation"
                  placeholder="Par défaut"
                  [value]="color()"
                  (valueChange)="color.set($event)"
                />
                @if (color() && valid()) {
                  <span
                    class="border-round px-3 py-2"
                    [style.background]="shown()"
                    [style.color]="textColor()"
                    >Exemple</span
                  >
                }
                <p-button
                  label="Enregistrer la couleur"
                  [loading]="savingColor()"
                  [disabled]="!dirty() || !valid()"
                  (onClick)="saveColor()"
                />
              </div>
              @if (hardToRead()) {
                <small class="text-orange-600">
                  Cette couleur est très claire : les titres et les liens seront difficiles à lire.
                </small>
              }
            </div>
          }
        </ng-template>
      </app-load-state>
    </p-card>
  `,
})
export class BrandingCardComponent implements OnInit {
  private readonly client = inject(OrganizationClient);
  private readonly brandingService = inject(BrandingService);
  private readonly messages = inject(Messages);

  readonly accept = 'image/png,image/jpeg,image/webp';
  readonly state = new LoadState();
  readonly branding = signal<BrandingResponse | null>(null);
  readonly color = signal('');
  readonly savingLogo = signal(false);
  readonly savingColor = signal(false);

  readonly shown = computed(() => withHash(this.color()).toLowerCase());
  readonly valid = computed(() => !this.color() || isHexColor(this.color()));
  readonly dirty = computed(() => this.shown() !== this.branding()?.color);
  readonly textColor = computed(() => readableOn(this.shown()));
  readonly hardToRead = computed(
    () => !!this.color() && this.valid() && contrast(this.shown(), '#ffffff') < MIN_CONTRAST,
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_branding(), (branding) => {
      this.branding.set(branding);
      this.color.set(branding.color);
    });
  }

  upload(input: HTMLInputElement): void {
    const file = input.files?.[0];
    input.value = ''; // the same file can be chosen again
    if (!file) return;
    this.savingLogo.set(true);
    const request = this.client.save_organization_logo({ data: file, fileName: file.name });
    this.save(request, () => this.savingLogo.set(false));
  }

  removeLogo(): void {
    this.savingLogo.set(true);
    this.save(this.client.remove_organization_logo(), () => this.savingLogo.set(false));
  }

  saveColor(): void {
    this.savingColor.set(true);
    const hadColor = !!this.branding()?.color;
    const request = this.client.save_organization_color(new ColorRequest({ color: this.shown() }));
    this.save(request, (saved) => {
      this.savingColor.set(false);
      if (!saved) return;
      this.color.set(saved.color);
      // The app's own colors come with the page: it has to be loaded again to show them.
      if (hadColor && !saved.color) window.location.reload();
    });
  }

  private save(
    request: Observable<BrandingResponse>,
    done: (saved: BrandingResponse | null) => void,
  ): void {
    this.messages.clear();
    request.subscribe({
      next: (saved) => {
        this.branding.set(saved);
        this.brandingService.apply(saved);
        done(saved);
      },
      error: (error) => {
        done(null);
        this.messages.error(error);
      },
    });
  }
}
