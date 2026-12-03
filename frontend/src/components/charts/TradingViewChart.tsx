import React, { useEffect, useRef, useState, useMemo } from 'react';
import {
  createChart,
  createSeriesMarkers,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  ColorType,
  IChartApi,
  ISeriesApi,
  Time,
} from 'lightweight-charts';
import { useTheme } from '@/context/ThemeContext';
import { getChartThemeTokens, THEME_COLOR_FALLBACKS } from '@/theme/tokens';
import { Candle, Pattern } from '@/types';
import {
  ActiveIndicator,
  CandleData,
  calculateSMA,
  calculateEMA,
  calculateRSI,
  calculateBollingerBands,
  calculateMACD,
  calculateStochastic,
  calculateOBV,
  calculateATR,
} from '@/utils/indicatorMath';
import { Sparkles, Eye, EyeOff, Layers, Sliders, X } from 'lucide-react';

interface TradingViewChartProps {
  candles: Candle[];
  patterns?: Pattern[];
  selectedDate?: string | null;
  symbol?: string;
  height?: number;
  showVolume?: boolean;
  showEMAs?: boolean;
  activeIndicators?: ActiveIndicator[];
  onRemoveIndicator?: (id: string) => void;
  timeframe?: string;
  timeframeOptions?: string[];
  onTimeframeChange?: (tf: string) => void;
}

export const TradingViewChart: React.FC<TradingViewChartProps> = ({
  candles,
  patterns = [],
  selectedDate = null,
  symbol = 'SELECT',
  height = 440,
  showVolume = true,
  activeIndicators = [],
  onRemoveIndicator,
  timeframe = 'ALL',
  timeframeOptions = ['1D', '5D', '1M', '3M', '6M', '1Y', 'ALL'],
  onTimeframeChange,
}) => {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const subChartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const subChartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null);

  const { theme } = useTheme();
  const [internalTimeframe, setInternalTimeframe] = useState(timeframe);
  const [hoveredCandle, setHoveredCandle] = useState<Candle | null>(null);
  const [showPatternMarkers, setShowPatternMarkers] = useState(false);

  const isDark = theme === 'dark';
  const effectiveTimeframe = onTimeframeChange ? timeframe : internalTimeframe;

  // Filter candles based on active timeframe
  const filteredCandles = useMemo(() => {
    if (!candles || candles.length === 0) return [];
    if (effectiveTimeframe === 'ALL') return candles;

    const countMap: Record<string, number> = {
      '1D': 1,
      '5D': 5,
      '1W': 5,
      '1M': 22,
      '3M': 66,
      '6M': 130,
      '1Y': 252,
      '5Y': 1260,
    };
    const count = countMap[effectiveTimeframe] || candles.length;
    return candles.slice(-count);
  }, [candles, effectiveTimeframe]);

  // Separate indicators into Overlay (drawn on price) vs Sub-pane (drawn below)
  const overlayIndicators = useMemo(
    () => activeIndicators.filter(i => i.isOverlay),
    [activeIndicators]
  );
  const subIndicators = useMemo(
    () => activeIndicators.filter(i => !i.isOverlay),
    [activeIndicators]
  );

  // Setup Main Price Chart
  useEffect(() => {
    if (!chartContainerRef.current) return;

    const container = chartContainerRef.current;
    container.innerHTML = '';

    const t = getChartThemeTokens(isDark);

    const chart = createChart(container, {
      width: container.clientWidth,
      height: subIndicators.length > 0 ? height * 0.72 : height,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: t.textColor,
        fontFamily: t.fontFamily,
      },
      grid: {
        vertLines: { color: t.gridColor },
        horzLines: { color: t.gridColor },
      },
      crosshair: {
        mode: 1,
        vertLine: {
          color: t.crosshairColor,
          width: 1,
          style: 2,
          labelBackgroundColor: t.crosshairColor,
        },
        horzLine: {
          color: t.crosshairColor,
          width: 1,
          style: 2,
          labelBackgroundColor: t.crosshairColor,
        },
      },
      rightPriceScale: {
        borderColor: t.borderColor,
        scaleMargins: {
          top: 0.1,
          bottom: showVolume ? 0.22 : 0.1,
        },
      },
      timeScale: {
        borderColor: t.borderColor,
        timeVisible: true,
        secondsVisible: false,
      },
    });

    chartRef.current = chart;

    // 1. Candlestick series
    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: t.upColor,
      downColor: t.downColor,
      borderVisible: true,
      borderColor: t.upColor,
      borderUpColor: t.upColor,
      borderDownColor: t.downColor,
      wickUpColor: t.upColor,
      wickDownColor: t.downColor,
    });
    candleSeriesRef.current = candleSeries;

    // 2. Volume series
    let volumeSeries: ISeriesApi<'Histogram'> | null = null;
    if (showVolume) {
      volumeSeries = chart.addSeries(HistogramSeries, {
        color: t.volumeColor,
        priceFormat: { type: 'volume' },
        priceScaleId: '',
      });
      volumeSeries.priceScale().applyOptions({
        scaleMargins: { top: 0.82, bottom: 0 },
      });
    }

    if (filteredCandles.length > 0) {
      const formattedCandles = filteredCandles.map(c => ({
        time: c.time as Time,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }));
      candleSeries.setData(formattedCandles);

      if (volumeSeries) {
        const volumeData = filteredCandles.map(c => ({
          time: c.time as Time,
          value: c.volume,
          color: c.close >= c.open ? t.bullVolumeColor : t.bearVolumeColor,
        }));
        volumeSeries.setData(volumeData);
      }

      // Dynamic Main Overlay Indicators (SMA, EMA, Bollinger Bands)
      const candleDataForMath: CandleData[] = filteredCandles.map(c => ({
        time: c.time,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
        volume: c.volume,
      }));

      overlayIndicators.forEach(ind => {
        if (ind.name === 'SMA') {
          const period = ind.params.period || 20;
          const smaData = calculateSMA(candleDataForMath, period);
          const lineSeries = chart.addSeries(LineSeries, {
            color: ind.color || t.volumeColor,
            lineWidth: 2,
            title: `SMA ${period}`,
          });
          lineSeries.setData(smaData.map(d => ({ time: d.time as Time, value: d.value! })));
        } else if (ind.name === 'EMA') {
          const period = ind.params.period || 20;
          const emaData = calculateEMA(candleDataForMath, period);
          const lineSeries = chart.addSeries(LineSeries, {
            color: ind.color || t.plumColor,
            lineWidth: 2,
            title: `EMA ${period}`,
          });
          lineSeries.setData(emaData.map(d => ({ time: d.time as Time, value: d.value! })));
        } else if (ind.name === 'BB') {
          const period = ind.params.period || 20;
          const std = ind.params.std || 2;
          const bbData = calculateBollingerBands(candleDataForMath, period, std);

          const upperSeries = chart.addSeries(LineSeries, {
            color: THEME_COLOR_FALLBACKS.indicators.bbBand,
            lineWidth: 1,
            lineStyle: 2,
            title: `BB Upper (${period}, ${std})`,
          });
          const midSeries = chart.addSeries(LineSeries, {
            color: THEME_COLOR_FALLBACKS.indicators.bbMid,
            lineWidth: 1,
            title: `BB Mid`,
          });
          const lowerSeries = chart.addSeries(LineSeries, {
            color: THEME_COLOR_FALLBACKS.indicators.bbBand,
            lineWidth: 1,
            lineStyle: 2,
            title: `BB Lower`,
          });

          upperSeries.setData(bbData.map(d => ({ time: d.time as Time, value: d.upper! })));
          midSeries.setData(bbData.map(d => ({ time: d.time as Time, value: d.middle! })));
          lowerSeries.setData(bbData.map(d => ({ time: d.time as Time, value: d.lower! })));
        }
      });

      chart.timeScale().fitContent();
      setHoveredCandle(filteredCandles[filteredCandles.length - 1]);
    }

    // Subscribe to crosshair move
    chart.subscribeCrosshairMove(param => {
      if (!param || !param.time || !param.seriesData) {
        if (filteredCandles.length > 0) setHoveredCandle(filteredCandles[filteredCandles.length - 1]);
        return;
      }
      const data = param.seriesData.get(candleSeries);
      if (data) {
        const match = filteredCandles.find(c => c.time === (param.time as string));
        if (match) setHoveredCandle(match);
      }
    });

    const handleResize = () => {
      if (container && chart) {
        chart.applyOptions({ width: container.clientWidth });
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [filteredCandles, isDark, showVolume, overlayIndicators, subIndicators.length, height]);

  // Setup Sub-Pane Chart for Momentum & Oscillator Indicators (RSI, MACD, STOCH, OBV, ATR)
  useEffect(() => {
    if (!subChartContainerRef.current || subIndicators.length === 0) return;

    const container = subChartContainerRef.current;
    container.innerHTML = '';

    const t = getChartThemeTokens(isDark);

    const subChart = createChart(container, {
      width: container.clientWidth,
      height: Math.max(120, height * 0.28),
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: t.textColor,
        fontFamily: t.fontFamily,
      },
      grid: {
        vertLines: { color: t.gridColor },
        horzLines: { color: t.gridColor },
      },
      rightPriceScale: {
        borderColor: t.borderColor,
      },
      timeScale: {
        borderColor: t.borderColor,
        timeVisible: true,
      },
    });

    subChartRef.current = subChart;

    const candleDataForMath: CandleData[] = filteredCandles.map(c => ({
      time: c.time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
      volume: c.volume,
    }));

    const { indicators } = THEME_COLOR_FALLBACKS;
    subIndicators.forEach(ind => {
      if (ind.name === 'RSI') {
        const period = ind.params.period || 14;
        const rsiData = calculateRSI(candleDataForMath, period);
        const rsiLine = subChart.addSeries(LineSeries, {
          color: ind.color || indicators.rsi,
          lineWidth: 2,
          title: `RSI (${period})`,
        });
        rsiLine.setData(rsiData.map(d => ({ time: d.time as Time, value: d.value! })));
      } else if (ind.name === 'MACD') {
        const fast = ind.params.fast || 12;
        const slow = ind.params.slow || 26;
        const sig = ind.params.signal || 9;
        const macdData = calculateMACD(candleDataForMath, fast, slow, sig);

        const macdLine = subChart.addSeries(LineSeries, {
          color: indicators.macd,
          lineWidth: 2,
          title: `MACD (${fast},${slow})`,
        });
        const sigLine = subChart.addSeries(LineSeries, {
          color: indicators.macdSignal,
          lineWidth: 1,
          title: `Signal (${sig})`,
        });
        const histSeries = subChart.addSeries(HistogramSeries, {
          color: indicators.macdHist,
          title: `Hist`,
        });

        macdLine.setData(macdData.map(d => ({ time: d.time as Time, value: d.macd! })));
        sigLine.setData(macdData.map(d => ({ time: d.time as Time, value: d.signal! })));
        histSeries.setData(
          macdData.map(d => ({
            time: d.time as Time,
            value: d.hist!,
            color: d.hist! >= 0 ? indicators.macdHistBull : indicators.macdHistBear,
          }))
        );
      } else if (ind.name === 'STOCH') {
        const k = ind.params.k || 14;
        const d = ind.params.d || 3;
        const stochData = calculateStochastic(candleDataForMath, k, d);
        const kLine = subChart.addSeries(LineSeries, {
          color: indicators.stochK,
          lineWidth: 2,
          title: `%K (${k})`,
        });
        const dLine = subChart.addSeries(LineSeries, {
          color: indicators.stochD,
          lineWidth: 1,
          title: `%D (${d})`,
        });
        kLine.setData(stochData.map(p => ({ time: p.time as Time, value: p.k! })));
        dLine.setData(stochData.map(p => ({ time: p.time as Time, value: p.d! })));
      } else if (ind.name === 'OBV') {
        const obvData = calculateOBV(candleDataForMath);
        const obvLine = subChart.addSeries(LineSeries, {
          color: indicators.obv,
          lineWidth: 2,
          title: `OBV`,
        });
        obvLine.setData(obvData.map(p => ({ time: p.time as Time, value: p.value! })));
      } else if (ind.name === 'ATR') {
        const period = ind.params.period || 14;
        const atrData = calculateATR(candleDataForMath, period);
        const atrLine = subChart.addSeries(LineSeries, {
          color: indicators.atr,
          lineWidth: 2,
          title: `ATR (${period})`,
        });
        atrLine.setData(atrData.map(p => ({ time: p.time as Time, value: p.value! })));
      }
    });

    subChart.timeScale().fitContent();

    const handleResize = () => {
      if (container && subChart) {
        subChart.applyOptions({ width: container.clientWidth });
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      subChart.remove();
    };
  }, [filteredCandles, isDark, subIndicators, height]);

  const handleTfClick = (tf: string) => {
    if (onTimeframeChange) {
      onTimeframeChange(tf);
    } else {
      setInternalTimeframe(tf);
    }
  };

  return (
    <div className="flex flex-col h-full space-y-2">
      {/* Top Chart Toolbar with Timeframe Controls & Active Indicator Badges */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-1">
        {/* Timeframe selector */}
        <div className="psx-tab-track text-xs flex-wrap">
          {timeframeOptions.map(tf => (
            <button
              key={tf}
              onClick={() => handleTfClick(tf)}
              className={`px-2.5 py-0.5 rounded-full font-bold text-[11px] transition-all cursor-pointer ${
                effectiveTimeframe === tf
                  ? 'psx-nav-pill-active text-white shadow-xs'
                  : 'text-fg-muted hover:text-fg'
              }`}
            >
              {tf}
            </button>
          ))}
        </div>

        {/* OHLCV Live HUD Bar */}
        {hoveredCandle && (
          <div className="flex items-center gap-3 text-[11px] font-mono text-fg-muted overflow-x-auto">
            <span className="text-fg-subtle">{hoveredCandle.time}</span>
            <span>O: <strong className="text-fg">{hoveredCandle.open?.toFixed(2)}</strong></span>
            <span>H: <strong className="text-bull">{hoveredCandle.high?.toFixed(2)}</strong></span>
            <span>L: <strong className="text-bear">{hoveredCandle.low?.toFixed(2)}</strong></span>
            <span>C: <strong className="text-fg">{hoveredCandle.close?.toFixed(2)}</strong></span>
            <span>V: <strong className="text-fg">{(hoveredCandle.volume / 1000).toFixed(0)}k</strong></span>
          </div>
        )}
      </div>

      {/* Active Indicator Badges (Interactive removal & inspection) */}
      {activeIndicators.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 px-1">
          <span className="text-[10px] font-bold uppercase tracking-wider text-fg-muted flex items-center gap-1">
            <Layers className="w-3 h-3 text-primary" />
            <span>Active Indicators:</span>
          </span>
          {activeIndicators.map(ind => (
            <span
              key={ind.id}
              className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-surface/90 border border-border text-fg shadow-xs"
            >
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: ind.color || THEME_COLOR_FALLBACKS.jade }} />
              <span>
                {ind.name}
                {Object.keys(ind.params).length > 0 && ` (${Object.values(ind.params).join(',')})`}
              </span>
              {onRemoveIndicator && (
                <button
                  onClick={() => onRemoveIndicator(ind.id)}
                  className="hover:text-rose-500 transition-colors p-0.5"
                  title={`Remove ${ind.name}`}
                >
                  <X className="w-3 h-3" />
                </button>
              )}
            </span>
          ))}
        </div>
      )}

      {/* Main Candlestick Chart Viewport */}
      <div className="psx-chart-frame w-full">
        <div ref={chartContainerRef} className="w-full" />
      </div>

      {/* Sub-Pane Indicator Chart Viewport (Rendered when sub-indicators active) */}
      {subIndicators.length > 0 && (
        <div className="psx-chart-frame w-full mt-2">
          <div className="absolute top-2 left-3 z-10 text-[10px] font-bold font-mono text-fg-muted">
            {subIndicators.map(s => s.name).join(' / ')} Oscillator Pane
          </div>
          <div ref={subChartContainerRef} className="w-full" />
        </div>
      )}
    </div>
  );
};
