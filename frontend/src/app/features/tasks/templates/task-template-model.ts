import { TaskTemplateLineDto } from '../../../core/api/api-client';
import { daysBeforeOptions } from '../../templates/day-offset';
import { EditableLine, nextLineKey } from '../../templates/editable-lines';

export const DUE_OPTIONS = daysBeforeOptions(
  'Sans échéance',
  [90, 60, 45, 30, 21, 14, 10, 7, 5, 3, 2, 1, 0, -1, -2, -7, -14, -30],
);

export interface TaskLineForm extends EditableLine {
  departmentId: number | null;
  daysBefore: number | null;
}

export function newTaskLine(line: Partial<TaskLineForm> = {}): TaskLineForm {
  return { title: '', departmentId: null, daysBefore: null, note: '', ...line, key: nextLineKey() };
}

export function toTaskLine(line: TaskTemplateLineDto): TaskLineForm {
  return newTaskLine({
    title: line.title,
    departmentId: line.department_id ?? null,
    daysBefore: line.days_before ?? null,
    note: line.note,
  });
}

/** Lines left empty are not kept. */
export function toTaskLineRequests(lines: TaskLineForm[]): TaskTemplateLineDto[] {
  return lines
    .filter((line) => line.title.trim())
    .map(
      (line) =>
        new TaskTemplateLineDto({
          title: line.title,
          department_id: line.departmentId ?? undefined,
          days_before: line.daysBefore ?? undefined,
          note: line.note,
        }),
    );
}
