export type SurveyStep = 'order' | 'attendee' | 'answers' | 'done';

export interface SessionState {
  step: SurveyStep;
  orderId: string;
  attendeeId: string | null;
  pageIndex: number;
}

/** Where the respondent was, kept for the tab: a reload takes them back there. */
export class SurveySession {
  constructor(private readonly slug: string) {}

  read(): SessionState | null {
    try {
      return JSON.parse(sessionStorage.getItem(this.key) ?? 'null') as SessionState | null;
    } catch {
      this.clear();
      return null;
    }
  }

  write(state: SessionState): void {
    sessionStorage.setItem(this.key, JSON.stringify(state));
  }

  clear(): void {
    sessionStorage.removeItem(this.key);
  }

  private get key(): string {
    return `public-survey:${this.slug}`;
  }
}
