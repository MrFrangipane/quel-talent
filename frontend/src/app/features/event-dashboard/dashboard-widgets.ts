import { Permission } from '../../core/api/api-client';

export interface WidgetDefinition {
  id: string;
  name: string;
  icon: string;
  /** Hidden from users without it (the API would refuse anyway). */
  permission: Permission;
  /** Its page of the help (see core/help.ts). */
  help: string;
}

export const WIDGETS: WidgetDefinition[] = [
  {
    id: 'departments',
    name: 'Budget & pôles',
    icon: 'pi pi-euro',
    permission: Permission.Read_budgets,
    help: 'budgets#read',
  },
  {
    id: 'tickets-sold',
    name: 'Ventes',
    icon: 'pi pi-ticket',
    permission: Permission.Read_sales,
    help: 'budgets#sales',
  },
  {
    id: 'hello-asso',
    name: 'HelloAsso',
    icon: 'pi pi-link',
    permission: Permission.Manage_editions,
    help: 'events#helloasso',
  },
  {
    id: 'people',
    name: 'Personnes',
    icon: 'pi pi-users',
    permission: Permission.Read_attendees,
    help: 'people',
  },
  {
    id: 'planning',
    name: 'Planning',
    icon: 'pi pi-calendar-clock',
    permission: Permission.Read_events,
    help: 'planning#mission',
  },
  {
    id: 'tasks',
    name: 'Tâches',
    icon: 'pi pi-check-square',
    permission: Permission.Read_events,
    help: 'planning#tasks',
  },
  {
    id: 'moodboard',
    name: 'Moodboard',
    icon: 'pi pi-images',
    permission: Permission.Read_events,
    help: 'moodboard',
  },
  {
    id: 'content',
    name: 'Contenu',
    icon: 'pi pi-id-card',
    permission: Permission.Write_content,
    help: 'emails#content',
  },
  {
    id: 'mailing',
    name: 'Envois',
    icon: 'pi pi-envelope',
    permission: Permission.Manage_mailing,
    help: 'emails#follow',
  },
  {
    id: 'surveys',
    name: 'Questionnaires',
    icon: 'pi pi-question',
    permission: Permission.Read_surveys,
    help: 'surveys',
  },
];
