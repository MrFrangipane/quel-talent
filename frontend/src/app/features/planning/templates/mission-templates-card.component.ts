import { Component, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  MissionTemplateLineDto,
  MissionTemplateRequest,
  MissionTemplateResponse,
  MissionTemplatesClient,
} from '../../../core/api/api-client';
import { TemplateForm, TemplatesCard } from '../../templates/templates-card';
import { TemplatesCardViewComponent } from '../../templates/templates-card-view.component';
import { MissionTemplateLinesComponent } from './mission-template-lines.component';
import {
  newMissionLine,
  missionLineError,
  MissionLineForm,
  toMissionLine,
  toMissionLineRequests,
} from './mission-template-model';

/** The lists of missions prepared for any edition. They are added to one from its « Planning » tab. */
@Component({
  selector: 'app-mission-templates-card',
  imports: [TemplatesCardViewComponent, MissionTemplateLinesComponent],
  template: `
    <app-templates-card-view
      [card]="this"
      title="Listes de missions"
      intro="Des missions préparées une fois, avec leurs horaires, à ajouter à un évènement depuis son onglet Planning."
      linesLabel="Missions"
      namePlaceholder="Soirée"
    >
      <ng-template>
        <app-mission-template-lines
          [lines]="form().lines"
          (linesChange)="updateForm('lines', $event)"
        />
      </ng-template>
    </app-templates-card-view>
  `,
})
export class MissionTemplatesCardComponent extends TemplatesCard<
  MissionTemplateResponse,
  MissionLineForm
> {
  private readonly client = inject(MissionTemplatesClient);
  protected readonly kept = 'Les missions déjà ajoutées à des évènements restent.';

  protected emptyLine(): MissionLineForm {
    return newMissionLine();
  }

  protected toLine(line: MissionTemplateLineDto): MissionLineForm {
    return toMissionLine(line);
  }

  protected override isLineValid(line: MissionLineForm): boolean {
    return !missionLineError(line);
  }

  protected fetch(): Observable<MissionTemplateResponse[]> {
    return this.client.get_mission_templates();
  }

  protected send(
    form: TemplateForm<MissionLineForm>,
    editing: MissionTemplateResponse | null,
  ): Observable<MissionTemplateResponse> {
    const body = new MissionTemplateRequest({
      name: form.name,
      lines: toMissionLineRequests(form.lines),
    });
    return editing
      ? this.client.update_mission_template(editing.id, body)
      : this.client.create_mission_template(body);
  }

  protected delete(id: number): Observable<void> {
    return this.client.delete_mission_template(id);
  }
}
