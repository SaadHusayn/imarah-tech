# Brand — fonts and colours

> Kept from the old imarah.tech site (its `DESIGN.md`, sections 1–4). In this app the palette is mapped onto the theme
> tokens in `apps/web/src/app/globals.css` (light + a matching slate dark mode); primary uses `--blue-text` so it also
> passes as text. Fonts load in `apps/web/src/app/layout.tsx`. See D-068.

## 1. Colour palette — core

| Token | Value | Use |
| --- | --- | --- |
| `--slate` | `#1B3A4B` | Primary dark. Navigation bar, footer, headings on light backgrounds. |
| `--blue` | `#2F7A9B` | Action colour. Button fills, active states, chart lines, icons. Only as a fill behind white text, or as a graphic element. Not for small text. |
| `--blue-text` | `#1F5D78` | Darker variant, for links and small coloured text. Passes WCAG AA. |
| `--ice` | `#BBD8E5` | Light fills, chart bands, badge backgrounds, icon backgrounds. |
| `--bone` | `#F5F2EC` | Page background. |
| `--paper` | `#FFFFFF` | Cards, panels, table surfaces. |
| `--bronze` | `#A87C4F` | Warm accent. Small marks and dividers only. |
| `--bronze-text` | `#6B4E2C` | Text and labels on bronze-tinted backgrounds. |
| `--bronze-wash` | `#E7DDCC` | Background for bronze-toned badges and tags. |
| `--ink` | `#1C2429` | Body text and headings. |
| `--muted` | `#5A6670` | Secondary text, captions, timestamps. |
| `--line` | `#DFD9CE` | Card borders and section dividers. |
| `--line-soft` | `#EDE7DC` | Internal dividers inside cards and table rows. |

`--muted` is `#5A6670`, not the earlier `#64707A` — that measured 4.49:1 against
Bone, just below the 4.5:1 AA threshold.

## 2. Risk and status scale

Reserved for structural-health status (Module 1). Never used decoratively. Not used in Module 2 yet.

| Status | Colour | Badge background | Badge text |
| --- | --- | --- | --- |
| Stable | `#2E9E5B` | `#E4F2E9` | `#1B6B3D` |
| Watch | `#D99A16` | `#F9EDD5` | `#6B4A08` |
| Elevated | `#DB6A2C` | `#FBE6D9` | `#7A3711` |
| Critical | `#C43D3D` | `#F9E4E4` | `#8C2626` |
| Offline | `#8A9198` | `#ECEDEE` | `#4F585F` |

Offline is grey rather than red. A sensor that has lost connection is a
maintenance issue, not a structural one, and colouring it red trains users to
ignore red.

**Never encode status by colour alone.** Every status carries a text label and a
shape — `StatusMark` gives each state a distinct silhouette (circle, triangle,
diamond, square, bar) so the scale still reads for colour-blind users and in
bright daylight.

## 3. Fonts

- **Display — News Cycle**, weights 400 and 700. Hero headline, page titles,
  section headings, card titles, wordmark. Minimum size 19px; below that use
  Inter. Headline line height 1.06–1.20, no looser.
- **Interface — Inter**, weights 400 and 500. Body copy, labels, buttons,
  navigation, table content, captions, and all numeric readings.
- **Data — Inter with tabular figures.** `font-variant-numeric: tabular-nums
  slashed-zero` on every reading, sensor ID, timestamp, and numeric table
  column. Digits keep a fixed width as live values update, and 0 is
  distinguishable from O in IDs such as SG-07. Applied via the `.reading`,
  `.sensor-id`, `time`, `td.numeric` rule in `globals.css`.

Weight discipline: only 400 and 500 in Inter, 400 and 700 in News Cycle. Never
below 400 — light weights lose their edges against Bone in daylight.

Known limitation: News Cycle Bold carries roughly 704 glyphs against Regular's
1,555. Characters such as µ, ε and ° may fall back to a system font in bold.
Keep readings in Inter, and test any bold News Cycle heading containing them.

Fonts are loaded with `next/font/google` in `src/app/layout.tsx` (self-hosted,
no request to Google at runtime) rather than the `<link>` tags in the original
spec. Same families, same weights.

## 4. Type scale

Each row is a Tailwind text utility defined in `@theme`.

| Utility | Font | Size | Line height |
| --- | --- | --- | --- |
| `text-hero` | News Cycle 700 | 38px → 66px | 1.06 |
| `text-section` | News Cycle 700 | 26px → 38px | 1.15 |
| `text-card` / `text-card-lg` | News Cycle 700 | 19px / 20px | 1.25 |
| `text-lede` | Inter 400 | 16px → 18px | 1.65 |
| `text-body` | Inter 400 | 16px | 1.65 |
| `text-secondary` / `text-secondary-sm` | Inter 400 | 14px / 13px | 1.6 |
| `text-caption` | Inter 400 | 12px | 1.5 |
| `text-eyebrow` | Inter 500 | 11px, uppercase, 0.15em tracking | 1.4 |
| `text-metric` | Inter 500, tabular | 26px | 1.2 |
| `text-metric-lg` | Inter 500, tabular | 40px | 1.1 |

`text-metric-lg` is an addition to the original scale, for the single headline
reading on a panel (the building health index). Everything else stays on the
scale above.

Mobile minimums: 16px body, 14px secondary, 12px absolute floor for captions.
Inputs at 16px also stop iOS Safari zooming on focus.

Line length: cap body copy at 65–75 characters on desktop.
