/**
 * PSXpert Runtime Theme Tokens
 * Canvas/charting libraries (lightweight-charts, SVG renderers) read raw color values in JS.
 * These helpers pull live CSS custom properties from `:root` / `.dark` so JS charts always
 * follow `src/theme/tokens/colors.css` as the single source of truth.
 */

export const THEME_COLOR_FALLBACKS = {
  jade: '#2F7D68',
  jadeDark: '#236353',
  jadeLight: '#3DA88D',
  plum: '#694E7A',
  copper: '#C47C4F',
  bull: '#287A50',
  bear: '#C64C4C',
  warning: '#B88732',
  neutral: '#77736C',
  textLight: '#77736C',
  textDark: '#9E988E',
  borderLight: 'rgba(221, 213, 201, 0.8)',
  borderDark: 'rgba(221, 213, 201, 0.15)',
  gridLight: 'rgba(37, 42, 43, 0.05)',
  gridDark: 'rgba(221, 213, 201, 0.05)',
  bullVolume: 'rgba(40, 122, 80, 0.35)',
  bearVolume: 'rgba(198, 76, 76, 0.35)',
  indicators: {
    palette: ['#2F7D68', '#694E7A', '#3B82F6', '#EC4899', '#F59E0B', '#10B981', '#06B6D4'],
    bbBand: '#3B82F6',
    bbMid: '#93C5FD',
    rsi: '#A855F7',
    macd: '#3B82F6',
    macdSignal: '#F97316',
    macdHist: '#10B981',
    macdHistBull: 'rgba(16, 185, 129, 0.6)',
    macdHistBear: 'rgba(244, 63, 94, 0.6)',
    stochK: '#06B6D4',
    stochD: '#EC4899',
    obv: '#10B981',
    atr: '#F59E0B',
  },
  gauge: ['#f43f5e', '#fb923c', '#facc15', '#34d399', '#238989'] as const,
} as const;

export function readCssToken(varName: string, fallback: string): string {
  if (typeof window === 'undefined' || typeof document === 'undefined') return fallback;
  const val = getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
  return val || fallback;
}

export function getChartThemeTokens(isDark: boolean) {
  return {
    fontFamily: readCssToken('--font-family-base', "'Inter', -apple-system, BlinkMacSystemFont, sans-serif"),
    textColor: isDark
      ? readCssToken('--psx-dark-muted', THEME_COLOR_FALLBACKS.textDark)
      : readCssToken('--psx-warm-gray', THEME_COLOR_FALLBACKS.textLight),
    gridColor: isDark ? THEME_COLOR_FALLBACKS.gridDark : THEME_COLOR_FALLBACKS.gridLight,
    borderColor: isDark ? THEME_COLOR_FALLBACKS.borderDark : THEME_COLOR_FALLBACKS.borderLight,
    crosshairColor: readCssToken('--psx-deep-jade', THEME_COLOR_FALLBACKS.jade),
    upColor: readCssToken('--color-bullish', THEME_COLOR_FALLBACKS.bull),
    downColor: readCssToken('--color-bearish', THEME_COLOR_FALLBACKS.bear),
    neutralColor: readCssToken('--color-warning', THEME_COLOR_FALLBACKS.warning),
    volumeColor: readCssToken('--psx-deep-jade', THEME_COLOR_FALLBACKS.jade),
    plumColor: readCssToken('--psx-royal-plum', THEME_COLOR_FALLBACKS.plum),
    bullVolumeColor: THEME_COLOR_FALLBACKS.bullVolume,
    bearVolumeColor: THEME_COLOR_FALLBACKS.bearVolume,
  };
}
