import { Component, inject, input, OnInit } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { MessageModule } from 'primeng/message';
import { ProgressBarModule } from 'primeng/progressbar';
import { ToastModule } from 'primeng/toast';

import { SurveyAnswersStepComponent } from './components/survey-answers-step.component';
import { SurveyAttendeeStepComponent } from './components/survey-attendee-step.component';
import { SurveyOrderStepComponent } from './components/survey-order-step.component';
import { PublicSurveyStore } from './public-survey.store';

/** Anonymous survey page: HelloAsso order number → attendee → answers (multi-page). */
@Component({
  selector: 'app-public-survey',
  imports: [
    ButtonModule,
    CardModule,
    MessageModule,
    ProgressBarModule,
    ToastModule,
    SurveyAnswersStepComponent,
    SurveyAttendeeStepComponent,
    SurveyOrderStepComponent,
  ],
  providers: [MessageService, PublicSurveyStore],
  templateUrl: './public-survey.component.html',
  styles: `
    .public-survey-page {
      display: flex;
      justify-content: center;
      padding: 1rem;
      min-height: 100vh;
      box-sizing: border-box;
    }
  `,
})
export class PublicSurveyComponent implements OnInit {
  readonly store = inject(PublicSurveyStore);

  /** Route parameter (component input binding). */
  readonly slug = input.required<string>();

  ngOnInit(): void {
    this.store.open(this.slug());
  }

  editAgain(): void {
    this.store.pageIndex.set(0);
    this.store.goTo('answers');
  }
}
