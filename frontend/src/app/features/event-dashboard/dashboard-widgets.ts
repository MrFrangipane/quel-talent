import { Role } from '../../core/api/api-client';

export interface WidgetDefinition {
  id: string;
  name: string;
  icon: string;
  /** Hidden from users without these roles (the API would refuse anyway). */
  roles: Role[];
}

/** Tabs that were merged into another one, so old links still land somewhere sensible. */
export const WIDGET_ALIASES: Record<string, string> = { budget: 'departments' };

export const WIDGETS: WidgetDefinition[] = [
  {
    id: 'departments',
    name: 'Budget & pôles',
    icon: 'pi pi-euro',
    roles: [Role.Staff, Role.Accountant],
  },
  { id: 'tickets-sold', name: 'Ventes', icon: 'pi pi-ticket', roles: [Role.Accountant] },
  { id: 'hello-asso', name: 'HelloAsso', icon: 'pi pi-link', roles: [Role.Accountant] },
  { id: 'invitees', name: 'Invités', icon: 'pi pi-user-plus', roles: [Role.Admin] },
  {
    id: 'content',
    name: 'Contenu',
    icon: 'pi pi-id-card',
    roles: [Role.Staff, Role.Accountant],
  },
  {
    id: 'teams-assignation',
    name: 'Equipes',
    icon: 'pi pi-users',
    roles: [Role.Staff, Role.Accountant],
  },
  { id: 'mailing', name: 'Envois', icon: 'pi pi-envelope', roles: [Role.Admin] },
  {
    id: 'surveys',
    name: 'Questionnaires',
    icon: 'pi pi-question',
    roles: [Role.Staff, Role.Accountant],
  },
];
