import { ActiveIndicator } from '@/utils/indicatorMath';
import { THEME_COLOR_FALLBACKS } from '@/theme/tokens';

export interface ChartAction {
  type: 'ADD_INDICATOR' | 'REMOVE_INDICATOR' | 'MODIFY_INDICATOR' | 'CLEAR_INDICATORS' | 'NONE';
  indicatorsToAdd?: ActiveIndicator[];
  indicatorIdToRemove?: string;
  modifiedIndicator?: {
    id: string;
    params: Record<string, number>;
  };
  explanation: string;
}

const { indicators } = THEME_COLOR_FALLBACKS;

/**
 * Robust Natural Language Chart Instruction Interpreter.
 * Extracts intent, indicator types, and parameters safely without arbitrary code execution.
 */
export function interpretChartInstruction(
  input: string,
  currentIndicators: ActiveIndicator[],
  symbol: string
): ChartAction {
  const text = input.toLowerCase().trim();

  // 1. Clear / Reset instructions
  if (text.includes('clear all') || text.includes('remove all indicators') || text.includes('reset chart')) {
    return {
      type: 'CLEAR_INDICATORS',
      explanation: `Cleared all technical indicators from the ${symbol} chart.`,
    };
  }

  // 2. Remove instructions
  if (text.includes('remove') || text.includes('delete') || text.includes('hide')) {
    if (text.includes('rsi')) {
      const match = currentIndicators.find(i => i.name === 'RSI');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed RSI indicator from ${symbol} chart.`,
        };
      }
    }
    if (text.includes('macd')) {
      const match = currentIndicators.find(i => i.name === 'MACD');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed MACD indicator from ${symbol} chart.`,
        };
      }
    }
    if (text.includes('bollinger') || text.includes('bb')) {
      const match = currentIndicators.find(i => i.name === 'BB');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed Bollinger Bands from ${symbol} chart.`,
        };
      }
    }
    if (text.includes('sma') || text.includes('simple moving average')) {
      const match = currentIndicators.find(i => i.name === 'SMA');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed SMA from ${symbol} chart.`,
        };
      }
    }
    if (text.includes('ema') || text.includes('exponential moving average')) {
      const match = currentIndicators.find(i => i.name === 'EMA');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed EMA from ${symbol} chart.`,
        };
      }
    }
    if (text.includes('stoch') || text.includes('stochastic')) {
      const match = currentIndicators.find(i => i.name === 'STOCH');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed Stochastic Oscillator from ${symbol} chart.`,
        };
      }
    }
    if (text.includes('obv')) {
      const match = currentIndicators.find(i => i.name === 'OBV');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed OBV from ${symbol} chart.`,
        };
      }
    }
    if (text.includes('atr')) {
      const match = currentIndicators.find(i => i.name === 'ATR');
      if (match) {
        return {
          type: 'REMOVE_INDICATOR',
          indicatorIdToRemove: match.id,
          explanation: `Removed ATR from ${symbol} chart.`,
        };
      }
    }
  }

  // 3. Parameter Modification instructions (e.g., "change rsi period to 21")
  if (text.includes('change') || text.includes('set') || text.includes('update')) {
    const periodMatch = text.match(/period (?:to )?(\d+)/) || text.match(/(\d+)[\s-]?period/);
    const parsedPeriod = periodMatch ? parseInt(periodMatch[1], 10) : null;

    if (text.includes('rsi') && parsedPeriod) {
      const existing = currentIndicators.find(i => i.name === 'RSI');
      if (existing) {
        return {
          type: 'MODIFY_INDICATOR',
          modifiedIndicator: {
            id: existing.id,
            params: { period: parsedPeriod },
          },
          explanation: `Updated RSI period to **${parsedPeriod}** on the ${symbol} chart.`,
        };
      }
    }

    if (text.includes('sma') && parsedPeriod) {
      const existing = currentIndicators.find(i => i.name === 'SMA');
      if (existing) {
        return {
          type: 'MODIFY_INDICATOR',
          modifiedIndicator: {
            id: existing.id,
            params: { period: parsedPeriod },
          },
          explanation: `Updated SMA period to **${parsedPeriod}** on the ${symbol} chart.`,
        };
      }
    }

    if (text.includes('ema') && parsedPeriod) {
      const existing = currentIndicators.find(i => i.name === 'EMA');
      if (existing) {
        return {
          type: 'MODIFY_INDICATOR',
          modifiedIndicator: {
            id: existing.id,
            params: { period: parsedPeriod },
          },
          explanation: `Updated EMA period to **${parsedPeriod}** on the ${symbol} chart.`,
        };
      }
    }
  }

  // 4. Add Indicator instructions (e.g. "add rsi and macd", "show bollinger bands")
  const toAdd: ActiveIndicator[] = [];

  // RSI detection
  if (text.includes('rsi') && !currentIndicators.some(i => i.name === 'RSI')) {
    const periodMatch = text.match(/rsi.*?(\d+)/);
    const period = periodMatch ? parseInt(periodMatch[1], 10) : 14;
    toAdd.push({
      id: `RSI_${period}_${Date.now()}`,
      name: 'RSI',
      category: 'Momentum',
      params: { period },
      color: indicators.rsi,
      isOverlay: false,
    });
  }

  // MACD detection
  if (text.includes('macd') && !currentIndicators.some(i => i.name === 'MACD')) {
    toAdd.push({
      id: `MACD_12_26_9_${Date.now()}`,
      name: 'MACD',
      category: 'Trend',
      params: { fast: 12, slow: 26, signal: 9 },
      color: indicators.macd,
      isOverlay: false,
    });
  }

  // Bollinger Bands detection
  if (
    (text.includes('bollinger') || text.includes('bb')) &&
    !currentIndicators.some(i => i.name === 'BB')
  ) {
    toAdd.push({
      id: `BB_20_2_${Date.now()}`,
      name: 'BB',
      category: 'Volatility',
      params: { period: 20, std: 2 },
      color: indicators.bbBand,
      isOverlay: true,
    });
  }

  // SMA detection
  if (
    (text.includes('sma') || text.includes('simple moving average')) &&
    !currentIndicators.some(i => i.name === 'SMA')
  ) {
    const periodMatch = text.match(/sma.*?(\d+)/) || text.match(/(\d+)[\s-]?day sma/);
    const period = periodMatch ? parseInt(periodMatch[1], 10) : 20;
    toAdd.push({
      id: `SMA_${period}_${Date.now()}`,
      name: 'SMA',
      category: 'Trend',
      params: { period },
      color: THEME_COLOR_FALLBACKS.jade,
      isOverlay: true,
    });
  }

  // EMA detection
  if (
    (text.includes('ema') || text.includes('exponential moving average')) &&
    !currentIndicators.some(i => i.name === 'EMA')
  ) {
    const periodMatch = text.match(/ema.*?(\d+)/) || text.match(/(\d+)[\s-]?day ema/);
    const period = periodMatch ? parseInt(periodMatch[1], 10) : 50;
    toAdd.push({
      id: `EMA_${period}_${Date.now()}`,
      name: 'EMA',
      category: 'Trend',
      params: { period },
      color: THEME_COLOR_FALLBACKS.plum,
      isOverlay: true,
    });
  }

  // Stochastic Oscillator detection
  if (
    (text.includes('stochastic') || text.includes('stoch')) &&
    !currentIndicators.some(i => i.name === 'STOCH')
  ) {
    toAdd.push({
      id: `STOCH_14_3_${Date.now()}`,
      name: 'STOCH',
      category: 'Momentum',
      params: { k: 14, d: 3 },
      color: indicators.stochK,
      isOverlay: false,
    });
  }

  // OBV detection
  if (text.includes('obv') && !currentIndicators.some(i => i.name === 'OBV')) {
    toAdd.push({
      id: `OBV_${Date.now()}`,
      name: 'OBV',
      category: 'Volume',
      params: {},
      color: indicators.obv,
      isOverlay: false,
    });
  }

  // ATR detection
  if (text.includes('atr') && !currentIndicators.some(i => i.name === 'ATR')) {
    toAdd.push({
      id: `ATR_14_${Date.now()}`,
      name: 'ATR',
      category: 'Volatility',
      params: { period: 14 },
      color: indicators.atr,
      isOverlay: false,
    });
  }

  if (toAdd.length > 0) {
    const names = toAdd.map(a => a.name).join(' and ');
    return {
      type: 'ADD_INDICATOR',
      indicatorsToAdd: toAdd,
      explanation: `Dynamically plotted **${names}** on the running ${symbol} chart.`,
    };
  }

  return {
    type: 'NONE',
    explanation: '',
  };
}
