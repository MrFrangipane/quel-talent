import { describe, expect, it } from 'vitest';
import { dayAt, daysBeforeOf, parseDayOffset, shortcutRows } from './day-offset';

describe('parseDayOffset', () => {
  it('counts the days before the event, and after it as negative', () => {
    expect(parseDayOffset('20', 'before')).toBe(20);
    expect(parseDayOffset(' 20 ', 'after')).toBe(-20);
  });

  it('gives the day of the event in both directions', () => {
    expect(parseDayOffset('0', 'before')).toBe(0);
    expect(parseDayOffset('0', 'after')).toBe(0);
  });

  it('refuses what the API would refuse', () => {
    expect(parseDayOffset('365', 'after')).toBe(-365);
    for (const typed of ['', '366', '-3', '1.5', 'J-7']) {
      expect(parseDayOffset(typed, 'before')).toBeNull();
    }
  });
});

describe('daysBeforeOf', () => {
  it('is the opposite of dayAt, also when the clocks change', () => {
    const eventDay = new Date(2025, 3, 1); // two days after the change of 30 March 2025
    for (const days of [400, 60, 3, 2, 1, 0, -1, -30, -250]) {
      expect(daysBeforeOf(eventDay, dayAt(eventDay, days))).toBe(days);
    }
  });
});

describe('shortcutRows', () => {
  it('splits the days around the event, without empty rows', () => {
    expect(shortcutRows([7, 1, 0, -1, -7]).map((row) => row.days)).toEqual([[7], [1, 0, -1], [-7]]);
    expect(shortcutRows([1, 0]).map((row) => row.days)).toEqual([[1, 0]]);
  });
});
