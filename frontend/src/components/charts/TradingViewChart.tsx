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
      '1M': 22,
      '3M': 66,
      '6M': 130,
      '1Y': 252,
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

    const chart = createChart(container, {
      width: container.clientWidth,
      height: subIndicators.length > 0 ? height * 0.72 : height,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: isDark ? '#9E988E' : '#77736C',
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif",
      },
      grid: {
        vertLines: { color: isDark ? 'rgba(221, 213, 201, 0.05)' : 'rgba(37, 42, 43, 0.05)' },
        horzLines: { color: isDark ? 'rgba(221, 213, 201, 0.05)' : 'rgba(37, 42, 43, 0.05)' },
      },
      crosshair: {
        mode: 1,
        vertLine: {
          color: '#2F7D68',
          width: 1,
          style: 2,
          labelBackgroundColor: '#2F7D68',
        },
        horzLine: {
          color: '#2F7D68',
          width: 1,
          style: 2,
          labelBackgroundColor: '#2F7D68',
        },
      },
      rightPriceScale: {
        borderColor: isDark ? 'rgba(221, 213, 201, 0.15)' : 'rgba(221, 213, 201, 0.8)',
        scaleMargins: {
          top: 0.1,
          bottom: showVolume ? 0.22 : 0.1,
        },
      },
      timeScale: {
        borderColor: isDark ? 'rgba(221, 213, 201, 0.15)' : 'rgba(221, 213, 201, 0.8)',
        timeVisible: true,
        secondsVisible: false,
      },
    });

    chartRef.current = chart;

    // 1. Candlestick series
    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#287A50',
      downColor: '#C64C4C',
      borderVisible: true,
      borderColor: '#287A50',
      borderUpColor: '#287A50',
      borderDownColor: '#C64C4C',
      wickUpColor: '#287A50',
      wickDownColor: '#C64C4C',
    });
    candleSeriesRef.current = candleSeries;

    // 2. Volume series
    let volumeSeries: ISeriesApi<'Histogram'> | null = null;
    if (showVolume) {
      volumeSeries = chart.addSeries(HistogramSeries, {
        color: '#2F7D68',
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
          color: c.close >= c.open ? 'rgba(40, 122, 80, 0.35)' : 'rgba(198, 76, 76, 0.35)',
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
            color: ind.color || '#2F7D68',
            lineWidth: 2,
            title: `SMA ${period}`,
          });
          lineSeries.setData(smaData.map(d => ({ time: d.time as Time, value: d.value! })));
        } else if (ind.name === 'EMA') {
          const period = ind.params.period || 20;
          const emaData = calculateEMA(candleDataForMath, period);
          const lineSeries = chart.addSeries(LineSeries, {
            color: ind.color || '#694E7A',
            lineWidth: 2,
            title: `EMA ${period}`,
          });
          lineSeries.setData(emaData.map(d => ({ time: d.time as Time, value: d.value! })));
        } else if (ind.name === 'BB') {
          const period = ind.params.period || 20;
          const std = ind.params.std || 2;
          const bbData = calculateBollingerBands(candleDataForMath, period, std);

          const upperSeries = chart.addSeries(LineSeries, {
            color: '#3B82F6',
            lineWidth: 1,
            lineStyle: 2,
            title: `BB Upper (${period}, ${std})`,
          });
          const midSeries = chart.addSeries(LineSeries, {
            color: '#93C5FD',
            lineWidth: 1,
            title: `BB Mid`,
          });
          const lowerSeries = chart.addSeries(LineSeries, {
            color: '#3B82F6',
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

    const subChart = createChart(container, {
      width: container.clientWidth,
      height: Math.max(120, height * 0.28),
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: isDark ? '#9E988E' : '#77736C',
        fontFamily: "'Inter', sans-serif",
      },
      grid: {
        vertLines: { color: isDark ? 'rgba(221, 213, 201, 0.05)' : 'rgba(37, 42, 43, 0.05)' },
        horzLines: { color: isDark ? 'rgba(221, 213, 201, 0.05)' : 'rgba(37, 42, 43, 0.05)' },
      },
      rightPriceScale: {
        borderColor: isDark ? 'rgba(221, 213, 201, 0.15)' : 'rgba(221, 213, 201, 0.8)',
      },
      timeScale: {
        borderColor: isDark ? 'rgba(221, 213, 201, 0.15)' : 'rgba(221, 213, 201, 0.8)',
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

    subIndicators.forEach(ind => {
      if (ind.name === 'RSI') {
        const period = ind.params.period || 14;
        const rsiData = calculateRSI(candleDataForMath, period);
        const rsiLine = subChart.addSeries(LineSeries, {
          color: ind.color || '#A855F7',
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
          color: '#3B82F6',
          lineWidth: 2,
          title: `MACD (${fast},${slow})`,
        });
        const sigLine = subChart.addSeries(LineSeries, {
          color: '#F97316',
          lineWidth: 1,
          title: `Signal (${sig})`,
        });
        const histSeries = subChart.addSeries(HistogramSeries, {
          color: '#10B981',
          title: `Hist`,
        });

        macdLine.setData(macdData.map(d => ({ time: d.time as Time, value: d.macd! })));
        sigLine.setData(macdData.map(d => ({ time: d.time as Time, value: d.signal! })));
        histSeries.setData(
          macdData.map(d => ({
            time: d.time as Time,
            value: d.hist!,
            color: d.hist! >= 0 ? 'rgba(16, 185, 129, 0.6)' : 'rgba(244, 63, 94, 0.6)',
          }))
        );
      } else if (ind.name === 'STOCH') {
        const k = ind.params.k || 14;
        const d = ind.params.d || 3;
        const stochData = calculateStochastic(candleDataForMath, k, d);
        const kLine = subChart.addSeries(LineSeries, {
          color: '#06B6D4',
          lineWidth: 2,
          title: `%K (${k})`,
        });
        const dLine = subChart.addSeries(LineSeries, {
          color: '#EC4899',
          lineWidth: 1,
          title: `%D (${d})`,
        });
        kLine.setData(stochData.map(p => ({ time: p.time as Time, value: p.k! })));
        dLine.setData(stochData.map(p => ({ time: p.time as Time, value: p.d! })));
      } else if (ind.name === 'OBV') {
        const obvData = calculateOBV(candleDataForMath);
        const obvLine = subChart.addSeries(LineSeries, {
          color: '#10B981',
          lineWidth: 2,
          title: `OBV`,
        });
        obvLine.setData(obvData.map(p => ({ time: p.time as Time, value: p.value! })));
      } else if (ind.name === 'ATR') {
        const period = ind.params.period || 14;
        const atrData = calculateATR(candleDataForMath, period);
        const atrLine = subChart.addSeries(LineSeries, {
          color: '#F59E0B',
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
        <div className="flex items-center gap-1 p-1 rounded-full bg-[#E7E0D5]/60 dark:bg-[#252A2C]/60 border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20 text-xs">
          {['1D', '5D', '1M', '3M', '6M', '1Y', 'ALL'].map(tf => (
            <button
              key={tf}
              onClick={() => handleTfClick(tf)}
              className={`px-2.5 py-0.5 rounded-full font-bold text-[11px] transition-all cursor-pointer ${
                effectiveTimeframe === tf
                  ? 'bg-gradient-to-r from-[#2F7D68] to-[#1F5C4C] text-white shadow-xs'
                  : 'text-[#77736C] dark:text-[#9E988E] hover:text-[#252A2B] dark:hover:text-[#F4EFE6]'
              }`}
            >
              {tf}
            </button>
          ))}
        </div>

        {/* OHLCV Live HUD Bar */}
        {hoveredCandle && (
          <div className="flex items-center gap-3 text-[11px] font-mono text-[#77736C] dark:text-[#9E988E] overflow-x-auto">
            <span>O: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{hoveredCandle.open?.toFixed(2)}</strong></span>
            <span>H: <strong className="text-[#287A50]">{hoveredCandle.high?.toFixed(2)}</strong></span>
            <span>L: <strong className="text-[#C64C4C]">{hoveredCandle.low?.toFixed(2)}</strong></span>
            <span>C: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{hoveredCandle.close?.toFixed(2)}</strong></span>
            <span>V: <strong className="text-[#252A2B] dark:text-[#F4EFE6]">{(hoveredCandle.volume / 1000).toFixed(0)}k</strong></span>
          </div>
        )}
      </div>

      {/* Active Indicator Badges (Interactive removal & inspection) */}
      {activeIndicators.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 px-1">
          <span className="text-[10px] font-bold uppercase tracking-wider text-[#77736C] dark:text-[#9E988E] flex items-center gap-1">
            <Layers className="w-3 h-3 text-[#2F7D68]" />
            <span>Active Indicators:</span>
          </span>
          {activeIndicators.map(ind => (
            <span
              key={ind.id}
              className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#FFFCF6]/90 dark:bg-[#1C2022]/90 border border-[#DDD5C9] dark:border-[#DDD5C9]/25 text-[#252A2B] dark:text-[#F4EFE6] shadow-xs"
            >
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: ind.color || '#2F7D68' }} />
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
      <div className="relative w-full rounded-2xl overflow-hidden border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20 bg-[#FFFCF6]/60 dark:bg-[#1C2022]/60 backdrop-blur-md">
        <div ref={chartContainerRef} className="w-full" />
      </div>

      {/* Sub-Pane Indicator Chart Viewport (Rendered when sub-indicators active) */}
      {subIndicators.length > 0 && (
        <div className="relative w-full rounded-2xl overflow-hidden border border-[#DDD5C9]/80 dark:border-[#DDD5C9]/20 bg-[#FFFCF6]/60 dark:bg-[#1C2022]/60 backdrop-blur-md mt-2">
          <div className="absolute top-2 left-3 z-10 text-[10px] font-bold font-mono text-[#77736C] dark:text-[#9E988E]">
            {subIndicators.map(s => s.name).join(' / ')} Oscillator Pane
          </div>
          <div ref={subChartContainerRef} className="w-full" />
        </div>
      )}
    </div>
  );
};
