# PSXpert Design System & Theme Architecture

**Single Source of Truth:** [`frontend/src/theme/`](frontend/src/theme/index.css)

All UI development across the PSXpert React frontend **must** use the centralized design tokens, glassmorphism primitives, reusable component classes, and React UI primitives defined under `frontend/src/theme/` and `frontend/src/components/common/`. New pages, widgets, modals, and refactors must **never** introduce ad-hoc color hexes, arbitrary spacing/radii, custom blur values, or duplicate CSS systems.

---

## 1. Architecture Overview

The PSXpert frontend uses **Tailwind CSS v4** (`@tailwindcss/vite`) bridged directly to CSS custom properties via `@theme` and class-based dark mode (`@custom-variant dark (&:where(.dark, .dark *));`).

- **Application Entry:** `frontend/src/main.tsx` imports `frontend/src/index.css`.
- **Stylesheet Entry:** `frontend/src/index.css` contains a single `@import "./theme/index.css";`.
- **Runtime JS Bridge:** `frontend/src/theme/tokens.ts` reads live CSS custom properties from `document.documentElement` for non-DOM canvas/SVG libraries (`lightweight-charts`, SVG gauges, chart indicator overlays).

### Theme Directory Structure

```text
frontend/src/theme/
├── index.css                  # Master CSS entrypoint: Tailwind v4, tokens, glass, components, @custom-variant dark, @theme
├── glassmorphism.css          # Exact preserved translucencies, blurs, borders, specular highlights, scrims, .glass-* classes
├── utilities.css              # Inter typeface & tabular-numerals enforcement, body canvas gradient, .psx-text-gradient, scrollbar
├── tokens.ts                  # Runtime JS bridge (THEME_COLOR_FALLBACKS, readCssToken, getChartThemeTokens)
├── tokens/
│   ├── colors.css             # Core brand palette, Warm Parchment light mode, Obsidian dark mode, gradients, legacy aliases
│   ├── typography.css         # Inter font stack, type scale, weights, line heights, letter spacing, tabular numerals
│   ├── spacing.css            # 4px base grid, container widths, navbar height, card/table padding tokens
│   ├── shadows.css            # Light plum-tinted ambient shadows & dark obsidian elevation shadows
│   ├── borders.css            # Border radii scale (--radius-xs..pill) and focus ring tokens
│   └── breakpoints.css        # Viewport breakpoints (--bp-sm..2xl) & container-query thresholds
└── components/
    ├── buttons.css            # .psx-btn, .psx-btn-{primary,secondary,glass,ghost,outline,danger,pill-glass}, .glass-jade-btn
    ├── cards.css              # .psx-card, .psx-card-{elevated,interactive,header}, .psx-subtile, .psx-metric-tile, .psx-chart-frame
    ├── inputs.css             # .psx-input, .psx-search-pill
    ├── tables.css             # .psx-table, .psx-table-head, .psx-table-row
    ├── modals.css             # .psx-modal-backdrop, .psx-modal-panel
    ├── navigation.css         # .psx-navbar, .psx-nav-track, .psx-nav-pill, .psx-nav-pill-active, .glass-nav-active, .psx-tab-track
    ├── dropdowns.css          # .psx-dropdown, .psx-dropdown-item
    └── feedback.css           # .psx-badge*, .psx-alert-{warning,info,danger}, .psx-empty-state, .psx-loading-pulse
```

---

## 2. Color System (`src/theme/tokens/colors.css` & `@theme`)

PSXpert preserves two editorial financial aesthetics:
- **Light Mode (Default): Warm Parchment Glass** (`color-scheme: light`)
- **Dark Mode (`.dark` class on `<html>`): Obsidian Glass** (`color-scheme: dark`, toggled by `ThemeContext.tsx`)

### Core Brand Palette Tokens
| Token | Hex Value | Role |
| :--- | :--- | :--- |
| `--psx-warm-parchment` | `#F4EFE6` | Main light canvas background |
| `--psx-soft-ivory` | `#FFFCF6` | Soft ivory surface / glass base |
| `--psx-sandstone` | `#E7E0D5` | Secondary warm canvas / sunken fill |
| `--psx-sandstone-deep` | `#EFE8DC` | Deep sandstone gradient base |
| `--psx-charcoal` | `#252A2B` | Light mode primary text |
| `--psx-warm-gray` | `#77736C` | Light mode secondary/muted text & neutral state |
| `--psx-warm-gray-subtle` | `#969188` | Subtle muted text |
| `--psx-border-warm` | `#DDD5C9` | Standard light border & divider base |
| `--psx-deep-jade` | `#2F7D68` | Primary brand action & focus ring accent |
| `--psx-deep-jade-dark` | `#236353` | Primary hover / gradient end |
| `--psx-deep-jade-forest` | `#1F5C4C` | Active nav & deep jade gradient end |
| `--psx-deep-jade-light` | `#3DA88D` | Dark mode primary accent |
| `--psx-royal-plum` | `#694E7A` | Secondary AI accent |
| `--psx-royal-plum-dark` | `#543B63` | Secondary hover / gradient end |
| `--psx-royal-plum-light` | `#A888BF` | Dark mode secondary plum accent |
| `--psx-burnished-copper` | `#C47C4F` | Highlight / telemetry accent |
| `--psx-obsidian-canvas` | `#141718` | Dark canvas background |
| `--psx-obsidian-card` | `#1C2022` | Dark card surface |
| `--psx-obsidian-elevated` | `#252A2C` | Dark elevated container |

### Semantic Variables & Tailwind `@theme` Utilities
Use semantic Tailwind utility classes or `var(--color-*)` tokens instead of raw hex codes:

| CSS Custom Property | Light | Dark | Tailwind `@theme` Utilities |
| :--- | :--- | :--- | :--- |
| `--color-primary` | `#2F7D68` | `#3DA88D` | `bg-primary`, `text-primary`, `border-primary` |
| `--color-secondary` | `#694E7A` | `#8E6DA3` | `bg-secondary`, `text-secondary`, `border-secondary` |
| `--color-accent` | `#C47C4F` | `#DB8C5A` | `bg-accent`, `text-accent` |
| `--color-background` | `#F4EFE6` | `#141718` | `bg-bg` |
| `--color-surface` | `#FFFCF6` | `#1C2022` | `bg-surface` |
| `--color-card` | `rgba(255,252,246,0.72)` | `rgba(28,32,34,0.75)` | `bg-bg-card` |
| `--color-card-elevated` | `rgba(255,252,246,0.88)` | `rgba(37,42,44,0.88)` | `bg-bg-elevated` |
| `--color-card-subtle` | `rgba(231,224,213,0.55)` | `rgba(28,32,34,0.55)` | `bg-bg-subtle` |
| `--color-text-primary` | `#252A2B` | `#F4EFE6` | `text-fg` |
| `--color-text-secondary` | `#77736C` | `#9E988E` | `text-fg-muted` |
| `--color-text-muted` | `#969188` | `#736E66` | `text-fg-subtle` |
| `--color-border-base` | `#DDD5C9` | `rgba(221,213,201,0.16)` | `border-border` |
| `--color-divider` | `rgba(221,213,201,0.60)` | `rgba(221,213,201,0.15)` | `border-divider`, `divide-divider` |
| `--color-bullish` / `--color-success` | `#287A50` | `#34A86E` | `text-bull`, `bg-bull`, `bg-bull-bg` |
| `--color-bearish` / `--color-danger` | `#C64C4C` | `#E05C5C` | `text-bear`, `bg-bear`, `bg-bear-bg` |
| `--color-warning` | `#B88732` | `#D9A03B` | `--color-warning-bg`, `--color-warning-border` |

### Gradients
- `--gradient-primary`, `--gradient-primary-action`, `--gradient-primary-nav` (Deep Jade action & nav gradients)
- `--gradient-secondary` (Royal Plum AI bubble / toggle gradient)
- `--gradient-bullish`, `--gradient-bearish`
- `--gradient-canvas` (ambient radial lighting behind main body)

---

## 3. Preserved Glassmorphism System (`src/theme/glassmorphism.css`)

**CRITICAL RULE:** PSXpert's frosted-glass depth is an invariant of the design system. Never flatten translucent surfaces to opaque backgrounds or alter existing blur/opacity tiers.

### Preserved Surface Translucency Tokens
| Token | Light Mode Value | Dark Mode Value | Used By |
| :--- | :--- | :--- | :--- |
| `--glass-background` | `rgba(255, 252, 246, 0.72)` | `rgba(28, 32, 34, 0.75)` | `.glass-panel` |
| `--glass-bg-card` | `rgba(255, 252, 246, 0.75)` | `rgba(28, 32, 34, 0.75)` | `.glass-card`, `.psx-card` |
| `--glass-bg-elevated` | `rgba(255, 252, 246, 0.88)` | `rgba(28, 32, 34, 0.88)` | `.glass-card-elevated`, `.psx-card-elevated` |
| `--glass-bg-dropdown` | `rgba(255, 252, 246, 0.95)` | `rgba(28, 32, 34, 0.95)` | `.psx-dropdown`, `.psx-modal-panel` |
| `--glass-bg-header` | `rgba(244, 239, 230, 0.80)` | `rgba(20, 23, 24, 0.80)` | `.psx-navbar` |
| `--glass-bg-nav-track` | `rgba(255, 252, 246, 0.65)` | `rgba(28, 32, 34, 0.65)` | `.psx-nav-track`, `.glass-pill-md` |
| `--glass-bg-input` | `rgba(255, 252, 246, 0.80)` | `rgba(28, 32, 34, 0.80)` | `.psx-input`, `.psx-search-pill`, `.psx-btn-pill-glass` |
| `--glass-bg-pill` | `rgba(255, 252, 246, 0.68)` | `rgba(37, 42, 44, 0.68)` | `.glass-pill` |
| `--glass-bg-subtle` | `rgba(255, 252, 246, 0.60)` | `rgba(28, 32, 34, 0.60)` | `.glass-subtle`, `.psx-chart-frame` |
| `--glass-bg-button` | `rgba(255, 252, 246, 0.75)` | `rgba(28, 32, 34, 0.75)` | `.psx-btn-glass` |

### Preserved Blur, Border & Specular Tokens
- **Blurs:** `--glass-blur-sm` (`blur(8px)`), `--glass-blur-md` (`blur(12px)`), `--glass-blur` (`blur(16px)`), `--glass-blur-elevated` (`blur(20px)`), `--glass-blur-xl` (`blur(24px)`), `--glass-blur-modal` (`blur(40px)`)
- **Borders:** `--glass-border` (`1px solid rgba(221,213,201,0.85)` light / `0.20` dark), `--glass-border-soft` (`0.80` / `0.18`), `--glass-border-subtle` (`0.70` / `0.15`)
- **Specular Top Reflection:** `--glass-specular-highlight` (`linear-gradient(90deg, transparent, rgba(255,255,255,0.80), transparent)` light / `0.15` dark) rendered via `.glass-specular-top`
- **Scrims:** `--glass-scrim` (`rgba(0,0,0,0.45)`), `--glass-scrim-strong` (`rgba(0,0,0,0.60)`)
- **Glass Classes (`@layer components`):** `.glass-card`, `.glass-card-elevated`, `.glass-panel`, `.glass-panel-elevated`, `.glass-subtle`, `.glass-pill`, `.glass-pill-md`, `.glass-specular-top`

---

## 4. Typography (`src/theme/tokens/typography.css` & `utilities.css`)

- **Sole Typeface:** `'Inter', system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif` (enforced globally via `@layer base *` and `--font-sans` / `--font-mono`).
- **Tabular Numerals:** Financial numbers, prices, timestamps, and percentages use `.tabular-nums` or `.font-mono`, applying `font-variant-numeric: tabular-nums` and `--font-feature-tabular` (`"tnum" 1, "cv05" 1`).
- **Scale:** `--text-micro` (`10px`) up to `--text-6xl` (`60px`), weights `--font-weight-regular` (`400`) through `--font-weight-black` (`900`), line heights `--leading-tight` (`1.12`) through `--leading-relaxed` (`1.625`).

---

## 5. Spacing, Borders, Shadows & Breakpoints

- **Spacing (`tokens/spacing.css`):** 4px grid (`--space-1: 0.25rem` through `--space-12: 3rem`), max container `--container-max-width: 80rem` (`max-w-7xl`), `--navbar-height: 4rem`, card paddings (`1rem` / `1.25rem` / `1.5rem`).
- **Borders & Radii (`tokens/borders.css`):** `--radius-xs` (`4px`), `--radius-sm` (`8px`), `--radius-md` (`12px`), `--radius-card` (`16px`), `--radius-panel` (`20px`), `--radius-modal` (`24px`), `--radius-pill` (`9999px`); focus rings `--focus-ring-primary` & `--focus-ring-secondary`.
- **Shadows (`tokens/shadows.css`):** Soft plum-tinted light shadows (`--shadow-card`, `--shadow-card-elevated`, `--shadow-glass-panel`, `--shadow-dropdown`, `--shadow-modal`, `--shadow-primary`, `--shadow-secondary`) and dark mode neutral depth overrides inside `.dark`.
- **Breakpoints (`tokens/breakpoints.css`):** Viewport breakpoints `--bp-sm` (`640px`) through `--bp-2xl` (`1536px`) plus container-query thresholds `--cq-gauge-split` (`32rem`) and `--cq-announcements-split` (`34rem`).

---

## 6. Component Styling Conventions & Layering Rules

### Tailwind v4 `@layer components` Rule
Every `.psx-*` and `.glass-*` component class lives inside `@layer components { ... }` so page-level Tailwind layout/spacing utility overrides (`p-0`, `p-6`, `px-8`, `rounded-3xl`, `h-[720px]`) on `<Card>`, `<Button>`, `<Badge>`, or `<Input>` win cleanly in the CSS cascade without needing `!important`.

### React UI Primitives (`frontend/src/components/common/`)
Prefer these shared React wrappers over raw markup:
- **`<Card>`** (`Card.tsx`): uses `.psx-card`, `.psx-card-elevated`, `.psx-card-interactive`, `.glass-specular-top`. Pass `elevated`, `hoverable`, or `frosted={false}` instead of re-specifying card borders/backgrounds.
- **`<Button>`** (`Button.tsx`): uses `.psx-btn` with variants `primary` (`.psx-btn-primary`), `secondary` (`.psx-btn-secondary`), `glass` (`.psx-btn-glass`), `ghost` (`.psx-btn-ghost`), `outline` (`.psx-btn-outline`), `danger` (`.psx-btn-danger`).
- **`<Badge>`** (`Badge.tsx`): uses `.psx-badge` with variants `bull`, `bear`, `neutral`, `brand`, `plum`, `copper`, `subtle`.
- **`<Input>`** (`Input.tsx`): uses `.psx-input`.
- **`<PageHeader>`**, **`<StatCard>`**, **`<DisclaimerBanner>`**, **`<DemoBadge>`**, **`<ThemeToggle>`**: standardized layout and telemetry chrome.

### CSS Component Primitives (`src/theme/components/*.css`)
For native HTML elements (`<input>`, `<table>`, modal backdrops, nav pills, dropdown lists), apply:
- Search pills: `.psx-search-pill`
- Pill header action buttons: `.psx-btn-pill-glass`, `.glass-jade-btn`
- Data tables: `.psx-table`, `.psx-table-head`, `.psx-table-row`
- Modals: `.psx-modal-backdrop`, `.psx-modal-panel`
- Navigation & tabs: `.psx-navbar`, `.psx-nav-track`, `.psx-nav-pill`, `.psx-nav-pill-active`, `.glass-nav-active`, `.psx-tab-track`
- Dropdown menus: `.psx-dropdown`, `.psx-dropdown-item`
- Cards & sub-containers: `.psx-subtile`, `.psx-metric-tile`, `.psx-chart-frame`, `.psx-card-header`
- Alerts & loading states: `.psx-alert-warning`, `.psx-alert-info`, `.psx-alert-danger`, `.psx-empty-state`, `.psx-loading-pulse`

---

## 7. Responsive Design, Container Queries & Z-Index Layering

- **Container Queries (`@container`):** Cards placed inside multi-column grids (such as `FearGreedGauge` and `AnnouncementsCard`) **must** use `@container` sizing (`@lg:...`, `@min-[34rem]:...`) instead of assuming full viewport width, preventing SVG clipping and text collision inside side-by-side columns.
- **Popovers & Stacking Contexts:** Any parent container holding `backdrop-filter` creates a CSS stacking context. Avoid `overflow-hidden` on bars containing dropdowns (prefer `.glass-card` over `.psx-card` on toolbar containers), elevate the toolbar wrapper (`relative z-30`), and render floating menus with `.psx-dropdown z-50` so dropdowns never clip or slide underneath sibling cards.

---

## 8. Rules for Developers & AI Coding Agents

### Mandatory Pre-Work Workflow
1. **Inspect First:** Before creating or modifying any UI component, read `frontend/src/theme/index.css`, `tokens/colors.css`, `glassmorphism.css`, and `components/` to check existing tokens and classes.
2. **Use React Primitives First:** Compose UIs with `<Card>`, `<Button>`, `<Badge>`, `<Input>`, `<StatCard>`, `<PageHeader>`, and `.psx-*` / `.glass-*` classes.
3. **Use Semantic Tailwind Tokens:** Reference `text-fg`, `text-fg-muted`, `bg-surface`, `bg-bg-elevated`, `border-border`, `border-divider`, `text-primary`, `text-bull`, `text-bear` (or `var(--...)`) rather than raw color values.
4. **Canvas & Charts (`src/theme/tokens.ts`):** Pass colors into Lightweight Charts, gauges, or SVG overlays through `getChartThemeTokens(isDark)`, `readCssToken(...)`, or `THEME_COLOR_FALLBACKS`.
5. **Preserve Dark Mode:** Never rely on OS media queries; `.dark` class toggling on `document.documentElement` drives both CSS variables and Tailwind `dark:` variants.

### Prohibited Practices
- **Do NOT** hardcode UI hex colors (e.g. `#2F7D68`, `#FFFCF6`, `#1C2022`, `#DDD5C9`) in components or pages.
- **Do NOT** invent parallel glass styles (`bg-white/40 backdrop-blur-sm`) outside `glassmorphism.css`.
- **Do NOT** introduce secondary font families (`JetBrains Mono`, `Space Grotesk`, `Roboto Mono`, etc.). Inter is the single typeface across UI, numbers, and `.font-mono`.
- **Do NOT** add CSS resets or conflicting global stylesheets (`App.css` has been removed).
- **Do NOT** modify light/dark glass opacity, blur radius, or border alpha in existing surfaces when refactoring components.

### Explicitly Allowed Exceptions
- **Third-Party Brand Marks:** Multi-color partner SVG logos (such as the Google `"G"` mark in `WelcomeLandingPage.tsx`) retain their brand colors.
- **Test Contract Classes:** Existing automated test assertions (`from-[#2F7D68]` on `Navbar.tsx` active primary links and `bg-[#287A50]` on `MarketMoversTable.tsx` Gainers tab) may coexist alongside `.psx-*` token classes until the corresponding unit test selectors are refactored together.
