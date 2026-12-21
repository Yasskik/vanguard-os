# Private Bank look (Direction A) in the real VANGUARD OS app

Yamen chose Direction A, "Private Bank", on 21 Dec 2026. This folder records that look
applied to the Level 01 shell. It is a checkpoint only; no level is marked accepted.

## What changed
- `src/vanguard/presentation/theme.py`: Private Bank light tokens (ivory #FBF8F1, white surfaces,
  burgundy #781D35, brass #C9A24D used sparingly) and a dark variant (deep burgundy/charcoal
  surfaces, rose accent). Flat colours only, no gradients or shadows. Small chevron icons for the
  tab scroll buttons and the workspace drop-down are drawn locally.
- `src/vanguard/presentation/shell.py`: framed V monogram, serif wordmark, burgundy-and-brass
  double rule, quiet SAMPLE MODE label, centred context row, left panel and Inspector restyled,
  custom tab bar that draws the burgundy active tab and PLANNED tags (tabs partly scrolled out
  of view are not drawn, so no cut-off labels), left-panel delegate that draws PLANNED tags,
  status bar, and a compact layout for narrow windows.
- `src/vanguard/presentation/overview.py`: serif heading, health label, sample/real note, four
  symmetrical KPI tiles (2x2 on narrow content), cards "Workspace details" and "Storage health".
- Fonts: Libre Baskerville added to `src/vanguard/assets/fonts/` with `FONT-NOTICES.txt`;
  Inter, JetBrains Mono and IBM Plex Sans Arabic were already bundled. All are SIL OFL 1.1,
  loaded from the package with QFontDatabase. No network at runtime.
- No domain, storage, migration or financial code changed. Level 02 not started.

## Screenshots (real PySide6 app, xcb on Xvfb)
- screenshots/01_overview_demo_light.png: demo workspace, light, 1366x768
- screenshots/02_overview_real_empty_light.png: real empty workspace, light
- screenshots/03_overview_real_empty_dark.png, 04_overview_demo_dark.png: dark variant
- screenshots/05_planned_tab_financials_dark.png, 06_planned_tab_financials_light.png: Planned tab
- screenshots/07_narrow_900x1000_demo_light.png: narrow window
- screenshots/08_panels_collapsed_demo_light.png: both side panels collapsed
- screenshots/09_arabic_rendering_check.png: Arabic shaping with the bundled fonts
- screenshots/10_zoom_1.25_demo_light.png, 10_zoom_1.5_demo_light.png: display scaling
- screenshots/11_mockup_A_vs_real_app.png: mockup A next to the real app (wide and narrow)

Logs: logs/ (pytest, ruff, mypy, install, offline launch, measurements). Contrast: contrast.txt.
Measurements are from the development box, not Yamen's laptop.
