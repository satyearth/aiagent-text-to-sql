---
name: Universal Data Agent Design System
description: Restrained, warm-neutral Operate-mode UI system for conversational data agents (Text-to-SQL Agent and Data Cleaning Agent).
colors:
  light-bg-main: "#F7F6F2"
  light-bg-sidebar: "#EFEEE9"
  light-bg-surface: "#FFFFFF"
  light-bg-elevated: "#F2F1ED"
  light-bg-hover: "#E7E5DE"
  light-bg-active-pill: "#E7E5DE"
  light-border-subtle: "#E1DFD9"
  light-border-strong: "#CECCC5"
  light-text-primary: "#171714"
  light-text-secondary: "#6B6961"
  light-text-muted: "#66645C"
  light-send-bg: "#171714"
  light-send-fg: "#FFFFFF"
  dark-bg-main: "#121210"
  dark-bg-sidebar: "#191815"
  dark-bg-surface: "#24231F"
  dark-bg-elevated: "#2D2C27"
  dark-bg-hover: "#31302B"
  dark-bg-active-pill: "#31302B"
  dark-border-subtle: "#35342F"
  dark-border-strong: "#47453E"
  dark-text-primary: "#F7F7F5"
  dark-text-secondary: "#AAA79E"
  dark-text-muted: "#8E8B82"
  dark-send-bg: "#F7F7F5"
  dark-send-fg: "#171714"
  accent-blue: "#3569A8"
  accent-orange: "#F4510B"
  accent-teal: "#16877C"
  status-success: "#16877C"
  status-warning: "#B45309"
  status-error: "#B91C1C"
  status-success-dark: "#2BB673"
  status-warning-dark: "#D97706"
  status-error-dark: "#E5484D"
typography:
  display:
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "2rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.025em"
  headline:
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  title:
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.01em"
  body:
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0em"
  label:
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "0.875rem"
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: "0em"
  metadata:
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: "0em"
  mono:
    fontFamily: 'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace'
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0em"
rounded:
  xs: "6px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  pill: "9999px"
spacing:
  space-1: "4px"
  space-2: "8px"
  space-3: "12px"
  space-4: "16px"
  space-5: "20px"
  space-6: "24px"
  space-8: "32px"
  space-10: "40px"
  space-12: "48px"
components:
  sidebar-shell:
    backgroundColor: "{colors.light-bg-sidebar}"
    width: "256px"
    padding: "0 16px"
  nav-item-selected:
    backgroundColor: "{colors.light-bg-active-pill}"
    textColor: "{colors.light-text-primary}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    height: "36px"
    padding: "0 12px"
  composer-card:
    backgroundColor: "{colors.light-bg-surface}"
    textColor: "{colors.light-text-primary}"
    rounded: "{rounded.lg}"
    padding: "12px 12px 12px 16px"
    width: "780px"
  send-button:
    backgroundColor: "{colors.light-send-bg}"
    textColor: "{colors.light-send-fg}"
    rounded: "{rounded.md}"
    size: "36px"
    height: "36px"
    width: "36px"
  mode-pill-active:
    backgroundColor: "{colors.light-bg-active-pill}"
    textColor: "{colors.light-text-primary}"
    rounded: "{rounded.pill}"
    height: "28px"
    padding: "0 12px"
  button-secondary:
    backgroundColor: "{colors.light-bg-surface}"
    textColor: "{colors.light-text-primary}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    height: "32px"
    padding: "4px 12px"
---

# Design System: Universal Data Agent UI

## Overview

**Creative North Star: "The Precision Lab Notebook"**

This design system governs conversational data-engineering and analytics agents—specifically **Text-to-SQL Agent** and **Data Cleaning Agent**—operating in **Operate mode**. Because users come to inspect schemas, query tables, clean datasets, and verify outputs, the interface prioritizes calm scannability, predictable spatial anchors, and high-contrast legibility over visual ornament.

Warm-neutral paper surfaces in Light mode and warm-charcoal surfaces in Dark mode reduce eye fatigue during long analytical sessions. Brand identity lives in disciplined typography, crisp 1px borders, tabular numerals, and restrained semantic accents rather than decorative gradients, marketing chrome, or noisy toolbars.

**Key Characteristics:**
- **Operate-mode restraint:** Fixed 4px spacing grid, uniform control heights, and monochrome action chrome so data tables, charts, and diffs carry visual weight.
- **Cross-agent portability:** A single shared shell (`256px` sidebar, left-aligned model bar, centered `740px` conversation/composer column) adapts seamlessly between SQL querying and data-cleaning workflows.
- **Progressive disclosure:** Concise answers lead; technical artifacts (generated SQL, cleaning plans, verification checks, raw sample tables) expand on demand.

---

## Colors

Warm-neutral surfaces form a three-step tonal hierarchy in both themes (`Sidebar` -> `Main Canvas` -> `Elevated Card/Composer`), paired with three purposeful data accents (`Analysis Blue`, `Peak Orange`, `Verified Teal`) reserved for charts, focus rings, and semantic status.

### Light Theme ("Warm Paper")
- **Main Workspace (`light-bg-main`, `#F7F6F2`):** Primary canvas behind conversations, empty state, and workspace chrome.
- **Sidebar Rail (`light-bg-sidebar`, `#EFEEE9`):** Subtle warm-stone tint separating navigation and dataset inventory from the main canvas.
- **Elevated Surface (`light-bg-surface`, `#FFFFFF`):** Unified composer card, search input, chart containers, table containers, KPI cells, popovers, and dialogs.
- **Subtle Elevated (`light-bg-elevated`, `#F2F1ED`):** Sticky table headers, code blocks, and secondary hover fills.
- **Hover / Selected Pill / User Bubble (`light-bg-hover` / `light-bg-active-pill`, `#E7E5DE`):** Active conversation row, active mode toggle pill, hover wash, and right-aligned user prompt bubble.
- **Borders & Dividers (`light-border-subtle`, `#E1DFD9`; `light-border-strong`, `#CECCC5`):** 1px structural dividers, card outlines, and focus/hover border escalation.
- **Text Hierarchy (`#171714` primary, `#6B6961` secondary, `#66645C` muted):** Deep ink primary copy, warm slate captions/placeholders, and accessible muted metadata (minimum 4.5:1 AA contrast on `#F7F6F2` and `#FFFFFF`).
- **Primary Action / Send (`#171714` fill, `#FFFFFF` glyph):** Monochrome high-contrast primary actions and send button.

### Dark Theme ("Warm Obsidian")
- **Main Workspace (`dark-bg-main`, `#121210`):** Deep warm-black canvas preventing harsh blue-black glare.
- **Sidebar Rail (`dark-bg-sidebar`, `#191815`):** Quiet step above the canvas to anchor navigation.
- **Elevated Surface (`dark-bg-surface`, `#24231F`):** Composer card, chart frames, tables, search input, popovers, and dialogs.
- **Subtle Elevated (`dark-bg-elevated`, `#2D2C27`):** Sticky table headers, code blocks, and inline chips.
- **Hover / Selected Pill / User Bubble (`dark-bg-hover` / `dark-bg-active-pill`, `#31302B`):** Selected nav row, active mode chip, hover wash, and user message bubble.
- **Borders & Dividers (`dark-border-subtle`, `#35342F`; `dark-border-strong`, `#47453E`):** Crisp 1px warm-graphite strokes defining card boundaries without heavy drop shadows.
- **Text Hierarchy (`#F7F7F5` primary, `#AAA79E` secondary, `#8E8B82` muted):** Soft warm-white primary text paired with neutral stone secondaries.
- **Primary Action / Send (`#F7F7F5` fill, `#171714` glyph):** High-contrast inverted monochrome action button.

### Data Visualization & Semantic Accents
- **Analysis Blue (`#3569A8`):** Default bar/line series color and keyboard `:focus-visible` outline ring.
- **Peak Orange (`#F4510B`):** Single-series peak highlight bar, outlier emphasis, or secondary comparison series.
- **Verified Teal (`#16877C`):** Secondary chart series, verified schema/cleaning pass indicators, and Light-mode success state (`#2BB673` in Dark mode).
- **Warning (`#B45309` Light / `#D97706` Dark) & Error (`#B91C1C` Light / `#E5484D` Dark):** Paired with tinted backgrounds (`#FEF9F0` / `#231E15` warn; `#FDF3F2` / `#231817` error) and matching 1px borders.

### Named Rules
**The Monochrome Chrome Rule.** Never paint navigation buttons, active tabs, or composer toggles with bright brand accents or framework default reds/greens. Reserve saturated color strictly for data visualizations, semantic alerts, and keyboard focus rings.

---

## Typography

**Primary UI Font:** `"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
**Code / SQL Font:** `ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace`

A single geometric-humanist sans family (`Inter`) with native OS fallbacks keeps headings, navigation, form controls, and dense tables visually unified even in offline environments. Numeric cells, row counts, timings, and KPIs must enable `font-variant-numeric: tabular-nums`.

### Hierarchy
- **Heading (`2rem` / `32px`, `600`, line-height `1.2`, tracking `-0.025em`):** Centered welcome headline (`"Ask your data anything."`). Scales to `1.5rem` (`24px`) on mobile (`< 640px`).
- **Section Titles (`1.125rem–1.25rem` / `18–20px`, `600`, line-height `1.3`, tracking `-0.015em`):** Assistant answer headings, dialog headers, and multi-step analysis sections.
- **Card & Brand Titles (`0.9375rem–1rem` / `15–16px`, `600`, line-height `1.4`):** Sidebar agent title (`Text-to-SQL Agent`, `Data Cleaning Agent`) and chart container titles (`15px`).
- **Body & Composer (`0.9375rem` / `15px`, `400`, line-height `1.5`):** Assistant prose (constrained to `780px` stream), welcome subtitle, user message bubbles, and multiline composer input.
- **Navigation & Controls (`0.875rem` / `14px`, `500`, line-height `1.4`):** Sidebar action rows (`New chat`, `Data sources`, `Settings`), top-bar model selector, primary/secondary buttons, and form inputs. Inactive chat history titles use `400` weight and shift to `500` when selected.
- **Metadata & Micro-Labels (`0.75rem–0.8125rem` / `12–13px`, `400`, line-height `1.4`):** Execution telemetry (`rows · ms · cached`), dataset pills, mode toggle pills (`13px` / `500` when active), table headers (`12px` / `600`), sidebar section headers (`12px` / `500`), and footer disclaimer (`12px`).
- **SQL & Technical Code (`0.8125rem` / `13px`, `400`, line-height `1.5`, monospace):** SQL query blocks, transformation previews, EXPLAIN plans, and inline code badges (`1px` subtle border, neutral elevated background).

### Named Rules
**The Fixed-Scale Rule.** Use fixed `rem`/`px` steps from the type scale rather than fluid `clamp()` sizing so sidebars, toolbars, and dense tables maintain crisp alignment across desktop monitors.

---

## Layout

The interface follows a two-pane Operate shell anchored by a fixed-width sidebar on desktop and a single centered conversation/composer rail inside the main workspace.

### Spatial Grid & Shell Measurements
- **Spacing Grid:** Strict `4px` base unit (`4, 8, 12, 16, 20, 24, 32, 40, 48px`).
- **Sidebar (`256px` width):** Fixed `256px` rail on desktop (`data-collapsed="false"`) with a `1px solid` right border (`border-subtle`). Horizontal inner padding is `16px` (`16–20px` rail range), keeping nav rows (`36px` height, `4px` vertical gap), search input (`36px` height), and the pinned bottom footer (`Settings` + `Theme switch`, `12px 16px 16px` padding, `1px` top divider) aligned cleanly. Collapsed sidebars (`data-collapsed="true"`) collapse to `0px` width at all breakpoints.
- **Top Bar:** Full workspace width, left-aligned model + provider popover selector (`36px` height, `0` extra left offset when sidebar is open; `44px` left offset when sidebar is collapsed so the expand toggle never collides).
- **Workspace Column (`740px` canonical max-width):** Empty state stage, active message stream, unified composer card, and suggestion row share the exact same `740px` max-width centered within the main pane so transitions between empty and active states never shift horizontally.
- **Empty State Anatomy:** Vertically centered stack containing:
  1. Heading (`"Ask your data anything."`) + 1-line subtitle (`"Natural language. Intelligent SQL."`)
  2. Unified composer card (`16px` radius)
  3. **When NO dataset is connected:** Single centered connection prompt (`"No data source connected — use + or Data sources to start."`). Do **not** render starter prompt chips while disconnected.
  4. **When a dataset IS connected:** Compact connected status indicator plus at most `3` relevant starter prompts (`Explore tables`, `Summarize metrics`, `Find insights`)—never duplicating composer mode controls.
  5. Pinned muted disclaimer footer (`12px`).

### Responsive Breakpoints
- **Mobile (`< 640px`):** Sidebar collapses into a slide-over drawer (`min(280px, 85vw)`). Workspace horizontal padding tightens to `12px`. Welcome heading scales to `24px`; user bubbles expand up to `90%` width; KPI strips wrap to 2 columns; composer radius tightens to `14px`.
- **Tablet (`640px – 1023px`):** Collapsible `256px` sidebar (collapsing to `0px` flex width via `[data-collapsed="true"]` so zero blank left column is reserved); workspace horizontal padding `16px`; conversation/composer column spans available width up to `780px`.
- **Desktop (`>= 1024px`):** Persistent `256px` sidebar (collapsible via header toggle); workspace horizontal padding `24px`; centered `780px` conversation and composer rail (`1280px`, `1440px`, `1920px`).

---

## Elevation & Depth

**Flat-by-default tonal layering.** Surfaces do not float on heavy drop shadows at rest. Depth comes from subtle background shifts (`Sidebar` -> `Main` -> `Surface`) and crisp `1px solid` borders.

### Shadow Vocabulary
- **Composer Card (`box-shadow`):** Light: `0 2px 10px rgba(23, 23, 20, 0.05)`; Dark: `0 2px 12px rgba(0, 0, 0, 0.30)`.
- **Floating Overlays (`[role="listbox"]`, Popovers, Menus, Tooltips):** `0 8px 28px rgba(0, 0, 0, 0.24)` paired with `1px solid border-strong` so overlays remain cleanly separated from surfaces beneath.
- **Dialogs / Modals:** Rendered in top-layer portal/backdrop with `1px solid border-strong`, `16px` corner radius, and subtle elevation (`0 12px 32px rgba(0, 0, 0, 0.22)`). Data Sources uses a compact `min(560px, 92vw)` dialog; Settings uses a `min(780px, 94vw)` dialog with a vertical left navigation rail (`AI providers`, `Data sources`, `Glossary`, `Privacy`, `Appearance`, `Advanced`).

---

## Shapes

- **`6px` (`xs`):** Inline code chips, status tags.
- **`8px` (`sm`):** Standard buttons, nav items, search input, text inputs, selectboxes, dataset pills, starter prompt chips.
- **`12px` (`md`):** Send button (`10px–12px`), KPI cards, Plotly chart containers, HTML data table wrappers, SQL code blocks, semantic alerts, popovers.
- **`16px` (`lg`):** Unified composer card, user message bubbles (`14px–16px`), modal dialogs.
- **`9999px` (`pill`):** Mode toggle pills (`Auto` / `Generate SQL`), circular attachment icon hover ring, status pulse dot, thin scrollbars (`6px`).

---

## Components

### Sidebar Navigation & States
- **Structure:** `256px` wide, `12px` horizontal padding. Brand row (`20px` stroke icon + `16px/600` agent name), primary action (`New chat`), `36px` search field, `Data sources` button, collapsible `Connected` schema/table/preview accordion, date-grouped `Chats` (with stacked `Chats` / `Today` header), and pinned footer (`Settings`, `Light/Dark mode`).
- **Context Menu (`...`):** Compact `~180px` popover displaying only `Rename` and destructive `Delete` actions; selecting either transitions into a compact rename input or delete confirmation step.
- **Nav Row States:**
  - *Default:* Transparent fill, `14px` text (`400` history / `500` primary actions), `36px` height, `8px` radius; long chat titles truncate cleanly with CSS `text-overflow: ellipsis` rather than hard string slicing.
  - *Hover:* `bg-hover` background (`120ms ease`).
  - *Selected:* `bg-active-pill` background, `500` font-weight, `text-primary`.
  - *Focus-visible:* `2px solid #3569A8`, `outline-offset: 2px`.

### Unified Composer (Cross-Agent Core Component)
- **Measurements:** Centered `740px` max-width, `16px` radius, `1px solid border-strong`, padding `6px 10px`.
- **Anatomy:**
  1. Multiline input (`15px / 400`, transparent inner border, placeholder `"Ask anything about your data"` on empty state or `"Ask a follow-up question"` in active threads).
  2. Lower toolbar (`6px` gap):
     - Attachment (`+`) icon button (`32px × 32px`).
     - Segmented mode pill track (`Auto | Generate SQL`, `bg-elevated` track with `bg-surface` active pill, `12px` / `500` weight).
     - Connected dataset pill(s) (`12px`, `8px` radius, max 3 shown + `+N` overflow badge, truncated with full-name tooltip).
     - Compact high-contrast Send button (`32px × 32px`, `8px` radius, `send-bg` / `send-fg`).

### Response Hierarchy
- **Generate SQL mode:** Concise note → clean syntax-highlighted SQL block → compact validation status → `Run SQL` (primary) + `Copy` / `Export` → collapsed `Details & checks`.
- **Auto mode:** Compact KPI card (single-value results sized to content, not full width) or insight → chart or inline table (`≤ 20` rows without chart) → compact execution metadata → `Copy` / `Export` → collapsed `SQL query` & `Details & checks`.

### Buttons & Interactive States
Every interactive button and form control supports these states consistently:
- **Default:** `32px` min-height (`36px` in sidebar/primary forms), `8px` radius, `1px solid border-subtle`, `bg-surface` (secondary) or `send-bg` (primary).
- **Hover:** Secondary shifts to `bg-elevated` + `border-strong`; Primary shifts to `opacity: 0.90`.
- **Focus-visible:** `outline: 2px solid #3569A8 !important; outline-offset: 2px !important;` (never Streamlit's default red ring). Inner composer `<textarea>` omits duplicate outlines because `.st-key-composer_card:focus-within` frames the entire composer cleanly.
- **Active (pressed):** `opacity: 0.85` (primary) or `bg-active-pill` background (`100ms ease`).
- **Disabled:** `opacity: 0.45; cursor: not-allowed; pointer-events: none;`.
- **Loading:** Inline `8px` pulse dot + live stage text (`13–14px`), disabled cleanly under `@media (prefers-reduced-motion: reduce)`.
- **Error / Invalid:** Input borders switch to `status-error` (`#B91C1C` / `#E5484D`); error banners use tinted `error-bg` + `error-border` + `Retry` button.

### Cross-Agent Reuse Contract (Text-to-SQL Agent & Data Cleaning Agent)
Both agents share 100% of shell geometry, color tokens, typography scale, spacing grid, state treatments, and overlay behavior. Only domain slots vary:
- **Brand Identity:** `20px` stroke icon + `16px / 600` agent name in sidebar header.
- **Composer Mode Toggle:** 2-option segmented pill inside the composer toolbar (`Auto | Generate SQL` for Text-to-SQL Agent; `Auto | Preview Plan` for Data Cleaning Agent).
- **Connected Context:** Schema/table inspector in Text-to-SQL; dataset quality profile in Data Cleaning.
- **Result Card:** Chart/SQL result + `SQL query` expander in Text-to-SQL; before/after diff summary + `Transformation script` expander in Data Cleaning.

---

## Do's and Don'ts

### Do:
- **Do** keep `Inter` first in the font stack (`"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`) and `tabular-nums` on all metrics, row counts, and table numbers.
- **Do** keep empty states focused: show only the single data-connection prompt when no dataset is connected, and at most 3 relevant starter prompts once data is connected.
- **Do** keep the `Auto | Generate SQL` (or agent mode) toggle exclusively inside the unified composer toolbar.
- **Do** enforce `2px solid #3569A8` `:focus-visible` outlines and `@media (prefers-reduced-motion: reduce)` fallbacks across interactive controls.
- **Do** use `[data-collapsed="true"]` / `[data-collapsed="false"]`, `[data-selected="true"]`, and `button[data-testid="stPopoverButton"]` selectors matching Streamlit's actual DOM rather than stale attributes.

### Don't:
- **Don't** duplicate `"Generate SQL"` actions as external quick-suggestion chips or secondary toolbar buttons outside the composer.
- **Don't** show clickable starter prompt chips that fail with a "connect data first" error when no dataset is connected.
- **Don't** hard-slice chat titles (`title[:24]`) or override primary button inner `<p>` text colors inside dialogs.
- **Don't** leak framework default dark/red/green styles into File Uploader dropzones, Checkboxes, Radios, Code blocks, or Light-mode theme portals.
