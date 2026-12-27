import { Role } from '../core/api/api-client';

export interface NavItem {
  path: string;
  label: string;
  icon: string;
  /** Any of these roles (admins see everything). Empty = admin only. */
  roles: Role[];
}

/** Same entries, labels and icons as the legacy sidebar. */
export const NAV_ITEMS: NavItem[] = [
  { path: '/my-expenses', label: 'Mes Dépenses', icon: 'pi pi-euro', roles: [Role.Staff] },
  {
    path: '/submit-expense',
    label: 'Enregistrer une dépense',
    icon: 'pi pi-receipt',
    roles: [Role.Staff],
  },
  {
    path: '/submit-income',
    label: 'Enregistrer une recette',
    icon: 'pi pi-plus',
    roles: [Role.Accountant],
  },
  {
    path: '/event-dashboard',
    label: 'Gérer un évènement',
    icon: 'pi pi-calendar',
    roles: [Role.Staff, Role.Accountant],
  },
  {
    path: '/review-expenses',
    label: 'Revue des dépenses',
    icon: 'pi pi-eye',
    roles: [Role.Accountant],
  },
  {
    path: '/statistics',
    label: 'Statistiques',
    icon: 'pi pi-chart-bar',
    roles: [Role.Staff, Role.Accountant],
  },
  { path: '/mailing', label: 'Mailing', icon: 'pi pi-envelope', roles: [] },
  { path: '/admin', label: 'Configuration', icon: 'pi pi-cog', roles: [] },
];
