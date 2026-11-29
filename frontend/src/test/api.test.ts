import { describe, it, expect } from 'vitest';
import { api } from '../api/client';

describe('Frontend API Client & Contract Verification', () => {
  it('Requirement: getMarketSummary returns structured market indices and breadth', async () => {
    const res = await api.getMarketSummary();
    expect(res).toBeDefined();
    expect(res.data).toBeDefined();
    expect(typeof res.data.close).toBe('number');
  });

  it('Requirement: getStocks returns valid PSX equity list', async () => {
    const res = await api.getStocks(undefined, undefined, 10);
    expect(res).toBeDefined();
    expect(Array.isArray(res.data)).toBe(true);
    expect(res.data.length).toBeGreaterThan(0);
    expect(res.data[0]).toHaveProperty('symbol');
    expect(res.data[0]).toHaveProperty('company_name');
  });

  it('Requirement: getOHLCV returns candlestick array with valid numeric OHLC values', async () => {
    const res = await api.getOHLCV('OGDC', 30);
    expect(res).toBeDefined();
    expect(res.data).toBeDefined();
    expect(res.data.symbol).toBe('OGDC');
    expect(Array.isArray(res.data.candles)).toBe(true);
    if (res.data.candles.length > 0) {
      const c = res.data.candles[0];
      expect(typeof c.open).toBe('number');
      expect(typeof c.high).toBe('number');
      expect(typeof c.low).toBe('number');
      expect(typeof c.close).toBe('number');
    }
  });

  it('Requirement: getDisconfirmationAnalysis returns historical comparable periods and regime', async () => {
    const res = await api.getDisconfirmationAnalysis('OGDC', 5);
    expect(res).toBeDefined();
    expect(res.data).toBeDefined();
    expect(res.data.symbol).toBe('OGDC');
    expect(res.data.final_validation_result).toBeDefined();
    expect(res.data.current_market_regime).toBeDefined();
    expect(Array.isArray(res.data.historical_comparable_periods)).toBe(true);
  });
});
