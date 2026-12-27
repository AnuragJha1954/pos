# Mantra POS Admin Panel: Developer Design Spec

Build target: the 15 screens in the **"Admin Panel Redesign"** canvas. The visual language is the same as the counter (POS) redesign, so the two apps can share tokens and components.

Every value here comes from the prototype's own CSS. **Appendix A is the shared stylesheet, verbatim (`admin.css`). Appendix B holds the few page-specific style rules. When this document and the appendix disagree, the appendix wins.**

Screens: Home · Orders · Products · Product Details (drawer) · Menu · Reports · Tables · Outlets · Edit Outlet (modal) · New Outlet (modal) · Settings · QR App Customization · Helpdesk · Customers · Employees.

Viewport: desktop, designed at 1440×900. Works down to 1000px (see §9).

---

## 0. Fonts and global rules

**Typeface: Manrope** (Google Fonts), weights **500, 600, 700, 800** only.

```html
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@500;600;700;800&display=swap" rel="stylesheet">
```

Fallback stack: `'Manrope', system-ui, sans-serif`. Self-host the font if the admin must work offline.

Root rules (on the app wrapper `.adm`):
- `font-variant-numeric: tabular-nums` so amounts, dates and counts align.
- `-webkit-font-smoothing: antialiased`.
- Background `#F4F3F0`, text colour `#1C1917`, `box-sizing: border-box` on everything.
- Buttons and links inherit the font (`font-family: inherit`), use `cursor:pointer`, no underline.
- Focus ring on every `a, button, input, textarea, select, summary`: `outline: 3px solid #1C1917; outline-offset: 2px` (`:focus-visible`). Text inputs instead use the ink border plus `box-shadow: 0 0 0 4px rgba(255,106,0,.25)` (see §4).
- **Text on orange is always `#1C1917`. Never white** (white on `#FF6A00` is 2.9:1 and fails).
- Cards are separated with a 1px border and no shadow. The only shadows are the active segment, modals and drawers.
- Icons: inline SVG, `viewBox="0 0 24 24"`, `fill:none`, `stroke:currentColor`, `stroke-width:2`, round caps and joins, default size 20px (`.ic`). Decorative icons get `aria-hidden="true"`.
- Currency: `₹` with Indian grouping and two decimals, e.g. `₹2,82,560` and `₹1,980.50`.

---

## 1. Tokens

### Colour

| Token | Hex | Used for |
|---|---|---|
| brand | `#FF6A00` | primary button, active nav item, active tab underline, progress bar, chart bars |
| brand-hover | `#F25E00` | primary hover |
| brand-tint | `#FFF1E6` | tinted buttons, icon tiles, "Draft"/"Basic" badge, active category row |
| brand-tint-2 | `#FFF6EE` | Outlets banner, drop-zone hover |
| brand-tint-border | `#FFD9BF` | banner border, account button border |
| brand-ink | `#9A3412` | text on brand-tint |
| brand-ink-2 | `#C2410C` | icons on brand-tint tiles |
| ink | `#1C1917` | primary text, sidebar, dark badge |
| ink-2 | `#292524` | labels, nav hover |
| ink-3 | `#44403C` | secondary text and icons |
| muted | `#6B645E` | helper text, table headers, sub-lines |
| placeholder | `#78716C` | input placeholder |
| ground | `#F4F3F0` | app background |
| surface | `#FFFFFF` | cards, modals, inputs |
| surface-2 | `#FAF9F7` | table header, drop zone, quiet panels |
| line | `#E7E5E4` | card borders, dividers |
| line-2 | `#D6D3D1` | input and button borders |
| line-3 | `#EFEDEA` | row dividers inside cards |
| sidebar-line | `#3A332E` | sidebar separators |
| nav-text | `#D6D3D1` | inactive nav items |
| nav-hover | `#292524` | nav hover background |
| nav-muted | `#A8A29E` | version text |
| hover-neutral | `#F5F4F2` | ghost and secondary hover |
| success tint / ink | `#E6F4EA` / `#17692F` | Veg, Active, Settled |
| danger | `#B3261E` | Remove, delete icons, required star |
| danger tint / ink | `#FDECEA` / `#9B1C1C` | Disabled badge |
| danger border / hover | `#E7B4AF` / `#FDF1F0` | destructive outline button |
| info tint / ink | `#E8F0FE` / `#1E40AF` | GST badge |
| teal tint / ink | `#E0F2F1` / `#115E59` | Manager badge |
| neutral badge | `#EDEBE8` / `#44403C` | POS Staff badge |
| AI tint / ink | `#EEEAFD` / `#4338CA` (hover `#E3DDFB`) | AI Import buttons |
| toggle off / on | `#A8A29E` / `#1E8E3E` | switch track |
| scrim | `rgba(28,25,23,.6)` | modal overlay |

All text and badge pairs above meet 4.5:1.

### Type scale (Manrope)

| Use | Size / weight / tracking |
|---|---|
| Page title `h1` | 28 / 800 / -0.01em, line-height 1.15 |
| Page subtitle | 14 / 500, colour muted, margin-top 3 |
| Modal title | 24 / 800 |
| Product/outlet section title ("Shakes") | 22 / 800 |
| Settings and card titles (`.ch h2`) | 18 / 800 |
| KPI value | 30 / 800 / -0.02em, line-height 1.15 |
| Outlet name (banner/card) | 20 / 800 and 18 / 800 |
| FAQ heading | 22 / 800 |
| Sidebar brand | 19 / 800 / -0.01em |
| Nav item | 15 / 600 (active 800) |
| Body, table cell, input | 14.5–15 / 500; strong cells 700 |
| Buttons | 15 / 800 (small 14 / 800) |
| Tab | 15 / 700 |
| Label above field (`.lab`) | 14 / 700 |
| Hint text | 13 / 500, colour muted |
| Table header | 12 / 700 / .06em / uppercase, colour muted |
| Badge | 12 / 800 / .04em / uppercase |
| KPI label | 12 / 700 / .06em / uppercase |
| Divider label (`.dv`) | 12 / 700 / .06em / uppercase |
| Sub-line under a cell | 12.5 / 500, colour muted |
| Version text | 12 / 600 |

### Radius
8 (badges) · 9 (segment button) · 10 (small buttons, icon buttons, pagination) · 12 (buttons, inputs, nav items, brand tile, tabs presets) · 14 (info panels, drop zone) · 16 (cards) · 20 (modals) · 999 (pills, round buttons, toggles).

### Spacing
Scale: 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 28, 32. Page gutters: **32px**. Card padding: **24px** (`.cp`). Grid gaps: **16px** (cards), **10–12px** (buttons, small tiles). Section stack gap: **16px** (Home, Orders, Reports, Outlets, Settings), **20px** (Tables), **24px** (Helpdesk).

---

## 2. App shell (all screens)

`.adm` is a flex row: **sidebar (264px)** and **page (flex:1; min-width:0)**. App height `100vh`, minimum 760px. The page body scrolls, not the whole window.

### 2.1 Sidebar
- `width:264px; background:#1C1917; padding:20px 16px; gap:4px; overflow-y:auto`.
- **Brand row:** 40×40 radius-12 orange tile with a bold "M" (21/800, ink), then "Mantra POS" (19/800, white), `gap:12px`, `padding:4px 8px 20px`. The "M" tile is a placeholder, so swap in the real logo.
- **Nav item:** height 48, `padding:0 14px`, radius 12, `gap:14px`, 15/600, colour `#D6D3D1`, 20px icon. Hover bg `#292524`. **Active:** bg `#FF6A00`, text `#1C1917`, weight 800, `data-on="true"` (`aria-current="page"` in the real app).
- **Groups, with a 1px `#3A332E` separator (`margin:10px 8px`) between them:**
  1. Home, Orders, Products, Menu, Reports, Tables
  2. Outlets, Employees, Customers, Help, QR App Customization
  3. Settings
- **Footer** (pinned to the bottom, 1px top border `#3A332E`, `padding-top:12px`): "v1.0.5" (12/600, `#A8A29E`, `padding:6px 14px 10px`), then a Logout nav item.
- Page-to-file mapping used in the prototype: Home→Main, Help→Helpdesk, QR App Customization→QR. Use your own routes.

### 2.2 Top bar (`.top`)
`display:flex; align-items:center; gap:12px; padding:24px 32px 14px`, transparent on the ground colour.
- Left: `h1` plus an optional subtitle `p`.
- Right: **bell** and **account** buttons, both 44×44 circles, white, 1px `#D6D3D1` border, colour `#44403C`, hover `#F5F4F2`.
  - Bell: has an unread dot, 10×10 `#FF6A00` with a 2px white border at `top:9px; right:10px`.
  - Account: bg `#FFF1E6`, border `#FFD9BF`, colour `#9A3412`, links to Settings.
- Subtitles used: Home "Overview of your business" · Orders "Manage and track all your orders" · Products "Manage categories and products" · Menu "Build menus from your products" · Reports "Business insights from your POS data" · Tables "Set up floors and tables for your outlet" · Outlets "Outlet Management for Teste" · Settings "Account information, plan details and security" · QR "Brand the ordering app your guests see" · Helpdesk "Support tickets, FAQs and learning resources" · Customers "View and manage your customer base" · Employees "Manage your team and their access".

### 2.3 Page body (`.body`)
`flex:1; min-height:0; overflow-y:auto; padding:10px 32px 32px`.

### 2.4 Nav icon paths (24 viewBox)

| Item | `d` |
|---|---|
| Home | `M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6` |
| Orders | `M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2zM9 8h6M9 12h6` |
| Products | `M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8` |
| Menu | `M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 19V5M9 7h6` |
| Reports | `M4 20V10M10 20V4M16 20v-8M22 20H2` |
| Tables | `M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z` |
| Outlets | `M4 9l1.5-5h13L20 9M4 9a2.7 2.7 0 0 0 5.3 0 2.7 2.7 0 0 0 5.4 0A2.7 2.7 0 0 0 20 9M5 12v8h14v-8` |
| Employees | `M4 4h16v16H4zM9 10a3 3 0 1 0 6 0a3 3 0 1 0-6 0M7 18c0-2 2-3.5 5-3.5s5 1.5 5 3.5` |
| Customers | `M3 21c0-3.5 3-5.5 6-5.5s6 2 6 5.5M6 8a3 3 0 1 0 6 0a3 3 0 1 0-6 0M17 11a2.5 2.5 0 1 0 0-5M18 15.5c2 .4 3.5 2 3.5 4.5` |
| Help | `M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7M12 17v.01` |
| QR App Customization | `M7 3h10a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11 18h2` |
| Settings | `M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M7 10v4M17 16v4` |
| Logout | `M9 4H5v16h4M16 8l4 4-4 4M20 12H9` |

Other icons used: Bell `M6 8a6 6 0 1 1 12 0c0 7 3 8 3 8H3s3-1 3-8M10 20a2 2 0 0 0 4 0` · Search `M4 11a7 7 0 1 0 14 0a7 7 0 1 0-14 0M20 20l-3.5-3.5` · Plus `M12 5v14M5 12h14` · Close `M6 6l12 12M18 6L6 18` · Eye `M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0` · Edit `M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4` · Trash `M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3` · Chevron down `M6 9l6 6 6-6` · Chevron right `M9 6l6 6-6 6` · Chevron left `M15 6l-6 6 6 6` · Upload `M12 16V4M7 9l5-5 5 5M4 16v4h16v-4` · Download `M12 4v10M7 10l5 5 5-5M4 20h16` · AI sparkle `M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8zM19 15l.8 2.2 2.2.8-2.2.8L19 21l-.8-2.2-2.2-.8 2.2-.8z` · Filter `M3 5h18l-7 8v6l-4 2v-8z` · Calendar `M4 6h16v14H4zM4 10h16M8 3v4M16 3v4` · More (3 dots) `M5 12h.01M12 12h.01M19 12h.01` with stroke-width 3 · QR `M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM17 14v3h3M14 20h3` · Crown `M3 8l4 4 5-7 5 7 4-4-2 11H5z` · Pin `M12 21s7-6 7-11a7 7 0 1 0-14 0c0 5 7 11 7 11zM9.5 10a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0` · Phone `M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z` · Clock `M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 7v5l3 2` · User `M8 8a4 4 0 1 0 8 0a4 4 0 1 0-8 0M4 21c0-4 3.6-6 8-6s8 2 8 6` · External `M14 4h6v6M20 4l-9 9M18 14v6H4V6h6`.

---

## 3. Shared components

All class names refer to `admin.css` in Appendix A.

**Card (`.card`)**: white, 1px `#E7E5E4`, radius 16. `.cp` adds 24px padding. Card header `.ch`: flex, space-between, `gap:12px`, `margin-bottom:16px`; the title is 18/800 and may start with a 44px icon tile; secondary text uses `.m` (13/600 muted).

**Icon tile (`.tile`)**: 44×44, radius 12, bg `#FFF1E6`, icon `#C2410C`. Variants: green (`.g`, `#E6F4EA`/`#17692F`), blue (`.b`, `#E8F0FE`/`#1E40AF`), red (`.r`, `#FDECEA`/`#9B1C1C`).

**KPI card (`.kpi`)**: padding 20×22, flex, space-between. Label `.kl` and value `.kv` (30/800). An optional icon tile sits on the right (Home), or on the left with `gap:16px` (Outlets).

**Buttons** (height 48, radius 12, `padding:0 22px`, 15/800, `gap:8px` between icon and label):

| Class | Look | Use |
|---|---|---|
| `.btn` | bg `#FF6A00`, ink text, hover `#F25E00` | the one primary action per area |
| `.btn2` | white, 1.5px `#D6D3D1` border, hover `#F5F4F2` | secondary |
| `.btn3` | bg `#FFF1E6`, text `#9A3412`, hover `#FFE4D0` | tinted action (Add Category, Add, View Full Data) |
| `.btnd` | white, 1.5px `#E7B4AF` border, text `#B3261E`, hover `#FDF1F0` | destructive outline |
| `.btnai` | bg `#EEEAFD`, text `#4338CA`, hover `#E3DDFB` | AI Import |
| `.sm` | height 40, `padding:0 16px`, 14px text, radius 10 | compact variant |
| `.ib` | 40×40 icon button, 1px `#D6D3D1` border, radius 10, icon 18px | row actions |
| `.ib.dng` | same, colour `#B3261E`, bg `#FDF6F5`, border `#F2CFCB`, hover `#FDECEA` | delete |

**Text input (`.in`)**: full width, height 48, `padding:0 14px`, 1.5px `#D6D3D1` border, radius 12, 15/500, placeholder `#78716C`. Focus: border `#1C1917` and `box-shadow:0 0 0 4px rgba(255,106,0,.25)`, no outline. Textarea: min-height 100, `padding:12px 14px`, line-height 1.5, vertical resize.
- **Select:** wrap a `<select class="in">` in `.sel` with a chevron icon positioned at `right:14px` (native arrow removed with `appearance:none`; `padding-right:40px`).
- **Search / leading icon:** wrap in `.srch`, icon at `left:14px`, input `padding-left:42px`.
- **Label (`.lab`):** 14/700, `#292524`, `margin-bottom:8px`. Required marker `.req` is `#B3261E`. Hint `.hint` is 13/500 muted, `margin-top:6px`.
- **Price field:** a `₹` glyph (700, muted) at `left:14px`, input `padding-left:34px`.
- **Colour field (QR):** a 22px round swatch at `left:14px` (white fill, 1.5px `#D6D3D1` border), input `padding-left:46px`.

**Divider with label (`.dv`)**: 12/700 uppercase label centred between two 1px `#E7E5E4` lines (`gap:12px`).

**Checkbox / radio (`.chk`, `.opt`)**: native controls, 18–20px, `accent-color:#FF6A00`. `.opt` is a pill-style option: height 44, `padding:0 16px`, 1.5px `#D6D3D1` border, radius 12, 14/700, `gap:10px`.

**Toggle (`.tg`)**: `role="switch"` + `aria-checked`. 46×26 pill, thumb 20px white at 3px inset. Off `#A8A29E`, on `#1E8E3E`, thumb travels 20px. Disabled is opacity .5.

**Segmented control (`.seg`)**: track `#E7E5E4`, 4px padding, radius 12; buttons height 40, `padding:0 18px`, radius 9, 14/700; active is white with `0 1px 3px rgba(28,25,23,.18)`.

**Drop zone (`.drop`)**: 2px dashed `#D6D3D1`, radius 14, bg `#FAF9F7`, centred column, `gap:6px`, 15/700, `padding:16px`. Hover: border `#FF6A00`, bg `#FFF6EE`. Contains a round icon tile.

**Table (`table.t`)**: full width, collapsed borders, 14.5px. `th`: `padding:14px 16px`, bg `#FAF9F7`, bottom border `#E7E5E4`, 12/700 uppercase muted, no wrap. `td`: `padding:14px 16px`, bottom border `#EFEDEA`, 500 weight. Row hover: cells get `#FAF9F7`. Last row has no bottom border. Helpers: `.b` bold 700, `.sub` (12.5/500 muted block under a value), `.r` right-aligned. Wrap in `.tw` (`overflow-x:auto`) inside a `.card` with `overflow:hidden`.
- **Thumb (`.thumb`)**: 44px circle, bg `#F5F4F2`, user icon `#78716C`.

**Badge (`.bdg`)**: height 26, `padding:0 10px`, radius 8, 12/800 uppercase. Variants: `.veg`/`.ok` (green), `.gst` (blue), `.org` (orange tint), `.off` (red tint), `.teal`, `.grey`, `.dark`. `.full` makes it a pill (`radius:999px; padding:0 14px`).

**Tabs (`.tabs`, `.tab`)**: row with a 1px `#E7E5E4` bottom border. Tab: height 48, `padding:0 18px`, 15/700 `#44403C`, 3px transparent bottom border (`margin-bottom:-1px`). Active: border `#FF6A00`, text `#1C1917`.

**Pagination (`.pg`, `.pgb`)**: centred, `gap:8px`, `padding:20px`. Button: min 40×40, 1px `#D6D3D1`, radius 10, 14/700. Active: bg and border `#FF6A00`, ink text.

**Modal (`.ov` + `.md`)**: overlay `inset:0`, `rgba(28,25,23,.6)`, centred, `padding:32px`. Modal: `width:min(720px,100%)`, `max-height:100%`, white, radius 20, shadow `0 24px 64px rgba(28,25,23,.35)`. Parts: header `.mh` (`padding:24px 28px 16px`, title 24/800, 44px close button `.x`, 1px `#D6D3D1`, radius 12), body `.mbd` (`padding:4px 28px 24px`, scrolls), footer `.mft` (`padding:18px 28px`, top border `#E7E5E4`, right-aligned, `gap:12px`). Header and footer stay fixed while the body scrolls.

**Drawer (`.ov.right` + `.dr`)**: same overlay, content pinned right: `width:min(620px,100%)`, full height, white, shadow `-24px 0 64px rgba(28,25,23,.25)`; header, body and footer parts as the modal.

**Dimmed page behind a dialog (`.ghost`)**: prototype-only stand-in (title plus six empty white cards). In production, render the dialog over the live page.

---

## 4. Screens

### 4.1 Home
Stack with `gap:16px`:
1. **KPI row** (`.g4`): Total Orders 388 (cart icon, orange tile) · Total Sales ₹2,82,560 (rupee icon, green tile) · Total Outlets 1 (store icon, blue tile) · Total Customers 37 (users icon, orange tile).
2. **Row** `grid-template-columns: minmax(0,1.7fr) minmax(0,1fr); gap:16px`:
   - **Daily Sales Report** card (`.ch`: title and "INR"). SVG line chart, `viewBox 0 0 640 250`: dashed gridlines `#E7E5E4` (`3 5` dash), y labels 0–4 (12/600 muted, right-aligned at x=34), x axis in ink 1.5px, series line orange 3px with round caps, x labels (12/600) 2026-11-04, -05, -06, -07, -08, -10. Legend: 24×4 orange bar plus "Sales" (13/700). The prototype data is a flat zero line; bind real data.
   - **Order Status Types** card ("P / C / R"). Donut 190px (`r=74`, stroke 28, orange for Pending) with centre "20" (34/800) and "Pending" (13/700 muted). Legend rows (14/600, value 800): Pending 20 (orange dot) · Confirmed 0 (ink dot) · Refunded 0 (`#D6D3D1` dot).
3. **Row** same columns:
   - **Last 3 Hours Orders** ("Orders & updates"): empty state, dashed 1.5px `#D6D3D1` panel, bg `#FAF9F7`, radius 12, "No orders in the last 3 hours".
   - **Low Stock Items** ("Check inventory"): rows `padding:12px 0` with a 1px `#EFEDEA` bottom border: name (15/700) and kind "Product"/"Variant" (13/600 muted), outlet "Test outlet" right-aligned (14/600 `#44403C`). Data: Veg Sandwich Without Grill (Product) · Golden Crispy Paneer (Product) · Hand Beaten Coffee - Large (Variant) · Spl Chaap - Half (Variant).

### 4.2 Orders
- **Filters bar:** a full-width card button, height 60, `padding:0 20px`, filter icon, "Filters" (16/800), chevron-down pushed right (`aria-expanded="false"`). Expands to the filter form.
- **Table card** (overflow hidden). Columns: S.no · Order Number (bold) · Outlet · Table No. · Total Items · Date & Time · Total (bold) · Status (badge) · Action (right).
  - Status badge: `draft` = `.org`, `settled` = `.ok`.
  - Actions: eye ib "View order" and red X ib "Cancel order", `gap:8px`, right-aligned.
  - Pagination under the table with a 1px `#EFEDEA` top border: ‹ 1 2 3 4 5 … 39 ›.
- Sample rows: Z2O7ID643QZZ · N/A · 7 · 11/5/2026 4:33:36 PM · ₹850.00 · draft; EEAVPGKEGDI4 · 2 · 9/20/2026 11:37:19 PM · ₹190.00; 2U3M53ZYLLU2 · 2 · 9/20/2026 11:30:56 PM · ₹190.00; MQ58ZB2BK4WK · 1 · 9/12/2026 2:36:27 PM · ₹120.00; F4ORKRNIS8YO · 3 · 9/8/2026 12:11:29 AM · ₹250.00; JNG6GH3GJ413 · 3 · 9/8/2026 12:11:15 AM · ₹250.00; W0FQ0493JHUE · 2 · 9/7/2026 11:54:05 PM · ₹200.00; EWGZ98QGGZ2X · 2 · 9/7/2026 11:38:17 PM · ₹130.00; MON806S22EZG · 2 · 9/7/2026 11:00:15 PM · ₹200.00; ORD-9239272 · table 9 · 17 items · 9/1/2026 11:36:54 AM · ₹1,980.50. Outlet is "Test outlet" on all rows.

### 4.3 Products
Grid `340px minmax(0,1fr)`, `gap:16px`, `align-items:start`.
- **Categories card** (`padding:16px`): header row ("Categories" 18/800, `.btn3.sm` "Add Category", `padding:4px 8px 0`). List `gap:2px`. Row (`.crow`): flex, `gap:8px`, `padding:6px 8px 6px 16px`, radius 12, min-height 56; name 15/700 (flex 1), then red delete ib, edit ib, chevron-right (18px, `#78716C`). Hover bg `#FAF9F7`; **active** bg `#FFF1E6`. Categories: Shakes (active), Cold Coffee, Mojito, Hot Coffee / Tea, Burger, Grilled Sandwich, Garlic Bread, Pizza, Momos, Fries / Appetiser, Wrap.
- **Product card:** header row `padding:20px 24px`, bottom border `#E7E5E4`: category name (22/800), then `.btnai.sm` "AI Import" and `.btn.sm` "Add Product" on the right (`gap:10px`). Table columns: Item (thumb plus bold name and a "Shakes" sub-line) · Description (muted "—") · Price (bold, sub-line "GST Inclusive") · Tags (`Veg` + `GST Included` badges, `gap:6px`) · Actions (edit ib, delete ib).
- Data: Chocolate Shake ₹100.00 · Banana Shake ₹100.00 · Mango Shake ₹120.00 · Oreo Shake ₹120.00 · Kitkat Shake ₹120.00 · Vanilla Shake ₹120.00 · Butter Scotch ₹120.00 · Blueberry ₹120.00.

### 4.4 Product Details (right drawer, opened from Add Product or Edit)
Drawer `width:min(620px,100%)`. Header: "Product Details" and close. Body is a stack with `gap:22px`:
1. Divider "Product Information".
2. **Product Image:** `.lab`, then a 220×200 drop zone with a round image icon tile and "Drag here or click to select".
3. Product Name input (placeholder "Name"). Product Description textarea (placeholder "Description").
4. Divider "Type". Two `.opt` radios: **Veg** (default) and Non-veg.
5. **Additional Info** panel (`padding:18px`, 1px `#E7E5E4` border, radius 14, bg `#FAF9F7`): label, then three `.opt` checkboxes: Gluten Free, Contains Egg, Dairy (`gap:10px`, wrap).
6. Category select (Shakes, Cold Coffee, Mojito, …).
7. Divider "Pricing". Price field with the ₹ prefix, placeholder "0".
Footer: `.btn2` Cancel and `.btn` "Save product".

### 4.5 Menu
Grid `250px 310px minmax(0,1fr)`, `gap:16px`, `align-items:start`.
- **Menus card** (`padding:16px`): header "Menus" (18/800) and `.btn2.sm` "Add"; full-width `.btnai.sm` "Import with AI" (`margin-bottom:12px`); list rows (`.mrow`): min-height 48, `padding:0 6px 0 12px`, radius 12, 15/600, list icon (18px), name (flex 1), optional **Disabled** badge, then a "more" ib (no border). **Active** row: bg `#FFF1E6`, text `#9A3412`, weight 800. Rows: Main Menu (active), Main Menu (Copy), hgfhgfy (Disabled), hgfhgfy (Disabled).
- **Product picker** (middle, `gap:12px`): Category select (label "Category"), a search field (placeholder "Search products..."), then product cards (`.pcard`: flex, `gap:12px`, `padding:12px`, 1px `#E7E5E4`, radius 14, white, hover border `#B8B2AB`): 52×52 radius-12 thumb, name (15/700), "No description available" (13/500 muted), `Veg` badge.
- **Menu items table** (right card): Item (thumb and bold name) · Price (bold with "GST Inclusive" sub-line) · Tags (`Veg`, `GST Included`) · remove (red trash ib, visually-hidden header "Remove"). The empty Description column from the old design was dropped.

### 4.6 Reports
Stack, `gap:16px`:
1. **Tabs:** Overview · **Sales & Revenue** (active) · Menu & Products · Kitchen & Tables · Payments · Customers · Staff & Inventory. Each has a 20px icon.
2. **Date row** (`gap:8px`, wrap): presets Today · Last 7d · Last 30d · This month (`.pre`: height 40, `padding:0 16px`, 1px `#D6D3D1`, radius 10, 14/700), then a date-range button with a calendar icon and the 1px **ink** border: "January 1, 2026 – November 10, 2026".
3. **KPI row** (`.g4`): Total Revenue ₹2,66,534.75 · Total Orders 249 · Avg Order Value ₹1,070.42 · GST Collected ₹13,130.70.
4. **Charts** grid `minmax(0,1.9fr) minmax(0,1fr)`:
   - **Daily Revenue & Orders:** `viewBox 0 0 760 270`. Plot area x 52–752, y 16–216. 40 bars, 12 wide, `rx=2`, orange, spaced 17.2 apart starting at x=56, height = revenue / 20000 × 200. Orders line: ink 2.5px, round joins. Y labels 0, 5000, 10000, 15000, 20000; x labels 2026-05-16, 2026-07-08, 2026-08-12, 2026-08-30, 2026-09-20. Legend: orange square "Revenue", ink line "Orders".
   - **Dine-in vs Takeaway:** donut 200px (`r=70`, stroke 30); Takeaway is the orange ring, Dine-in the ink arc drawn over it (`stroke-dasharray` portion of the 440 circumference). Legend: ink "Dine-in", orange "Takeaway". Bind real shares.
5. **View Full Data:** right-aligned `.btn3.sm` with the external-link icon.

### 4.7 Tables
Stack, `gap:20px`. Toolbar (`gap:10px`): `.btn2` "Generate Table QRs" (QR icon) and `.btn` "Add Table" (plus). Section heading "Ground Floor" (20/800, `margin-bottom:14px`). Table cards in `.g4`: padding 18×20, column, `gap:22px`: table name "T001" (20/800) with a borderless "more" ib at the right, then a status pill (`.bdg.ok.full` "Paid").

### 4.8 Outlets
Stack, `gap:16px`:
1. **Banner:** card bg `#FFF6EE`, border `#FFD9BF`, `padding:20px 24px`: "Teste" (20/800), "You currently have 1 restaurant locations configured in your organization." (14/500 `#44403C`), and a `.btn` "Create Outlet" (plus icon) pushed right.
2. **KPI trio** (`.g3`): tile on the left, label and value: Total Outlets 1 (green pin tile) · Active Outlets 1 (blue clock tile) · Inactive Outlets 0 (red phone tile).
3. **Outlet card** (`.g3`, overflow hidden): header strip 104px tall, bg `#FAF9F7`, bottom border `#EFEDEA`, logo centred (64px circle; replace the placeholder). Body `padding:20px`, column, `gap:16px`: name (18/800) and an `Active` badge; three info rows (14/500 `#44403C`, 18px muted icons): address "Test Addres", phone "9989898978", "Hours not set". Buttons in a 2-column grid (`gap:10px`, all `.sm`): **Remove** (`.btnd`) · **Edit** (`.btn2`) · **Add Menu** (`.btn`) · **AI Import** (`.btnai`). Then full-width `.btn2.sm` "Manage Tables" and `.btn3.sm` "Generate Outlet QR Codes".

### 4.9 Edit Outlet (modal, 720px)
Title "Edit Outlet - Test outlet". Body stack `gap:20px`:
1. **Logo:** label, then a row (`gap:16px`): 84×84 radius-16 dashed preview box with the current logo; and a column with a readonly field (upload icon, placeholder "Choose logo file") next to a 48px-wide `.btnd` with an X ("Remove logo"), plus the hint "Upload a logo image (PNG, JPG, GIF)".
2. Two columns (`.g2`): Outlet Name* ("Test outlet") · Phone Number* ("9989898978").
3. Address* textarea ("Test Addres").
4. Two columns: GST Number* ("666666666666666") · Opening Hours* (placeholder "e.g., 6:00 AM - 11:00 PM").
5. Divider "Bank Details". Two columns: Bank Account Number* (placeholder "Enter account number") · IFSC Code* (placeholder "Enter IFSC code").
6. **Active Outlet** toggle (on) with a 15/700 label.
Footer: `.btn2` Cancel and `.btn` **Save Changes** (the old red-pink button is replaced with the brand button).

### 4.10 New Outlet (modal, `min(860px,100%)`)
Title "New Outlet". Stack `gap:20px`: Outlet Logo (readonly field with upload icon, "Select logo image") · Outlet Name · Address (pin icon, "Address") · City / State (two columns) · PIN Code (half width) · Opening Time / Closing Time (time inputs, two columns) · "24*7 Available" checkbox · Outlet Type row with label and a segmented control (**Fine Dine** active, Cafe, Take-away) · GST Number / Phone Number · divider "Bank Details" · Bank Account Number / IFSC Code. Footer: Cancel and `.btn` **Create Outlet**.

### 4.11 Settings
Stack, `gap:16px`:
1. **User Information** (`.cp`): header with an orange user tile, title, and a `.bdg.ok.full` "Active". Grid `minmax(0,1.4fr) minmax(0,1fr)`, `gap:32px`:
   - Left: rows `.dl` (flex, `gap:14px`, `padding:12px 0`, bottom border `#EFEDEA`, 15px): a 130px-wide uppercase label (12/700 `.06em` muted) and a bold value. Username `testermanager` · Email `test3@test.com` · Company name `teste` (last row has no border).
   - Right (aligned right, `gap:14px`): `.btn2.sm` "Change Password" (edit icon), then two mini cards (flex 1 each, `padding:14px`, 1px `#E7E5E4`, radius 14, bg `#FAF9F7`, `gap:12px`): Outlets 4 (blue tile) and Employees 5 (orange tile), label `.kl` plus a 22/800 value.
2. **Two columns** (`.g2`, `align-items:start`):
   - **Current Plan:** orange crown tile, title, `.bdg.org.full` "Basic". Row "Plan Validity" / "Active" (`.pl`: 15/700 label, 600 muted value). Progress bar: `role="progressbar"`, height 10, track `#EDEBE8`, fill `#FF6A00` at 83% (`aria-valuenow`). Rows "Billing Cycle / Annually" and "Expiry Date / 9/3/2027" with top borders. Actions row (top border, `padding-top:18px`): `.btn` "Upgrade Plan" (arrow-up icon) and `.btn2` "Buy Addons" (plus) pushed right.
   - **Recent Billing:** calendar tile and title; empty state "No billing history yet" in the dashed panel.

### 4.12 QR App Customization
Content column `max-width:1080px`, stack `gap:16px`. Three cards, each starting with a `.dv` label:
1. **General:** "Outlet QR Code" (20/800, centred), a 56px QR tile, a 14.5/500 muted paragraph (max-width 420, line-height 1.5): "QR codes are generated per outlet. Go to Outlets to generate and download table QR codes.", `.btn3.sm` "Go to Outlets". A 1px `#EFEDEA` rule, then fields: **Tagline** (max 520 wide, placeholder "Enter a tagline"), **Your theme color** (max 320, swatch field, placeholder "Enter color"), `.btn` "Submit" (min-width 200, chevron).
2. **Color Customizations:** label "Press Enter to add color", hint "Add 3–5 colors", row (max 460): colour field plus `.btn3` "Add".
3. **Special Menu:** label "Menu Title", hint "Name for your special menu (e.g. Weekend Specials)", input (max 520, placeholder "Menu title").

### 4.13 Helpdesk
Content `max-width:1080px`, stack `gap:24px`:
1. **Tickets card** (overflow hidden): tabs All Tickets (active) · Open · Closed (`padding:0 12px`), then an empty state (`padding:56px 24px`) "No tickets created yet."
2. **Frequently Asked Questions:** heading 22/800; four `<details open>` items (`gap:10px`): white, 1px `#E7E5E4`, radius 14; summary min-height 60, `padding:0 20px`, 16/700, a chevron on the right that rotates 180° when open (`.15s`); answer 15/500, line-height 1.55, `#44403C`, `padding:0 20px 18px`. Questions and answers exactly as in the prototype (create a ticket; resolution time 4h/24h/72h; video tutorials in the Learning Center; ticket priorities Low/Medium/High).

### 4.14 Customers
Stack, `gap:16px`:
- **Toolbar** (`gap:12px`, wrap): search (flex 1, 260–440 wide, "Search by name or phone number...") · select 220 wide (All Customers, Ordered before, Never ordered) · pill "Total Customers: **10**" (height 40, `padding:0 16px`, orange tint, 13px label, 16px bold count, not uppercase) · right side: "Download as" (13/700 muted) and two `.btn2.sm` buttons "PDF" and "CSV" with a download icon.
- **Table card:** strip "Showing 10 of 10 customers" (`padding:14px 20px`, bg `#FAF9F7`, bottom border, 14/600 muted). Columns: S.No (muted, zero-padded 01–10) · Name (bold) · Phone Number · Outlet · Created At (value plus "Never" sub-line) · Last Order (same).
- Rows: John Doe 9876543210 · iuhiu 9989009890 · Test 8752728289 · Vgff 7777777777 · Diana Prince 9876543213 · Alice Brown 9876543210 · Walk-in 781 9999761495 · Bob Green 9876543211 · Walk-in 411 9999914531 · Walk-in 502 9999905020 (placeholder). Outlet "Test outlet"; dates "N/A".

### 4.15 Employees
Stack, `gap:16px`:
- **Toolbar:** search (240–360, "Search name or email...") · role select 220 wide (All roles, Manager, POS staff) · `.btn` "Add Employee" (plus) pushed right.
- **Table card.** Columns: S no. (muted) · Name (bold) · Email · Phone · Role (badge) · Status (toggle plus "Active" label, `gap:10px`) · Actions (right).
  - Row 1: testermanager tester, test3@test.com, 9999999977, **Manager** (`.teal`), toggle **disabled** (the manager can't be deactivated), label "Active" muted 600, no action.
  - Row 2: testerpostaff, test4@test.com, 9999977777, **POS Staff** (`.grey`), toggle on, label "Active" 700, action **Credentials**: a stacked button (`gap:4px`, 12/700 `#44403C`) with a 40×40 radius-10 orange tile (face-scan icon `M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M9 10a3 3 0 1 0 6 0a3 3 0 1 0-6 0M8 17c0-2 1.8-3 4-3s4 1 4 3`) above the label (hover tile `#FFE4D0`).

---

## 5. Behaviour

- Every dialog (Product Details, Edit Outlet, New Outlet) opens over the live page, traps focus, closes on Esc, the X or Cancel, and returns focus to its trigger. Add `role="dialog" aria-modal="true" aria-labelledby`.
- Required fields (`*`) must be validated before Save. Show the error under the field in `#B3261E`, 13/600, and set `aria-invalid`.
- The "Filters" bar on Orders is a disclosure (`aria-expanded`).
- Tabs on Reports and Helpdesk filter their content. The active tab is `aria-current="page"` (or `role="tab"` with `aria-selected`).
- Sorting, filtering and pagination are server-side concerns not designed here.

---

## 6. Accessibility requirements

- Real `<button>`, `<a href>`, `<input>` with `<label>`; no clickable `div`.
- `aria-label` on icon-only buttons (bell, account, view, cancel, edit, delete, more options, remove logo, close, previous/next page).
- Toggles use `role="switch"` with `aria-checked`. Progress bar uses `role="progressbar"` with value attributes. Charts get `role="img"` with an `aria-label` that states the result.
- Status is never colour-only: badges carry text ("Settled", "Disabled", "Active").
- Contrast at least 4.5:1 for text. Don't use orange text on white for body copy; orange is for fills.
- Touch targets at least 40px (most controls 44–48px).

## 7. Responsive

- ≤1280px: `.g4` becomes 2 columns.
- ≤1000px: layout becomes a column. The sidebar becomes a horizontal icon-and-label bar (brand, separators and footer hidden), `.g2/.g3/.g4` collapse to one column, the body scrolls with the page, and the dimmed `.ghost` page is hidden. Multi-column page layouts that use inline `grid-template-columns` (Products, Menu, Home, Reports, Settings) must also collapse to one column at this width. The prototype only collapses the `.g*` helpers, so add those rules in the build.
- Wide tables scroll horizontally inside `.tw`.

## 8. Open items for the team

- **Placeholder data:** Customers row 10, the Customers filter options, the Employees role options, the outlet logo circle, the sidebar "M" mark, Reports chart values (bars are illustrative), the Dine-in share, and Home's flat sales line need real data.
- **Not visible in the source screenshots, so not designed:** anything below the fold on Product Details and New Outlet; the Orders filter form (expanded state); Add/Edit Employee and Credentials dialogs; Add Category, Add Table and Change Password dialogs; Add Expense; the other Reports tabs.
- **Added by design, to confirm:** footer buttons on Product Details (Cancel, Save product) and New Outlet (Cancel, Create Outlet); the IFSC field on New Outlet; page subtitles on Home, Products, Menu, Tables and Employees; the "No billing history yet" text; the corrected typos ("Your theme color", "Enter a tagline").
- **Unit formatting:** report figures with three decimals in the old UI (₹1,070.421) are now rounded to two.

---

# Appendix A: `admin.css` (verbatim, shared by all 15 screens)

```css
/* Mantra POS admin: shared styles. Matches the counter design (Manrope, #FF6A00, dark ink, warm grey ground). */
*{box-sizing:border-box}
body{margin:0}
.adm{position:relative;display:flex;height:100vh;min-height:760px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased;overflow:hidden}
.adm a,.adm button{font-family:inherit;cursor:pointer;text-decoration:none;color:inherit}
.adm input,.adm select,.adm textarea{font-family:inherit}
.adm :is(a,button,input,textarea,select,summary):focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.adm .ic{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.adm .dc{display:contents}

/* sidebar */
.adm .side{width:264px;flex:none;background:#1C1917;display:flex;flex-direction:column;gap:4px;padding:20px 16px;overflow-y:auto}
.adm .brand{display:flex;align-items:center;gap:12px;padding:4px 8px 20px;color:#fff;font-size:19px;font-weight:800;letter-spacing:-.01em}
.adm .brand i{width:40px;height:40px;border-radius:12px;background:#FF6A00;color:#1C1917;display:flex;align-items:center;justify-content:center;font-style:normal;font-size:21px;font-weight:800}
.adm .nav{height:48px;padding:0 14px;border-radius:12px;display:flex;align-items:center;gap:14px;color:#D6D3D1;font-size:15px;font-weight:600;white-space:nowrap}
.adm .nav:hover{background:#292524}
.adm .nav[data-on="true"]{background:#FF6A00;color:#1C1917;font-weight:800}
.adm .navsep{height:1px;background:#3A332E;margin:10px 8px}
.adm .sfoot{margin-top:auto;padding-top:12px;border-top:1px solid #3A332E}
.adm .ver{padding:6px 14px 10px;font-size:12px;font-weight:600;color:#A8A29E}

/* page, topbar */
.adm .page{flex:1;min-width:0;display:flex;flex-direction:column}
.adm .top{display:flex;align-items:center;gap:12px;padding:24px 32px 14px;flex:none}
.adm .top h1{margin:0;font-size:28px;font-weight:800;letter-spacing:-.01em;line-height:1.15}
.adm .top p{margin:3px 0 0;font-size:14px;font-weight:500;color:#6B645E}
.adm .grow{flex:1}
.adm .bell,.adm .me{position:relative;width:44px;height:44px;border-radius:999px;display:flex;align-items:center;justify-content:center;border:1px solid #D6D3D1;background:#fff;color:#44403C}
.adm .bell:hover,.adm .me:hover{background:#F5F4F2}
.adm .bell i{position:absolute;top:9px;right:10px;width:10px;height:10px;border-radius:999px;background:#FF6A00;border:2px solid #fff}
.adm .me{background:#FFF1E6;border-color:#FFD9BF;color:#9A3412}
.adm .body{flex:1;min-height:0;overflow-y:auto;padding:10px 32px 32px}

/* cards */
.adm .card{background:#fff;border:1px solid #E7E5E4;border-radius:16px}
.adm .cp{padding:24px}
.adm .ch{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}
.adm .ch h2{margin:0;font-size:18px;font-weight:800;display:flex;align-items:center;gap:12px}
.adm .ch span.m{font-size:13px;font-weight:600;color:#6B645E}
.adm .tile{width:44px;height:44px;border-radius:12px;background:#FFF1E6;color:#C2410C;display:flex;align-items:center;justify-content:center;flex:none}
.adm .tile.g{background:#E6F4EA;color:#17692F}
.adm .tile.b{background:#E8F0FE;color:#1E40AF}
.adm .tile.r{background:#FDECEA;color:#9B1C1C}
.adm .kpi{padding:20px 22px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.adm .kl{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#6B645E}
.adm .kv{font-size:30px;font-weight:800;letter-spacing:-.02em;line-height:1.15;margin-top:6px}
.adm .g2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.adm .g3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.adm .g4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.adm .stack{display:flex;flex-direction:column;gap:18px}
.adm .row{display:flex;align-items:center;gap:12px}
.adm .wrap{flex-wrap:wrap}
.adm .sp{margin-left:auto}
.adm .muted{color:#6B645E}
.adm .empty{padding:44px 24px;text-align:center;color:#6B645E;font-size:15px;font-weight:500}

/* buttons */
.adm .btn{height:48px;padding:0 22px;border:0;border-radius:12px;background:#FF6A00;color:#1C1917;font-size:15px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;gap:8px;white-space:nowrap}
.adm .btn:hover{background:#F25E00}
.adm .btn2{height:48px;padding:0 22px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;font-size:15px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;gap:8px;white-space:nowrap}
.adm .btn2:hover{background:#F5F4F2}
.adm .btn3{height:48px;padding:0 22px;border:0;border-radius:12px;background:#FFF1E6;color:#9A3412;font-size:15px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;gap:8px;white-space:nowrap}
.adm .btn3:hover{background:#FFE4D0}
.adm .btnd{height:48px;padding:0 22px;border:1.5px solid #E7B4AF;border-radius:12px;background:#fff;color:#B3261E;font-size:15px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;gap:8px;white-space:nowrap}
.adm .btnd:hover{background:#FDF1F0}
.adm .btnai{height:48px;padding:0 22px;border:0;border-radius:12px;background:#EEEAFD;color:#4338CA;font-size:15px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;gap:8px;white-space:nowrap}
.adm .btnai:hover{background:#E3DDFB}
.adm .sm{height:40px;padding:0 16px;font-size:14px;border-radius:10px}
.adm .full{width:100%}
.adm .ib{width:40px;height:40px;border:1px solid #D6D3D1;border-radius:10px;background:#fff;color:#44403C;display:inline-flex;align-items:center;justify-content:center;flex:none}
.adm .ib:hover{background:#F5F4F2}
.adm .ib.dng{color:#B3261E;background:#FDF6F5;border-color:#F2CFCB}
.adm .ib.dng:hover{background:#FDECEA}
.adm .ib .ic{width:18px;height:18px}

/* forms */
.adm .in{width:100%;height:48px;padding:0 14px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;font-size:15px;font-weight:500;color:#1C1917}
.adm .in::placeholder{color:#78716C}
.adm .in:focus{outline:none;border-color:#1C1917;box-shadow:0 0 0 4px rgba(255,106,0,.25)}
.adm textarea.in{height:auto;min-height:100px;padding:12px 14px;line-height:1.5;resize:vertical}
.adm select.in{appearance:none;-webkit-appearance:none;padding-right:40px;cursor:pointer}
.adm .sel,.adm .srch{position:relative;display:block}
.adm .sel .ic,.adm .srch .ic{position:absolute;top:50%;transform:translateY(-50%);pointer-events:none;color:#6B645E;width:18px;height:18px}
.adm .sel .ic{right:14px}
.adm .srch .ic{left:14px}
.adm .srch .in{padding-left:42px}
.adm .lab{display:block;font-size:14px;font-weight:700;color:#292524;margin-bottom:8px}
.adm .req{color:#B3261E}
.adm .hint{font-size:13px;font-weight:500;color:#6B645E;margin-top:6px}
.adm .dv{display:flex;align-items:center;gap:12px;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#6B645E}
.adm .dv::before,.adm .dv::after{content:"";flex:1;height:1px;background:#E7E5E4}
.adm .chk{display:inline-flex;align-items:center;gap:10px;font-size:15px;font-weight:600;color:#292524;cursor:pointer}
.adm .chk input{width:20px;height:20px;accent-color:#FF6A00;margin:0}
.adm .opt{display:inline-flex;align-items:center;gap:10px;height:44px;padding:0 16px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;font-size:14px;font-weight:700;color:#292524;cursor:pointer}
.adm .opt input{width:18px;height:18px;accent-color:#FF6A00;margin:0}
.adm .tg{position:relative;width:46px;height:26px;border-radius:999px;background:#A8A29E;border:0;padding:0;flex:none}
.adm .tg::after{content:"";position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:999px;background:#fff;transition:transform .15s}
.adm .tg[aria-checked="true"]{background:#1E8E3E}
.adm .tg[aria-checked="true"]::after{transform:translateX(20px)}
.adm .tg:disabled{opacity:.5;cursor:not-allowed}
.adm .seg{display:inline-flex;gap:4px;padding:4px;background:#E7E5E4;border-radius:12px}
.adm .seg button{height:40px;padding:0 18px;border:0;border-radius:9px;background:transparent;font-size:14px;font-weight:700;color:#44403C}
.adm .seg button[data-on="true"]{background:#fff;color:#1C1917;box-shadow:0 1px 3px rgba(28,25,23,.18)}
.adm .drop{border:2px dashed #D6D3D1;border-radius:14px;background:#FAF9F7;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;text-align:center;color:#44403C;font-size:15px;font-weight:700;padding:16px}
.adm .drop:hover{border-color:#FF6A00;background:#FFF6EE}
.adm .drop .tile{border-radius:999px;margin-bottom:4px}

/* tables */
.adm .tw{overflow-x:auto}
.adm table.t{width:100%;border-collapse:collapse;font-size:14.5px}
.adm .t th{padding:14px 16px;text-align:left;background:#FAF9F7;border-bottom:1px solid #E7E5E4;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#6B645E;white-space:nowrap}
.adm .t td{padding:14px 16px;border-bottom:1px solid #EFEDEA;font-weight:500;vertical-align:middle}
.adm .t tbody tr:hover td{background:#FAF9F7}
.adm .t tbody tr:last-child td{border-bottom:0}
.adm .t .b{font-weight:700}
.adm .t .sub{display:block;font-size:12.5px;font-weight:500;color:#6B645E;margin-top:2px}
.adm .t .r{text-align:right}
.adm .thumb{width:44px;height:44px;border-radius:999px;background:#F5F4F2;color:#78716C;display:flex;align-items:center;justify-content:center;flex:none}
.adm .bdg{display:inline-flex;align-items:center;height:26px;padding:0 10px;border-radius:8px;font-size:12px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;white-space:nowrap}
.adm .bdg.veg,.adm .bdg.ok{background:#E6F4EA;color:#17692F}
.adm .bdg.gst{background:#E8F0FE;color:#1E40AF}
.adm .bdg.org{background:#FFF1E6;color:#9A3412}
.adm .bdg.off{background:#FDECEA;color:#9B1C1C}
.adm .bdg.teal{background:#E0F2F1;color:#115E59}
.adm .bdg.grey{background:#EDEBE8;color:#44403C}
.adm .bdg.dark{background:#1C1917;color:#fff}
.adm .bdg.full{display:inline-flex;width:auto;border-radius:999px;padding:0 14px}
.adm .tabs{display:flex;gap:4px;border-bottom:1px solid #E7E5E4;overflow-x:auto}
.adm .tab{height:48px;padding:0 18px;display:flex;align-items:center;gap:8px;font-size:15px;font-weight:700;color:#44403C;border-bottom:3px solid transparent;margin-bottom:-1px;white-space:nowrap}
.adm .tab:hover{color:#1C1917}
.adm .tab[data-on="true"]{border-bottom-color:#FF6A00;color:#1C1917}
.adm .pg{display:flex;justify-content:center;gap:8px;padding:20px}
.adm .pgb{min-width:40px;height:40px;padding:0 8px;border:1px solid #D6D3D1;border-radius:10px;background:#fff;font-size:14px;font-weight:700;display:flex;align-items:center;justify-content:center;color:#292524}
.adm .pgb:hover{background:#F5F4F2}
.adm .pgb[data-on="true"]{background:#FF6A00;border-color:#FF6A00;color:#1C1917}

/* modal and drawer */
.adm .ov{position:absolute;inset:0;background:rgba(28,25,23,.6);display:flex;align-items:center;justify-content:center;padding:32px;z-index:5}
.adm .ov.right{justify-content:flex-end;padding:0}
.adm .md{width:min(720px,100%);max-height:100%;background:#fff;border-radius:20px;box-shadow:0 24px 64px rgba(28,25,23,.35);display:flex;flex-direction:column}
.adm .dr{width:min(620px,100%);height:100%;background:#fff;box-shadow:-24px 0 64px rgba(28,25,23,.25);display:flex;flex-direction:column}
.adm .mh{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:24px 28px 16px;flex:none}
.adm .mh h2{margin:0;font-size:24px;font-weight:800}
.adm .x{width:44px;height:44px;border:1px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;display:flex;align-items:center;justify-content:center}
.adm .x:hover{background:#F5F4F2}
.adm .mbd{padding:4px 28px 24px;overflow-y:auto;min-height:0;flex:1}
.adm .mft{display:flex;justify-content:flex-end;gap:12px;padding:18px 28px;border-top:1px solid #E7E5E4;flex:none}
.adm .ghost{flex:1;padding:32px;min-width:0}
.adm .ghost h1{margin:0 0 24px;font-size:28px;font-weight:800}
.adm .ghost .gr{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.adm .ghost .gr div{height:180px;border-radius:16px;background:#fff;border:1px solid #E7E5E4}

@media (max-width:1280px){.adm .g4{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:1000px){
.adm{flex-direction:column;height:auto}
.adm .side{width:auto;flex-direction:row;overflow-x:auto;padding:12px}
.adm .brand,.adm .navsep,.adm .sfoot{display:none}
.adm .g2,.adm .g3,.adm .g4{grid-template-columns:minmax(0,1fr)}
.adm .body{overflow:visible}
.adm .ghost{display:none}
}
```


# Appendix B: page-specific styles (per-screen `<helmet><style>`)

Every screen also sets `body{margin:0}`. Rules below are the extras only.

## Employees

```css
.adm .cred{display:inline-flex;flex-direction:column;align-items:center;gap:4px;background:transparent;border:0;color:#44403C;font-size:12px;font-weight:700}
.adm .cred span.tile{width:40px;height:40px;border-radius:10px}
.adm .cred:hover span.tile{background:#FFE4D0}
```

## Helpdesk

```css
.adm details.faq{background:#fff;border:1px solid #E7E5E4;border-radius:14px}
.adm details.faq summary{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:60px;padding:0 20px;font-size:16px;font-weight:700;cursor:pointer;list-style:none}
.adm details.faq summary::-webkit-details-marker{display:none}
.adm details.faq summary .ic{transition:transform .15s;color:#6B645E}
.adm details.faq[open] summary .ic{transform:rotate(180deg)}
.adm details.faq p{margin:0;padding:0 20px 18px;font-size:15px;font-weight:500;line-height:1.55;color:#44403C}
```

## Menu

```css
.adm .mrow{display:flex;align-items:center;gap:10px;min-height:48px;padding:0 6px 0 12px;border-radius:12px;font-size:15px;font-weight:600}
.adm .mrow:hover{background:#FAF9F7}
.adm .mrow[data-on="true"]{background:#FFF1E6;font-weight:800;color:#9A3412}
.adm .mrow span.n{flex:1}
.adm .pcard{display:flex;gap:12px;align-items:center;padding:12px;border:1px solid #E7E5E4;border-radius:14px;background:#fff}
.adm .pcard:hover{border-color:#B8B2AB}
```

## Products

```css
.adm .crow{display:flex;align-items:center;gap:8px;padding:6px 8px 6px 16px;border-radius:12px;min-height:56px}
.adm .crow:hover{background:#FAF9F7}
.adm .crow[data-on="true"]{background:#FFF1E6}
.adm .crow b{flex:1;font-size:15px;font-weight:700}
```

## QR

```css
.adm .swatch{position:absolute;left:14px;top:50%;transform:translateY(-50%);width:22px;height:22px;border-radius:999px;border:1.5px solid #D6D3D1;background:#fff}
```

## Reports

```css
.adm .pre{height:40px;padding:0 16px;border:1px solid #D6D3D1;border-radius:10px;background:#fff;font-size:14px;font-weight:700;color:#292524}
.adm .pre:hover{background:#F5F4F2}
```

## Settings

```css
.adm .dl{display:flex;align-items:baseline;gap:14px;padding:12px 0;border-bottom:1px solid #EFEDEA;font-size:15px}
.adm .dl span{width:130px;flex:none;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#6B645E}
.adm .dl b{font-weight:700}
.adm .pl{display:flex;justify-content:space-between;gap:12px;padding:14px 0;font-size:15px;font-weight:700}
.adm .pl span{font-weight:600;color:#6B645E}
```
