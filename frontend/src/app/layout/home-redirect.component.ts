import { Component, inject, OnInit } from '@angular/core';
import { Router } from '@angular/router';

import { AuthService } from '../core/auth/auth.service';

/** `/` → the first page the user's roles give access to. */
@Component({ selector: 'app-home-redirect', template: '' })
export class HomeRedirectComponent implements OnInit {
  private readonly router = inject(Router);
  private readonly authService = inject(AuthService);

  ngOnInit(): void {
    this.router.navigateByUrl(this.authService.getDefaultRoute(), { replaceUrl: true });
  }
}
