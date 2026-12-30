import { Permission } from '../../core/api/api-client';

export interface WidgetDefinition {
  id: string;
  name: string;
  icon: string;
  /** Hidden from users without it (the API would refuse anyway). */
  permission: Permission;
}

export const WIDGETS: WidgetDefinition[] = [
  {
    id: 'departments',
    name: 'Budget & pôles',
    icon: 'pi pi-euro',
    permission: Permission.Read_budgets,
  },
  { id: 'tickets-sold', name: 'Ventes', icon: 'pi pi-ticket', permission: Permission.Read_sales },
  {
    id: 'hello-asso',
    name: 'HelloAsso',
    icon: 'pi pi-link',
    permission: Permission.Manage_editions,
  },
  {
    id: 'people',
    name: 'Personnes',
    icon: 'pi pi-users',
    permission: Permission.Read_attendees,
  },
  {
    id: 'planning',
    name: 'Planning',
    icon: 'pi pi-calendar-clock',
    permission: Permission.Read_events,
  },
  {
    id: 'tasks',
    name: 'Tâches',
    icon: 'pi pi-check-square',
    permission: Permission.Read_events,
  },
  {
    id: 'moodboard',
    name: 'Moodboard',
    icon: 'pi pi-images',
    permission: Permission.Read_events,
  },
  {
    id: 'content',
    name: 'Contenu',
    icon: 'pi pi-id-card',
    permission: Permission.Write_content,
  },
  { id: 'mailing', name: 'Envois', icon: 'pi pi-envelope', permission: Permission.Manage_mailing },
  {
    id: 'surveys',
    name: 'Questionnaires',
    icon: 'pi pi-question',
    permission: Permission.Read_surveys,
  },
];
