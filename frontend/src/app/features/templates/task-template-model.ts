import { TaskTemplateLineDto } from '../../core/api/api-client';
import { EditableLine, nextLineKey } from './editable-lines';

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
