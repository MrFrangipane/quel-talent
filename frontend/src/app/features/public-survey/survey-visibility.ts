import {
  SurveyDefinition,
  SurveyQuestion,
  SurveyQuestionType,
  SurveyVisibleIf,
  SurveyVisibleIfOperator,
} from '../../core/api/api-client';

/**
 * Same rules as the backend (`surveys/domain/services/visibility.py`): the server drops answers
 * to questions that are not visible, so both sides must agree.
 */
export type Answers = Record<string, unknown>;

const MAX_CONDITION_DEPTH = 16;

export function allQuestions(definition: SurveyDefinition): SurveyQuestion[] {
  return definition.pages.flatMap((page) => page.questions ?? []);
}

function emptyAnswer(question: SurveyQuestion | undefined): unknown {
  if (
    question?.type === SurveyQuestionType.Checkboxes ||
    question?.type === SurveyQuestionType.Rank
  ) {
    return [];
  }
  if (question?.type === SurveyQuestionType.Boolean) return false;
  return '';
}

export function isConditionMet(
  definition: SurveyDefinition,
  condition: SurveyVisibleIf | undefined,
  answers: Answers,
  depth = 0,
): boolean {
  if (!condition) return true;
  if (depth > MAX_CONDITION_DEPTH) return false;
  const referenced = allQuestions(definition).find(
    (question) => question.key === condition.question_key,
  );
  const answer =
    referenced?.visible_if && !isConditionMet(definition, referenced.visible_if, answers, depth + 1)
      ? emptyAnswer(referenced)
      : (answers[condition.question_key] ?? emptyAnswer(referenced));

  switch (condition.operator) {
    case SurveyVisibleIfOperator.Equals:
      return answer === condition.value;
    case SurveyVisibleIfOperator.Not_equals:
      return answer !== condition.value;
    case SurveyVisibleIfOperator.Contains:
      if (Array.isArray(answer)) return answer.includes(condition.value);
      if (typeof answer === 'string') return answer.includes(String(condition.value ?? ''));
      return false;
    case SurveyVisibleIfOperator.Is_true:
      return answer === true;
    case SurveyVisibleIfOperator.Is_false:
      return answer === false;
    default:
      return false;
  }
}

export function isAnswered(question: SurveyQuestion, answer: unknown): boolean {
  if (question.type === SurveyQuestionType.Boolean) return answer === true || answer === false;
  if (Array.isArray(answer)) return answer.length > 0;
  return answer !== undefined && answer !== null && String(answer).trim() !== '';
}

/** Rank questions always hold every option (definition order until the respondent reorders). */
export function withRankDefaults(definition: SurveyDefinition, answers: Answers): Answers {
  for (const question of allQuestions(definition)) {
    if (question.type !== SurveyQuestionType.Rank) continue;
    const values = (question.options ?? []).map((option) => option.value);
    const current = Array.isArray(answers[question.key]) ? (answers[question.key] as string[]) : [];
    const ranked = current.filter((value) => values.includes(value));
    answers[question.key] = [...ranked, ...values.filter((value) => !ranked.includes(value))];
  }
  return answers;
}
