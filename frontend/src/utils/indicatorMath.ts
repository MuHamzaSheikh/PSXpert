/**
 * PSXpert Technical Indicator Math Engine
 * Computes exact mathematical indicators across price series with configurable parameters.
 * Supports on-the-fly dynamic additions, updates, and removals without reloading page.
 */

export interface ActiveIndicator {
  id: string; // e.g. "RSI_14", "SMA_20", "BB_20_2"
  name: string; // "RSI" | "SMA" | "EMA" | "MACD" | "BB" | "STOCH" | "ATR" | "OBV"
  category: 'Trend' | 'Momentum' | 'Volatility' | 'Volume';
  params: Record<string, number>;
  color?: string;
  isOverlay: boolean; // true if drawn on main price scale, false if separate sub-pane
}

export interface IndicatorDataPoint {
  time: string;
  value?: number;
  // For multi-line indicators like Bollinger Bands or MACD
  upper?: number;
  middle?: number;
  lower?: number;
  macd?: number;
  signal?: number;
  hist?: number;
  k?: number;
  d?: number;
}

export interface CandleData {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

// 1. Simple Moving Average (SMA)
export function calculateSMA(candles: CandleData[], period: number = 20): IndicatorDataPoint[] {
  const result: IndicatorDataPoint[] = [];
  for (let i = 0; i < candles.length; i++) {
    if (i < period - 1) continue;
    let sum = 0;
    for (let j = 0; j < period; j++) {
      sum += candles[i - j].close;
    }
    result.push({
      time: candles[i].time,
      value: Math.round((sum / period) * 100) / 100,
    });
  }
  return result;
}

// 2. Exponential Moving Average (EMA)
export function calculateEMA(candles: CandleData[], period: number = 20): IndicatorDataPoint[] {
  if (candles.length === 0) return [];
  const result: IndicatorDataPoint[] = [];
  const k = 2 / (period + 1);
  let prevEma = candles[0].close;

  for (let i = 0; i < candles.length; i++) {
    const close = candles[i].close;
    const currentEma = i === 0 ? close : close * k + prevEma * (1 - k);
    prevEma = currentEma;
    if (i >= period - 1) {
      result.push({
        time: candles[i].time,
        value: Math.round(currentEma * 100) / 100,
      });
    }
  }
  return result;
}

// 3. Relative Strength Index (RSI - Wilder's Smoothing)
export function calculateRSI(candles: CandleData[], period: number = 14): IndicatorDataPoint[] {
  if (candles.length < period + 1) return [];
  const result: IndicatorDataPoint[] = [];

  let gains = 0;
  let losses = 0;

  for (let i = 1; i <= period; i++) {
    const diff = candles[i].close - candles[i - 1].close;
    if (diff >= 0) gains += diff;
    else losses -= diff;
  }

  let avgGain = gains / period;
  let avgLoss = losses / period;

  let rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
  let rsi = 100 - 100 / (1 + rs);

  result.push({
    time: candles[period].time,
    value: Math.round(rsi * 100) / 100,
  });

  for (let i = period + 1; i < candles.length; i++) {
    const diff = candles[i].close - candles[i - 1].close;
    const gain = diff > 0 ? diff : 0;
    const loss = diff < 0 ? -diff : 0;

    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;

    rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
    rsi = 100 - 100 / (1 + rs);

    result.push({
      time: candles[i].time,
      value: Math.round(rsi * 100) / 100,
    });
  }
  return result;
}

// 4. Bollinger Bands (BB)
export function calculateBollingerBands(
  candles: CandleData[],
  period: number = 20,
  stdDevMultiplier: number = 2
): IndicatorDataPoint[] {
  const result: IndicatorDataPoint[] = [];
  for (let i = 0; i < candles.length; i++) {
    if (i < period - 1) continue;

    let sum = 0;
    for (let j = 0; j < period; j++) {
      sum += candles[i - j].close;
    }
    const mean = sum / period;

    let variance = 0;
    for (let j = 0; j < period; j++) {
      variance += Math.pow(candles[i - j].close - mean, 2);
    }
    const stdDev = Math.sqrt(variance / period);

    const upper = mean + stdDevMultiplier * stdDev;
    const lower = mean - stdDevMultiplier * stdDev;

    result.push({
      time: candles[i].time,
      middle: Math.round(mean * 100) / 100,
      upper: Math.round(upper * 100) / 100,
      lower: Math.round(lower * 100) / 100,
      value: Math.round(mean * 100) / 100,
    });
  }
  return result;
}

// 5. MACD (Moving Average Convergence Divergence)
export function calculateMACD(
  candles: CandleData[],
  fastPeriod: number = 12,
  slowPeriod: number = 26,
  signalPeriod: number = 9
): IndicatorDataPoint[] {
  if (candles.length < slowPeriod) return [];

  const fastEma = calculateEMA(candles, fastPeriod);
  const slowEma = calculateEMA(candles, slowPeriod);

  const slowMap = new Map<string, number>();
  slowEma.forEach(p => slowMap.set(p.time, p.value!));

  const macdLinePoints: { time: string; macd: number }[] = [];
  fastEma.forEach(p => {
    if (slowMap.has(p.time)) {
      macdLinePoints.push({
        time: p.time,
        macd: Math.round((p.value! - slowMap.get(p.time)!) * 100) / 100,
      });
    }
  });

  // Calculate signal line as EMA of macd line
  const k = 2 / (signalPeriod + 1);
  let prevSignal = macdLinePoints[0]?.macd || 0;
  const result: IndicatorDataPoint[] = [];

  for (let i = 0; i < macdLinePoints.length; i++) {
    const currentMacd = macdLinePoints[i].macd;
    const signal = i === 0 ? currentMacd : currentMacd * k + prevSignal * (1 - k);
    prevSignal = signal;

    if (i >= signalPeriod - 1) {
      const hist = currentMacd - signal;
      result.push({
        time: macdLinePoints[i].time,
        macd: currentMacd,
        signal: Math.round(signal * 100) / 100,
        hist: Math.round(hist * 100) / 100,
        value: currentMacd,
      });
    }
  }
  return result;
}

// 6. Stochastic Oscillator (%K, %D)
export function calculateStochastic(
  candles: CandleData[],
  kPeriod: number = 14,
  dPeriod: number = 3
): IndicatorDataPoint[] {
  const result: IndicatorDataPoint[] = [];
  const rawK: { time: string; k: number }[] = [];

  for (let i = 0; i < candles.length; i++) {
    if (i < kPeriod - 1) continue;
    let highestHigh = -Infinity;
    let lowestLow = Infinity;

    for (let j = 0; j < kPeriod; j++) {
      highestHigh = Math.max(highestHigh, candles[i - j].high);
      lowestLow = Math.min(lowestLow, candles[i - j].low);
    }

    const currentClose = candles[i].close;
    const range = highestHigh - lowestLow;
    const k = range === 0 ? 50 : ((currentClose - lowestLow) / range) * 100;
    rawK.push({ time: candles[i].time, k: Math.round(k * 100) / 100 });
  }

  for (let i = 0; i < rawK.length; i++) {
    if (i < dPeriod - 1) continue;
    let sumK = 0;
    for (let j = 0; j < dPeriod; j++) {
      sumK += rawK[i - j].k;
    }
    const d = sumK / dPeriod;
    result.push({
      time: rawK[i].time,
      k: rawK[i].k,
      d: Math.round(d * 100) / 100,
      value: rawK[i].k,
    });
  }
  return result;
}

// 7. On-Balance Volume (OBV)
export function calculateOBV(candles: CandleData[]): IndicatorDataPoint[] {
  if (candles.length === 0) return [];
  const result: IndicatorDataPoint[] = [];
  let obv = 0;

  result.push({ time: candles[0].time, value: obv });

  for (let i = 1; i < candles.length; i++) {
    if (candles[i].close > candles[i - 1].close) {
      obv += candles[i].volume;
    } else if (candles[i].close < candles[i - 1].close) {
      obv -= candles[i].volume;
    }
    result.push({
      time: candles[i].time,
      value: obv,
    });
  }
  return result;
}

// 8. Average True Range (ATR)
export function calculateATR(candles: CandleData[], period: number = 14): IndicatorDataPoint[] {
  if (candles.length < 2) return [];
  const trueRanges: { time: string; tr: number }[] = [];

  for (let i = 1; i < candles.length; i++) {
    const high = candles[i].high;
    const low = candles[i].low;
    const prevClose = candles[i - 1].close;
    const tr = Math.max(high - low, Math.abs(high - prevClose), Math.abs(low - prevClose));
    trueRanges.push({ time: candles[i].time, tr });
  }

  if (trueRanges.length < period) return [];

  let atr = trueRanges.slice(0, period).reduce((sum, item) => sum + item.tr, 0) / period;
  const result: IndicatorDataPoint[] = [{ time: trueRanges[period - 1].time, value: Math.round(atr * 100) / 100 }];

  for (let i = period; i < trueRanges.length; i++) {
    atr = (atr * (period - 1) + trueRanges[i].tr) / period;
    result.push({
      time: trueRanges[i].time,
      value: Math.round(atr * 100) / 100,
    });
  }
  return result;
}
