# PSXpert Frontend Design Specification

> **Canonical Reference:** The complete design system architecture, CSS custom properties, exact glassmorphism specifications, component conventions, and AI/developer rules are maintained in root [`DESIGN_SYSTEM.md`](../DESIGN_SYSTEM.md) and implemented under [`src/theme/`](src/theme/index.css).

## Quick Summary

- **Aesthetic:** *Warm Parchment Glass* (Light Mode default) & *Obsidian Glass* (Dark Mode via `.dark` class).
- **Primary Brand Accent:** Deep Jade (`#2F7D68` light / `#3DA88D` dark) via `primary` / `var(--color-primary)`.
- **Secondary AI Accent:** Royal Plum (`#694E7A` light / `#8E6DA3` dark) via `secondary` / `var(--color-secondary)`.
- **Market Semantics:** Bullish (`#287A50` light / `#34A86E` dark), Bearish (`#C64C4C` light / `#E05C5C` dark), Warning (`#B88732` light / `#D9A03B` dark).
- **Typography:** Single-typeface **Inter** everywhere with tabular numerals (`.tabular-nums`, `.font-mono`).
- **Rule for Changes:** Never invent standalone styles or hardcoded hexes in components; update or consume [`src/theme/`](src/theme/index.css) and `src/theme/tokens.ts`. See [`../DESIGN_SYSTEM.md`](../DESIGN_SYSTEM.md) before modifying any UI.
