import { Permission } from '../api/api-client';

/** The home page shows the missions and the expenses of the user: either is enough to open it. */
export const HOME_PERMISSIONS = [Permission.Read_events, Permission.Submit_expenses];
