import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TooltipModule } from 'primeng/tooltip';

import { ReferenceDataStore } from '../../core/reference-data.store';
import { EmojiSelectComponent } from '../../shared/components/emoji-select.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { EditableLines } from './editable-lines';
import { DUE_OPTIONS, newTaskLine, TaskLineForm } from './task-template-model';

/** The tasks of a list being prepared. */
@Component({
  selector: 'app-task-template-lines',
  imports: [
    TooltipModule,
    FormsModule,
    ButtonModule,
    InputTextModule,
    NoTouchAutofocusDirective,
    SelectModule,
    EmojiSelectComponent,
  ],
  host: { class: 'flex flex-column gap-2' },
  template: `
    @for (line of lines(); track line.key) {
      <div class="line">
        <input
          #title
          pInputText
          class="line__title"
          maxlength="255"
          autocomplete="off"
          enterkeyhint="next"
          placeholder="Tâche"
          [attr.aria-label]="'Tâche ' + ($index + 1)"
          [ngModel]="line.title"
          (ngModelChange)="update(line, { title: $event })"
          (keydown.enter)="addAfter($index); $event.preventDefault()"
          (paste)="paste($index, $event)"
        />
        <p-select
          class="line__due"
          [options]="dueOptions"
          optionLabel="label"
          optionValue="value"
          [ngModel]="line.daysBefore"
          (ngModelChange)="update(line, { daysBefore: $event })"
          placeholder="Sans échéance"
          [ariaLabel]="'Échéance de la tâche ' + ($index + 1)"
          appendTo="body"
          [fluid]="true"
        />
        <app-emoji-select
          class="line__department"
          [options]="store.departments()"
          [value]="line.departmentId"
          (valueChange)="update(line, { departmentId: $event })"
          [showClear]="true"
          [filter]="store.departments().length > 8"
          placeholder="Pôle"
          [ariaLabel]="'Pôle de la tâche ' + ($index + 1)"
        />
        <div class="line__actions">
          <p-button
            icon="pi pi-comment"
            severity="secondary"
            [text]="true"
            [rounded]="true"
            pTooltip="Ajouter une note"
            tooltipPosition="top"
            [ariaLabel]="'Ajouter une note à la tâche ' + ($index + 1)"
            [disabled]="hasNote(line)"
            (onClick)="withNote.set(line.key)"
          />
          <p-button
            icon="pi pi-times"
            severity="secondary"
            [text]="true"
            [rounded]="true"
            pTooltip="Retirer"
            tooltipPosition="top"
            [ariaLabel]="'Retirer la tâche ' + ($index + 1)"
            (onClick)="remove(line)"
          />
        </div>
        @if (hasNote(line)) {
          <input
            pInputText
            class="line__note"
            maxlength="2000"
            autocomplete="off"
            placeholder="Note"
            [attr.aria-label]="'Note de la tâche ' + ($index + 1)"
            [ngModel]="line.note"
            (ngModelChange)="update(line, { note: $event })"
          />
        }
      </div>
    }
    <p-button
      label="Ajouter une tâche"
      icon="pi pi-plus"
      size="small"
      severity="secondary"
      [outlined]="true"
      (onClick)="addAfter(lines().length - 1)"
    />
  `,
  styleUrl: './task-template-lines.component.scss',
})
export class TaskTemplateLinesComponent extends EditableLines<TaskLineForm> {
  readonly store = inject(ReferenceDataStore);
  readonly dueOptions = DUE_OPTIONS;

  /** For the same pôle as the one above: a list is often about a single one. */
  protected lineAfter(line: TaskLineForm | undefined, title: string): TaskLineForm {
    return newTaskLine({ title, departmentId: line?.departmentId ?? null });
  }
}
