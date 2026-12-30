import { Permission } from '../core/api/api-client';
import { HOME_PERMISSIONS } from '../core/auth/home-permissions';
import { ADMIN_PERMISSIONS } from '../features/admin/admin-tabs';

export interface NavItem {
  path: string;
  label: string;
  /** In the top bar, where all of them must fit on a laptop. A word of the label, which stays its tooltip. */
  shortLabel?: string;
  icon: string;
  /** Hidden from users with none of these, like the page itself. */
  permissions: Permission[];
}

/** Same labels and icons as the legacy sidebar. */
export const NAV_ITEMS: NavItem[] = [
  {
    path: '/home',
    label: 'Accueil',
    icon: 'pi pi-home',
    permissions: HOME_PERMISSIONS,
  },
  {
    path: '/submit-expense',
    label: 'Enregistrer une dépense',
    shortLabel: 'Dépense',
    icon: 'pi pi-receipt',
    permissions: [Permission.Submit_expenses],
  },
  {
    path: '/submit-income',
    label: 'Enregistrer une recette',
    shortLabel: 'Recette',
    icon: 'pi pi-plus',
    permissions: [Permission.Manage_incomes],
  },
  {
    path: '/event-dashboard',
    label: 'Gérer un évènement',
    shortLabel: 'Évènement',
    icon: 'pi pi-calendar',
    permissions: [Permission.Read_events],
  },
  {
    path: '/review-expenses',
    label: 'Revue des dépenses',
    shortLabel: 'Revue',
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
