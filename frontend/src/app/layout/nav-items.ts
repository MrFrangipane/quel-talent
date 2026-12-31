import { Permission } from '../core/api/api-client';
import { HOME_PERMISSIONS } from '../core/auth/home-permissions';
import { ADMIN_PERMISSIONS } from '../features/admin/admin-tabs';

export interface NavItem {
  path: string;
  /** The same in the top bar, where all of them must fit on a laptop, and in the drawer. */
  label: string;
  /** What the label alone does not say: its tooltip in the top bar, under it in the drawer. Contains the label. */
  hint?: string;
  icon: string;
  /** Hidden from users with none of these, like the page itself. */
  permissions: Permission[];
}

/** « + »: the pages that add something. */
export const NAV_ITEMS: NavItem[] = [
  {
    path: '/home',
    label: 'Accueil',
    icon: 'pi pi-home',
    permissions: HOME_PERMISSIONS,
  },
  {
    path: '/submit-expense',
    label: 'Dépense',
    hint: 'Enregistrer une dépense',
    icon: 'pi pi-plus',
    permissions: [Permission.Submit_expenses],
  },
  {
    path: '/submit-income',
    label: 'Recette',
    hint: 'Enregistrer une recette',
    icon: 'pi pi-plus',
    permissions: [Permission.Manage_incomes],
  },
  {
    path: '/event-dashboard',
    label: 'Évènement',
    hint: 'Gérer un évènement',
    icon: 'pi pi-calendar',
    permissions: [Permission.Read_events],
  },
  {
    path: '/review-expenses',
    label: 'Revue',
    hint: 'Revue des dépenses',
    icon: 'pi pi-eye',
    permissions: [Permission.Review_expenses],
  },
  {
    path: '/statistics',
    label: 'Statistiques',
    icon: 'pi pi-chart-bar',
    permissions: [Permission.Read_budgets],
  },
  {
    path: '/admin',
    label: 'Configuration',
    icon: 'pi pi-cog',
    permissions: ADMIN_PERMISSIONS,
  },
];
