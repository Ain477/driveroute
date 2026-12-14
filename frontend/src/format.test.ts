import { describe, expect, it } from 'vitest';

import { formatResponseTime, isSearchable, money, truckSummary } from './format';

describe('money', () => {
  it('formats two decimal places with a dollar sign', () => {
    expect(money(12.5)).toBe('$12.50');
    expect(money(0)).toBe('$0.00');
  });
});

describe('formatResponseTime', () => {
  it('shows milliseconds below one second', () => {
    expect(formatResponseTime(850.4)).toBe('850 ms');
  });

  it('shows seconds from one second up', () => {
    expect(formatResponseTime(1234)).toBe('1.23 s');
  });
});

describe('truckSummary', () => {
  it('names the tank size and MPG', () => {
    expect(truckSummary('50', '10')).toContain('50-gallon truck, 10 MPG');
  });
});

describe('isSearchable', () => {
  it('accepts place names of three or more characters', () => {
    expect(isSearchable('Dallas')).toBe(true);
  });

  it('skips short input', () => {
    expect(isSearchable('Hi')).toBe(false);
  });

  it('skips coordinates', () => {
    expect(isSearchable('32.7, -96.8')).toBe(false);
    expect(isSearchable('-96.8 Dallas')).toBe(false);
  });
});
