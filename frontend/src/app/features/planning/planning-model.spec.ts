import { describe, expect, it } from 'vitest';
import {
  AssignmentResponse,
  MissionResponse,
  PlanningMemberResponse,
} from '../../core/api/api-client';
import {
  membersToOffer,
  missionSpan,
  parseTime,
  personColor,
  planningConflicts,
  seriesShifts,
} from './planning-model';

const DAY = '2026-10-30';
const NEXT_DAY = '2026-10-31';

let lastId = 0;

/** A mission with these people on it. */
function mission(
  day: string | undefined,
  start: string | undefined,
  end: string | undefined,
  userIds: string[] = ['ana'],
): MissionResponse {
  const id = ++lastId;
  return new MissionResponse({
    id,
    title: `Mission ${id}`,
    department_id: undefined,
    day,
    start,
    end,
    place: '',
    people_needed: undefined,
    note: '',
    assignments: userIds.map(
      (userId) => new AssignmentResponse({ user_id: userId, name: `Name of ${userId}`, note: '' }),
    ),
  });
}

describe('parseTime', () => {
  it.each([
    ['9', '09:00'],
    ['9h', '09:00'],
    ['9h30', '09:30'],
    ['930', '09:30'],
    [' 21:30 ', '21:30'],
    ['Midi', '12:00'],
    ['minuit', '00:00'],
    ['', ''],
  ])('reads "%s" as "%s"', (typed, time) => {
    expect(parseTime(typed)).toBe(time);
  });

  it.each(['24h', '9h60', 'soir', '12345'])('refuses "%s"', (typed) => {
    expect(parseTime(typed)).toBeNull();
  });
});

describe('seriesShifts', () => {
  it('cuts a period into equal shifts', () => {
    expect(seriesShifts('14:00', '18:00', 60)).toEqual({ count: 4, lastMinutes: 60 });
  });

  it('shortens the last shift when the period does not divide', () => {
    expect(seriesShifts('14:00', '16:30', 60)).toEqual({ count: 3, lastMinutes: 30 });
  });

  it('goes past midnight', () => {
    expect(seriesShifts('22:00', '02:00', 60)).toEqual({ count: 4, lastMinutes: 60 });
  });

  it('lasts a whole day when it ends at its start', () => {
    expect(seriesShifts('10:00', '10:00', 360)).toEqual({ count: 4, lastMinutes: 360 });
  });
});

describe('planningConflicts', () => {
  it('tells both missions about the overlap', () => {
    const bar = mission(DAY, '14:00', '18:00');
    const door = mission(DAY, '17:00', '19:00');

    const conflicts = planningConflicts([bar, door]);

    expect([...conflicts.keys()]).toEqual([bar.id, door.id]);
    expect(conflicts.get(bar.id)).toEqual([
      { userId: 'ana', name: 'Name of ana', others: `${door.title} (17:00 – 19:00)` },
    ]);
  });

  it('sees an overlap after midnight, which belongs to the night of the chosen day', () => {
    const evening = mission(DAY, '22:00', '02:00');
    const night = mission(DAY, '01:00', '03:00');
    expect(planningConflicts([evening, night]).size).toBe(2);
  });

  it('sees a night that runs into the missions of the next day', () => {
    const night = mission(DAY, '22:00', '08:00');
    const morning = mission(NEXT_DAY, '07:00', '09:00');
    expect(planningConflicts([night, morning]).size).toBe(2);
  });

  it.each([
    ['one ends when the other starts', mission(DAY, '16:00', '18:00')],
    ['they are on different days', mission(NEXT_DAY, '14:00', '16:00')],
    ['they have different people', mission(DAY, '14:00', '16:00', ['tom'])],
    ['one has no end', mission(DAY, '14:00', undefined)],
  ])('finds none when %s', (_reason, other) => {
    expect(planningConflicts([mission(DAY, '14:00', '16:00'), other]).size).toBe(0);
  });
});

describe('membersToOffer', () => {
  const members = ['Anne-Marie Philippe', 'Inès Roche', 'Philippe Morel'].map(
    (name) => new PlanningMemberResponse({ user_id: name, name }),
  );
  const names = (query: string, assigned: string[] = []) =>
    membersToOffer(query, members, new Set(assigned)).map((member) => member.name);

  it('offers everyone who is not on it yet', () => {
    expect(names('', ['Inès Roche'])).toEqual(['Anne-Marie Philippe', 'Philippe Morel']);
  });

  it('puts the names that start with what was typed first, accents aside', () => {
    expect(names('phil')).toEqual(['Philippe Morel', 'Anne-Marie Philippe']);
    expect(names('ines')).toEqual(['Inès Roche']);
  });

  it('never offers to add someone who is not a member', () => {
    expect(names('Jadou')).toEqual([]);
  });
});

describe('missionSpan', () => {
  it('puts a start before 05:00 in the following calendar day', () => {
    expect(missionSpan(mission(DAY, '01:00', '03:00'), DAY)).toEqual({
      start: new Date(2026, 9, 31, 1),
      end: new Date(2026, 9, 31, 3),
    });
  });

  it('ends the next day when it goes past midnight', () => {
    expect(missionSpan(mission(DAY, '22:00', '02:00'), DAY)).toEqual({
      start: new Date(2026, 9, 30, 22),
      end: new Date(2026, 9, 31, 2),
    });
  });

  it('takes the whole day of the edition, night included, when nothing is said', () => {
    expect(missionSpan(mission(undefined, undefined, undefined), DAY)).toEqual({
      start: new Date(2026, 9, 30),
      end: new Date(2026, 9, 31, 5),
    });
  });
});

describe('personColor', () => {
  const ids = Array.from({ length: 200 }, () => crypto.randomUUID());

  it('is always the same for someone', () => {
    expect(ids.map(personColor)).toEqual(ids.map(personColor));
  });

  it('uses every colour', () => {
    expect(new Set(ids.map(personColor)).size).toBe(8);
  });
});
