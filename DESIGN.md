---
name: TidyCore Fluent Workspace
colors:
  light:
    primary: "#005FB8"
    primary-hover: "#0055A6"
    canvas: "#F9F9F9"
    navigation: "#F3F3F3"
    surface: "#FFFFFF"
    detail: "#FAFAFA"
    ink: "#1B1B1B"
    muted: "#616161"
    border: "#E5E5E5"
    selection: "#E5F1FB"
    success: "#0F6B3B"
    error: "#A4262C"
    warning: "#775B00"
  dark:
    primary: "#4CC2FF"
    primary-hover: "#47B1E8"
    primary-ink: "#0B1620"
    canvas: "#202020"
    navigation: "#1C1C1C"
    surface: "#2B2B2B"
    detail: "#252525"
    ink: "#F3F3F3"
    muted: "#B8B8B8"
    border: "#3A3A3A"
    selection: "#1F3B57"
    success: "#6CCB5F"
    error: "#FF99A4"
    warning: "#FCE100"
typography:
  title: {fontFamily: Segoe UI Variable, fontSize: 28px, fontWeight: 600}
  heading: {fontFamily: Segoe UI Variable, fontSize: 18px, fontWeight: 600}
  body: {fontFamily: Segoe UI, fontSize: 14px, fontWeight: 400}
  caption: {fontFamily: Segoe UI, fontSize: 12px, fontWeight: 400}
  value: {fontFamily: Segoe UI Variable, fontSize: 28px, fontWeight: 600}
rounded: {control: 4px, navigation: 6px, surface: 8px, status: 12px}
spacing: {xs: 4px, sm: 8px, md: 16px, lg: 24px, xl: 32px}
components:
  button-primary: {backgroundColor: "{colors.light.primary}", textColor: "{colors.light.surface}", rounded: "{rounded.control}", height: 36px}
  navigation-selected: {backgroundColor: "#E5E5E5", textColor: "{colors.light.ink}", rounded: "{rounded.navigation}"}
  content-surface: {backgroundColor: "{colors.light.surface}", rounded: "{rounded.surface}", padding: 16px}
---

# TidyCore Fluent Workspace

## Overview
Windows 11 / Fluent is the user-selected reference for v2.2. Adapt Microsoft's
navigation, typography and layering guidance to existing Qt Widgets. Keep native
window chrome, dialogs, keyboard behavior and the Python/Qt implementation.
This is a Fluent-inspired solid-surface design, not a claim of native WinUI or Mica.

## Colors
Warm neutral navigation beside a near-white workspace in Light mode, and layered
charcoal surfaces in Dark mode. The default Appearance preference (`system`)
follows Windows `AppsUseLightTheme`, with explicit `light` and `dark` overrides
and DWM dark titlebar synchronization (`DWMWA_USE_IMMERSIVE_DARK_MODE`).
Blue identifies the primary action, focus and selected navigation marker; green
is reserved for completed activity, amber for attention/review states, and red
for actual errors. Status always has words; color is supplementary. Disabled
controls must look disabled.

## Typography
Segoe UI Variable / Segoe UI, with OS font fallback. Use the Windows type ramp:
28px page title, 18px section heading, 14px controls/body, 12px metadata. Fluent
system glyphs accompany meaningful controls; labels remain readable without icons.

## Layout
220px navigation pane with a compact icon/wordmark header, flat navigation rows,
selected accent marker and quiet bottom actions. Content has 24px margins.
Activity has a title/status command row, watched-folder surface, compact inline
real statistics and one dominant history surface. Avoid a grid of metric cards.
Default window 1160×800; retain the 860×600 minimum with scrolling and elision.
At shorter heights, hide the secondary metrics strip so selected history rows
and Undo retain usable space. Path details stay on two elided lines with full tooltips.

## Elevation & Depth
Establish hierarchy with tonal layers, hairline borders and restrained rounding.
Do not simulate acrylic with gradients, wallpaper or expensive blur. No decorative
drop shadows. Windows provides the native outer frame and window corners.

## Shapes
4px controls, 6px selected navigation rows, 8px main surfaces. Small status badges
have rounded ends to distinguish state metadata from actions.

## Components
Activity history is searchable and filterable across its latest 200 persisted rows,
with left-aligned table headers matching cell content. File glyphs, readable
timestamps and theme-aware state badges support scanning. Selection reveals
original/destination paths, quick **Reveal** (Explorer) and **Copy path** actions,
and a single content-checked **Undo move** action. The watched-folder surface
supports **Open**, **Change folder**, and drag-and-drop directory selection.
An unobtrusive banner notifies when a newer stable release is available.
Statistics count journal operations minus undo, not a live inventory; label them
as recorded moves. Folder moves count as one. Empty results distinguish no history
from no search matches. Session messages live in a collapsible activity log;
errors open it automatically. Never substitute fabricated data or progress.

Settings separates General, File type rules and Ignored items into tabs using
flat card surfaces instead of heavy group-box borders. General includes an
Appearance selector (`Follow Windows`, `Light`, `Dark`) and warns when Windows
Startup Apps has disabled TidyCore in `StartupApproved\Run`. Ignored items
includes a **Restored (undo) exclusions** card so users can inspect and remove
persistent undo exclusions. Keep the folder field wide, options labeled, and Save
outside scrolling. Rule actions are visible and keyboard reachable, with invalid
selections disabled. About shows version, creator, storage location, the release
check result, a verified installer download action when available, and a link
to the official downloads. Keep the optional startup check in General Settings.

## Do's and Don'ts
Startup settings separately control Windows sign-in, initial window visibility
and automatic watching. Keep these native checkbox controls in General Settings,
within the existing scroll area. Explain next-launch behavior and retain visible
setup/recovery when a target or tray is unavailable. Do not hide a running instance
when the user saves settings; apply visibility on the next launch.

Do keep first launch paused and require a deliberate target. Do inspect source
and the packaged EXE, ordinary/125% scaling, minimum sizing, focus and empty/error
states. Don't hide file-operation risks behind decoration, imply that journal
counts are a live disk census, or restore an unsafe auto-updater for appearance.

## References
- [Microsoft navigation guidance](https://learn.microsoft.com/en-us/windows/apps/design/controls/navigationview)
- [Windows typography](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/typography)
- [Windows layering](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/layering)
