import { Permission } from '../../core/api/api-client';

export interface AdminTab {
  value: string;
  label: string;
  icon: string;
  /** The tab is hidden without it. */
  permission: Permission;
  /** Its page of the help (see core/help.ts). */
  help: string;
}

export const ADMIN_TABS: AdminTab[] = [
  {
    value: 'users',
    label: 'Utilisateurs',
    icon: 'pi pi-users',
    permission: Permission.Manage_users,
    help: 'settings#users',
  },
  {
    value: 'events',
    label: 'Évènements',
    icon: 'pi pi-calendar',
    permission: Permission.Manage_editions,
    help: 'events#create',
  },
  {
    value: 'departments',
    label: 'Pôles',
    icon: 'pi pi-flag',
    permission: Permission.Manage_configuration,
    help: 'settings#finance',
  },
  {
    value: 'templates',
    label: 'Listes',
    icon: 'pi pi-list-check',
    permission: Permission.Manage_planning,
    help: 'settings#lists',
  },
  {
    value: 'finance',
    label: 'Données comptables',
    icon: 'pi pi-database',
    permission: Permission.Manage_configuration,
    help: 'settings#finance',
  },
  {
    value: 'emails',
    label: 'Emails',
    icon: 'pi pi-envelope',
    permission: Permission.Manage_mailing,
    help: 'emails#templates',
  },
  {
    value: 'organization',
    label: 'Organisation',
    icon: 'pi pi-building',
    permission: Permission.Manage_organization,
    help: 'settings#organization',
  },
];

/** The page opens for whoever has at least one tab. */
export const ADMIN_PERMISSIONS = [...new Set(ADMIN_TABS.map((tab) => tab.permission))];
