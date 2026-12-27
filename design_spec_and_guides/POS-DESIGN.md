# POS Counter: Pixel-Accurate Design Spec

Build target: the seven screens in the "POS Counter Redesign" canvas (Cart, Orders, Tables, Stock Out, Raise Ticket, Request Stock, Profile).
Goal: the shipped UI should match the prototype exactly. Every value below is taken from the prototype's own CSS. **Appendix A has the verbatim CSS for each screen. When in doubt, the appendix wins.**

Viewport: landscape touch display, designed at 1440×900. Works down to 1000px wide (collapses, see §3). Brand orange `#FF6A00` is fixed and must not change.

---

## 0. Global rules

1. `box-sizing: border-box` on everything.
2. Font **Manrope** (Google Fonts, weights 500/600/700/800), fallback `system-ui, sans-serif`. Set `font-variant-numeric: tabular-nums` and `-webkit-font-smoothing: antialiased` on the app root.
3. App root: `display:flex; height:100vh; min-height:720px` (Cart: 680px); background `#F4F3F0`; color `#1C1917`.
4. Buttons and links inherit the font (`font-family: inherit`), use `cursor:pointer`, and links have no underline.
5. Focus ring on every `a, button, input, textarea`: `outline: 3px solid #1C1917; outline-offset: 2px` (`:focus-visible`). Text inputs instead remove the outline and show border `#1C1917` plus `box-shadow: 0 0 0 4px rgba(255,106,0,.25)`.
6. **Text on orange is always `#1C1917`.** Never white.
7. Cards are separated by a 1px border, not shadow. The only shadows are card hover, the active segment, the toast and modals.
8. Icons are inline SVG: viewBox `0 0 24 24`, `fill:none`, `stroke: currentColor`, `stroke-width: 2`, round caps and joins, 20px by default (`.ic`). Rail icons are 24px.
9. Currency: Indian grouping, two decimals, `₹` prefix, e.g. `₹1,820.00` (`n.toLocaleString('en-IN', {minimumFractionDigits:2, maximumFractionDigits:2})`).

---

## 1. Tokens

### Colour

| Token | Hex | Used for |
|---|---|---|
| brand | `#FF6A00` | primary button, active rail item, active chip, qty pill, selected borders, check badge |
| brand-hover | `#F25E00` | primary button hover |
| brand-tint | `#FFF1E6` | icon tiles, add-circle, count pill, type tag |
| brand-tint-2 | `#FFF6EE` | selected card/tile background, drop-zone hover |
| brand-ink | `#9A3412` | text on brand-tint |
| brand-ink-2 | `#C2410C` | large icons on brand-tint (empty states, upload, tiles) |
| ink | `#1C1917` | primary text, rail, active order-type, status pill, toast |
| ink-2 | `#292524` | chip text, form labels, rail hover bg |
| ink-3 | `#44403C` | secondary text, icons |
| muted | `#6B645E` | labels, helper text, placeholder |
| ground | `#F4F3F0` | app background |
| surface | `#FFFFFF` | cards, panels, modals |
| surface-2 | `#FAF9F7` | quiet rows, drop zone |
| line | `#E7E5E4` | card borders, panel dividers, segmented track |
| line-2 | `#D6D3D1` | input/button/chip borders |
| line-3 | `#EFEDEA` | list-row and card inner dividers |
| line-hover | `#A8A29E` | chip/tile hover border |
| card-hover-border | `#B8B2AB` | Cart item card hover border |
| rail-icon | `#D6D3D1` | inactive rail text/icons |
| rail-hover | `#292524` | rail item hover |
| avatar-bg / fg | `#3A332E` / `#FFD9BF` | rail account button |
| disabled-bg / fg | `#EDEBE8` / `#8A837C` | disabled primary |
| disabled-ghost | `#A8A29E` text, `#E7E5E4` border | disabled secondary |
| veg | `#1E8E3E` | veg mark, Live dot |
| nonveg / danger | `#B3261E` | non-veg mark, clear and log-out |
| danger-border | `#E7B4AF` | log-out border |
| danger-hover | `#FDF1F0` | log-out hover |
| scrim | `rgba(28,25,23,.6)` | modal overlay |
| hover-neutral | `#F5F4F2` | ghost/secondary hover |

Table status (card bg / border / dot): blank `#FFFFFF`/`#E7E5E4`/`#9CA3AF` · running `#EEF4FF`/`#BCD1FA`/`#2563EB` · printed `#EAF7EF`/`#B4E0C4`/`#16A34A` · paid `#FFF8DB`/`#EFDB8C`/`#EAB308` · running KOT `#FFF1E6`/`#FFC8A0`/`#FF6A00`.

### Type scale (Manrope)

| Use | px / weight / tracking |
|---|---|
| Page title (h1) | 28 / 800 / -0.01em |
| Total amount (Cart) | 34 / 800 / -0.02em, line-height 1 |
| Order-card amount | 28 / 800 / -0.02em, line-height 1 |
| Modal title | 24 / 800 |
| Panel title, "Ground Floor" | 20 / 800 |
| Table name | 20 / 800 |
| Profile name | 22 / 800 |
| Avatar initials | 34 / 800 |
| Empty-state title | 18 / 800 |
| Item name, line name, order ID value | 16 / 700 (order ID 16 / 800 / .02em) |
| Price, line total | 16 / 800 |
| Body, inputs | 16 / 500 |
| Quick action label | 17 / 700 |
| Customer name on order card | 17 / 700 |
| Buttons | 14 (Details), 15–17 (others) / 800 |
| Chips, segments | 15 / 700 |
| Helper / caption | 13–14 / 500–600 |
| Rail label | 12 / 600, line-height 1.15 |
| Overline label | 12 / 700 / .06em / uppercase |
| Tag, status pill | 12 / 800 / .04em / uppercase |

### Radius
8 (tag, status) · 9 (segment inside track) · 10 (table buttons) · 12 (buttons, inputs, chips, type switch) · 14 (item cards, rail buttons, logo, primary footer buttons, drop zone) · 16 (order/table/profile cards) · 20 (modals) · 999 (pills, circles).

### Spacing
Scale: 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32. Page gutters are 28px on Cart and 32px on the other screens. Grid gaps: Cart items 12, stock tiles 10, order/table cards 16.

---

## 2. App shell and left rail (all screens)

- **Rail:** 96px wide, `#1C1917`, flex column, centered, `gap:8px`, `padding:20px 12px`.
- **Logo tile:** 52×52, radius 14, bg `#FF6A00`, color `#1C1917`, `margin-bottom:16px`, with a 26px storefront icon. This is a placeholder: swap in the real outlet logo.
- **Rail button:** 72×72, `padding:8px 4px`, radius 14, color `#D6D3D1`, flex column, centered, `gap:6px`, label 12/600. Hover bg `#292524`. **Active:** bg `#FF6A00`, color `#1C1917`. Active page gets `aria-current="page"`.
- Order: Cart, Orders, Tables, Stock Out, Raise Ticket, Request Stock. Then a flex spacer, then the account button (52×52 circle, bg `#3A332E`, color `#FFD9BF`, 24px user icon). Active (Profile) turns orange.
- Labels, exactly: `Cart`, `Orders`, `Tables`, `Stock Out`, `Raise Ticket`, `Request Stock`.
- **Main area:** `flex:1; min-width:0`. The page scrolls inside it, never the whole app.

### Icon paths (stroke icons, 24 viewBox)

| Icon | `d` |
|---|---|
| Cart | `M2 3h3l2.7 12.4a1 1 0 0 0 1 .8h8.8a1 1 0 0 0 1-.8L20 7H6M7.5 20a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0M16.5 20a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0` |
| Orders | `M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2zM9 8h6M9 12h6` |
| Tables | `M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z` |
| Stock Out | `M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8` |
| Raise Ticket | `M3 9a2 2 0 0 0 0 6v3a1 1 0 0 0 1 1h16a1 1 0 0 0 1-1v-3a2 2 0 0 1 0-6V6a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1zM13 5v14` |
| Request Stock | `M3 6h11v10H3zM14 9h4l3 3v4h-7M5.2 18a1.8 1.8 0 1 0 3.6 0a1.8 1.8 0 1 0-3.6 0M15.2 18a1.8 1.8 0 1 0 3.6 0a1.8 1.8 0 1 0-3.6 0` |
| Account | `M8 8a4 4 0 1 0 8 0a4 4 0 1 0-8 0M4 21c0-4 3.6-6 8-6s8 2 8 6` |
| Logo (store) | `M4 9l1.5-5h13L20 9M4 9a2.7 2.7 0 0 0 5.3 0 2.7 2.7 0 0 0 5.4 0A2.7 2.7 0 0 0 20 9M5 12v8h14v-8` |
| Search | `M4 11a7 7 0 1 0 14 0a7 7 0 1 0-14 0M20 20l-3.5-3.5` (Cart uses `circle cx=11 cy=11 r=7` plus `M20 20l-3.5-3.5`) |
| Refresh | `M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4` |
| Plus | `M12 5v14M5 12h14` |
| Minus | `M5 12h14` |
| Close | `M6 6l12 12M18 6L6 18` |
| Check | `M5 12l5 5 9-10` |
| Chevron right | `M9 6l6 6-6 6` |
| Eye (Details) | `M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0` |
| Printer | `M7 9V3h10v6M7 17H5a1 1 0 0 1-1-1v-5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v5a1 1 0 0 1-1 1h-2M7 14h10v7H7z` |
| Upload | `M12 16V4M7 9l5-5 5 5M4 16v4h16v-4` |
| Log out | `M9 4H5v16h4M16 8l4 4-4 4M20 12H9` |
| Trash (clear) | `M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3` |
| Notes | `M14 3H6v18h12V7zM14 3v4h4M9 12h6M9 16h6` |
| Takeaway (bag) | `M5 8h14l-1 13H6zM9 8V6a3 3 0 0 1 6 0v2` |
| Dine-in | `M7 3v18M4 3v6a3 3 0 0 0 6 0V3M17 21V3c-2.5 1.5-3.5 4.5-3.5 8H17` |
| Delivery | `M6 17a3 3 0 1 0 0 .01M18 17a3 3 0 1 0 0 .01M6 17l4-8h5l3 8M9 9H7` (circles r=3 at (6,17) and (18,17)) |
| Add customer | `M2 21c0-4 3.5-6 8-6M18 8v6M15 11h6` plus circle cx=10 cy=8 r=4 |
| Expense | `M3 7h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 7l12-3v3M16 14h3` |

---

## 3. Responsive

- ≤1280px: Cart items 4→3 columns; Orders 4→3; Tables 5→4.
- ≤1000px: app becomes a column. The rail turns into a horizontal bar (`width:auto; flex-direction:row; overflow-x:auto`; modals hide it). The Cart order panel goes full width under the items with a top border. Orders and Tables grids become 2 columns; Stock Out tiles become 2 columns. The page scrolls normally.

---

## 4. Screen: Cart

**Layout:** rail | items area (`flex:1`) | order panel (400px).

### 4.1 Items header
`display:flex; align-items:center; flex-wrap:wrap; gap:16px 24px; padding:20px 28px 16px`.
1. `h1` "Cart".
2. **Search**: `flex:1; min-width:240px; max-width:460px; height:52px; padding:0 16px; gap:12px`, white, border 1px `#D6D3D1`, radius 12, color `#6B645E`. Leading 20px search icon. Input is 16/500 with placeholder `Search items`. Focus: border `#1C1917` and the orange glow ring on the container.
3. **Diet segmented control**, `margin-left:auto`. Track: flex, `gap:4px; padding:4px; background:#E7E5E4; radius 12`. Segments: height 44, `padding:0 18px`, radius 9, 15/700, color `#44403C`, transparent. **Active**: bg `#fff`, color `#1C1917`, `box-shadow:0 1px 3px rgba(28,25,23,.18)`. Options in order: `All`, `Veg` (with a 16px veg mark), `Non-veg` (with a 16px non-veg mark), `gap:8px` between icon and text. Default `All`.

### 4.2 Category chips
Row: `display:flex; gap:8px; padding:0 28px 16px; overflow-x:auto`. Chip: height 48, `padding:0 22px`, white, border 1px `#D6D3D1`, radius 12, 15/700, color `#292524`, `white-space:nowrap`. Hover border `#A8A29E`. **Active**: bg and border `#FF6A00`, text `#1C1917`. Order: `All`, `Shakes`, `Cold Coffee`, `Mojito`, `Hot Coffee / Tea`, `Burger`, `Grilled Sandwich`, `Garlic Bread`, `Pizza`. Default `All`.

### 4.3 Item grid
Scroll container: `flex:1; min-height:0; overflow-y:auto; padding:4px 28px 32px`. Grid: 4 columns `repeat(4, minmax(0,1fr))`, `gap:12px`.

**Item card** (one `<button>`): `display:flex; flex-direction:column; justify-content:space-between; gap:14px; min-height:116px; padding:16px; text-align:left`; white; border 1px `#E7E5E4`; radius 14. Hover: border `#B8B2AB`, `box-shadow:0 4px 12px rgba(28,25,23,.08)`. Active press: `transform:scale(.985)`.
- Top row: name (16/700, line-height 1.3) left; diet mark (18px, `margin-top:1px`) right; `gap:10px`; `align-items:flex-start`.
- Bottom row: price left (16/800); right is one of:
  - Not in order: 32×32 circle, bg `#FFF1E6`, color `#9A3412`, 18px plus icon with stroke 2.4.
  - In order: pill, `min-width:40px; height:32px; padding:0 12px`, radius 999, bg `#FF6A00`, color `#1C1917`, 14/800, text `×N`.
- **Selected state** (qty > 0): bg `#FFF6EE`, border `#FF6A00`, `box-shadow: inset 0 0 0 1px #FF6A00`.

**Diet marks** (18×18 viewBox 0 0 18 18): rounded square `x=1 y=1 w=16 h=16 rx=3`, fill white, stroke-width 1.8. Veg: stroke `#1E8E3E` with a filled circle `cx=9 cy=9 r=4.2` in `#1E8E3E`. Non-veg: stroke `#B3261E` with a filled triangle `M9 4.8l4.3 7.7H4.7z` in `#B3261E`.

**Empty result:** centered, padding 72px 0, title "No items found" (18/700, `#1C1917`, mb 6) and "Try a different name or clear the filters." (15/500, `#6B645E`).

**Toast:** `position:absolute; left:50%; bottom:28px; transform:translateX(-50%); padding:14px 22px; radius 12; bg #1C1917; color #fff; 15/700; box-shadow:0 8px 24px rgba(28,25,23,.3)`; `role="status"`; auto-hides after 2.4s. Messages: `Draft saved`, `KOT sent to kitchen`.

### 4.4 Order panel
`width:400px; flex:none; background:#fff; border-left:1px solid #E7E5E4; display:flex; flex-direction:column; min-height:0`.

1. **Header** `padding:20px 24px 14px`, flex, space-between. Left: `h2` "Current order" (20/800) and, only when there are items, a count pill (`height:26px; padding:0 10px; radius 999; bg #FFF1E6; color #9A3412; 13/800`) with text `N item` or `N items`. Right: two 44×44 icon buttons (`gap:8px`, border 1px `#D6D3D1`, radius 12, white): Order notes (color `#44403C`) and Clear order (color `#B3261E`, disabled at opacity .4 when empty).
2. **Order type switch** `display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; padding:0 24px 12px`. Buttons: height 48, border 1px `#D6D3D1`, radius 12, white, color `#292524`, 14/700, icon 18 plus label with `gap:8px`. Options: `Takeaway` (default), `Dine-in`, `Delivery`. **Active**: bg and border `#1C1917`, text `#fff`.
3. **Add customer** row `padding:0 24px 16px`: full-width button, height 48, `padding:0 14px`, border 1px `#E7E5E4`, radius 12, bg `#FAF9F7`, color `#44403C`, 15/600, `gap:10px`: icon, "Add customer" (flex 1), "Optional" (13/600 `#6B645E`). Hover bg `#F5F4F2`.
4. **Line list** `flex:1; min-height:0; overflow-y:auto; padding:0 24px; border-top:1px solid #E7E5E4`. Each line: `padding:14px 0; border-bottom:1px solid #EFEDEA; display:flex; flex-direction:column; gap:10px`.
   - Row 1: name (16/700, line-height 1.3) and line total (16/800, nowrap), space-between, `gap:16px`.
   - Row 2: unit text `₹X each` (14/500 `#6B645E`) left, stepper right.
   - **Stepper:** border 1px `#D6D3D1`, radius 12, `overflow:hidden`. Buttons 44×44 (white, hover `#F5F4F2`, icon 18 with stroke 2.4), and the quantity between them (`min-width:40px; text-align:center; 16/800`). Decrement below 1 removes the line.
   - **Empty state:** centered column, `min-height:240px`, padding 24, `gap:6px`. 88px circle bg `#FFF1E6`, color `#C2410C`, with a 40px cart icon (stroke 1.8), mb 12. Title "Order is empty" (18/800), then "Tap an item on the left to add it." (15/500 `#6B645E`, line-height 1.4).
5. **Footer** `flex:none; padding:20px 24px 24px; border-top:1px solid #E7E5E4; background:#fff`.
   - Total row (`margin-bottom:18px; align-items:flex-end`): left "Total amount" (15/700 `#44403C`) with caption (13/500 `#6B645E`, mt 2): `No items yet` or `N items in this order`. Right: the total in 34/800.
   - Buttons `display:grid; grid-template-columns:1fr 1.5fr; gap:12px`, both height 60:
     - **Save Draft**: border 1.5px `#D6D3D1`, radius 14, white, 16/800, hover `#F5F4F2`.
     - **Save & KOT**: bg `#FF6A00`, radius 14, 17/800, hover `#F25E00`.
     - Both disabled when the order is empty. Disabled primary: `#EDEBE8` bg and `#8A837C` text. Disabled ghost: text `#A8A29E`, border `#E7E5E4`.

### 4.5 Menu (sample)
Items are `[category, name, price, isVeg]`.

- **Shakes:** Chocolate Shake 100 · Banana Shake 100 · Mango Shake 120 · Oreo Shake 120 · Kitkat Shake 120 · Vanilla Shake 120 · Butter Scotch 120 · Blueberry 120 · Bubblegum 120 · Dark Chocolate 130 · Brownie Shake 140 · Strawberry Cheese Cake 140 · Triple Berry Oreo 140 (all veg).
- **Cold Coffee:** Hand Beaten Coffee 90 · Strong Cold Coffee 100 · Vanilla Coffee 110 · Caramel Coffee 110 · Peanut Butter Cold Coffee 120 · Hazelnut Coffee 120 · Java Chip Cold Coffee 140 · Cold Brew (Black Coffee) 80 (all veg).
- **Mojito:** Shikanji 80 · Blood Orange 90 · Masala Lemonade 90 · Lemon Ice Tea 90 · Virgin Mojito 90 · Green Apple Mojito 90 · Watermelon Mojito 90 · Blueberry Mojito 90 (all veg). Prices for the last four are placeholders.
- **Hot Coffee / Tea** (placeholders): Masala Chai 30 · Hot Coffee 50 · Green Tea 40.
- **Burger** (placeholders): Aloo Tikki Burger 70 · Paneer Burger 100 · Chicken Burger 120 (non-veg).
- **Grilled Sandwich** (placeholders): Veg 80 · Paneer 110 · Chicken 130 (non-veg).
- **Garlic Bread** (placeholders): Plain 80 · Cheese 110.
- **Pizza** (placeholders): Margherita 150 · Paneer Tikka 200 · Chicken Tikka 220 (non-veg).

### 4.6 Behaviour
- Tap a card: add 1, or increment if already present. Lines show in the order first added.
- Visible items = category AND diet AND search (case-insensitive substring of the name).
- Clear order empties the cart. Save Draft and Save & KOT empty the cart and show their toast.
- Order type is UI state only in the prototype. Wire it to the real order type.

---

## 5. Screen: Orders

**Header** `padding:24px 32px 16px`, flex, wrap, `gap:16px 20px`, centered. In order: `h1` "Orders" · **Live** pill (height 32, `padding:0 12px`, radius 999, white, border 1px `#D6D3D1`, 14/700, with an 8px `#1E8E3E` dot, `gap:8px`) · refresh icon button (52×52, `margin-left:auto`) · primary **New Takeaway** (height 52, `padding:0 24px`, radius 12, brand, 16/800, plus icon, `gap:8px`).

**Filter chips** `padding:0 32px 16px`, same chip style as Cart. Options: `All Active`, `Drafts`, `Takeaway`, `Table Orders`, `Ready to Serve`, `Pending Payment`, `Settled`. Active chip shows a count badge: `min-width:24px; height:24px; padding:0 6px; radius 999; bg #1C1917; color #fff; 13px` (here `Settled 9`).

**Grid** `padding:4px 32px 32px`, 4 columns, `gap:16px`.

**Order card:** white, border 1px `#E7E5E4`, radius 16, padding 20, flex column, `gap:16px`. Top to bottom:
1. Row: `#ORDERID` (16/800, .02em) · time (13/600 `#6B645E`).
2. Row: type tag `TAKEAWAY` (height 26, `padding:0 10px`, radius 8, bg `#FFF1E6`, color `#9A3412`, 12/800, .04em, uppercase) · relative age (13/600 muted).
3. 1px divider `#EFEDEA`.
4. Row: overline "Customer / table" (12/700 .06em uppercase `#6B645E`, mb 4) over customer name (17/700), and on the right the status pill `SETTLED` (height 28, `padding:0 12px`, radius 8, bg `#1C1917`, color `#fff`, 12/800 .04em uppercase).
5. 1px divider.
6. Row (`align-items:flex-end`): overline "Total payable" over amount (28/800 -0.02em), and the **Details** button (height 44, `padding:0 18px`, border 1.5px `#1C1917`, radius 12, white, 14/800, eye icon, `gap:8px`, hover `#F5F4F2`).

Sample data: `EEAVPGKEGDI4` 11:37 PM ₹190.00 45 days ago · `2U3M53ZYLLU2` 11:30 PM ₹190.00 45 days ago · `MQ58ZB2BK4WK` 02:36 PM ₹120.00 53 days ago · `F4ORKRNIS8YO` 12:11 AM ₹250.00 58 days ago · and four more (₹160, ₹210, ₹140, ₹180). Amounts after the first four are placeholders. Format age as minutes, hours, days.

---

## 6. Screen: Tables

**Header** same shell as Orders. In order: `h1` "Tables" · **legend** (`margin-left:auto`; flex wrap `gap:8px 20px`; each item a 12px status dot plus 14/600 `#44403C` text: `Blank table`, `Running table`, `Printed table`, `Paid table`, `Running KOT table`) · refresh icon button · primary **Take Away**.

**Body** `padding:8px 32px 32px`: `h2` "Ground Floor" (20/800, mb 14), then a grid of 5 columns, `gap:16px`.

**Table card:** radius 16, padding 18, border 1px, min-height 148, flex column, `gap:18px`, `justify-content:space-between`. Background, border and dot colours follow the status table in §1.
- Top row (`align-items:flex-start`): left, table name (20/800) and amount (16/700, mt 2); right, status pill (height 26, `padding:0 10px`, radius 999, white, border `1px solid rgba(28,25,23,.12)`, 12/800, with an 8px status dot, `gap:6px`). Pill labels: `Blank`, `Running`, `Printed`, `Paid`, `KOT running`. Blank cards show `No order` as the amount.
- Bottom row (`gap:10px`): action button (`flex:1; height:44px`; radius 10; bg `#1C1917`; color `#fff`; 14/800; hover `#3A332E`) and, for any non-blank table, a 44×44 print icon button (white, border `1px solid rgba(28,25,23,.18)`, radius 10, color `#44403C`, `aria-label="Print bill"`).
- Blank-table button is outlined: white bg, `#1C1917` text, 1.5px `#D6D3D1` border, hover `#F5F4F2`.
- Action labels: blank `New order` · running `View order` · printed `Settle` · paid `Clear` · KOT `View KOT`.

Sample data: Table 1 ₹1,820.00 paid · Table 2 blank · Table 3 ₹640.00 running · Table 4 ₹1,150.00 printed · Table 5 ₹420.00 KOT · Table 6 blank · Table 7 ₹2,260.00 running · Table 8 blank. Only Table 1 is real, the rest are placeholders.

---

## 7. Modals (Stock Out, Raise Ticket, Request Stock)

The prototype shows each modal over a dimmed, inert Orders screen (a title and a grid of 8 empty white cards, `aria-hidden`). The real app should render the modal over the live current screen.

- **Overlay:** `position:absolute; inset:0; background:rgba(28,25,23,.6); display:flex; align-items:center; justify-content:center; padding:32px`.
- **Modal:** `width:min(960px,100%)` (Raise Ticket `min(760px,100%)`); `max-height:100%`; white; radius 20; `box-shadow:0 24px 64px rgba(28,25,23,.35)`; flex column.
- **Header** `padding:24px 28px 16px`, space-between: `h2` (24/800) · close button 48×48, border 1px `#D6D3D1`, radius 12, white, hover `#F5F4F2`, 20px close icon, `aria-label="Close"`.
- **Body** `padding:0 28px 8px` (Raise Ticket `0 28px 24px`), `overflow-y:auto; min-height:0`.
- **Footer** `padding:20px 28px; border-top:1px solid #E7E5E4`, flex, `gap:12px`. Left: status text (15/700 `#44403C`). Right: **Cancel** (height 56, `padding:0 24px`, border 1.5px `#D6D3D1`, radius 12, white, 16/800) and the primary (height 56, `padding:0 28px`, radius 12, brand, 16/800). Cancel and Close both return to Orders.
- Modals must trap focus, close on Esc, set `role="dialog" aria-modal="true" aria-labelledby`, and return focus to the trigger.

### 7.1 Stock Out
- Title "Stock Out". Search field: height 56, border 1.5px `#D6D3D1`, radius 12, mb 16, `gap:12px`, icon plus input placeholder `Search for products`.
- Product grid: 4 columns, `gap:10px`, `max-height:340px; overflow-y:auto; padding:2px 2px 8px`.
- **Product tile** (button): `min-height:84px; padding:14px 16px; text-align:left`; white; border 1px `#D6D3D1`; radius 12; flex column, centered vertically, `gap:4px`. Name 15/700 (line-height 1.25), size 13/600 `#6B645E` (`Medium` or `Large`). Hover border `#A8A29E`. **Selected**: bg `#FFF6EE`, border `#FF6A00`, `inset 0 0 0 1px #FF6A00`, plus a 22px circle check badge at `top:10px; right:10px` (bg `#FF6A00`, color `#1C1917`, 14px check, stroke 3). Use `aria-pressed`.
- Each product appears once per size, so "Chocolate Shake" has a `Medium` tile and a `Large` tile.
- Footer status: `No products selected` / `1 product selected` / `N products selected`. Primary: **Mark out of stock**, disabled until at least one tile is selected. Prototype starts with 2 selected.

### 7.2 Raise Ticket
- Title "Raise a ticket". Stacked fields with `gap:20px`.
- Labels: 15/700 `#292524`, mb 8, above the field: `Subject`, `Description`, `Attachment` followed by `(optional)` in 600 weight `#6B645E`.
- Subject input: height 56, `padding:0 16px`, border 1.5px `#D6D3D1`, radius 12, 16/500, placeholder `What do you need help with?`.
- Description textarea: height 132, `padding:14px 16px`, line-height 1.5, vertical resize, placeholder `Add details so we can fix it faster`.
- **Drop zone:** height 164, border 2px dashed `#D6D3D1`, radius 14, bg `#FAF9F7`, centered column, `gap:6px`. Hover: border `#FF6A00`, bg `#FFF6EE`. Contents: 48px circle (bg `#FFF1E6`, color `#C2410C`, 24px upload icon, mb 6), line "Browse or drag and drop a file here" (16/700), line ".png, .jpg, .jpeg, .pdf, .doc, .docx" (13/600 `#6B645E`). It must support both click-to-browse and drag-and-drop.
- Footer right only: Cancel and primary **Raise ticket**.

### 7.3 Request Stock
- Title "Request stock". A toolbar row (`gap:12px`, mb 16): search field (flex 1, height 56, placeholder `Search for products`) and a **Cards / List** segmented control (track like Cart's, segments height 48, `padding:0 18px`, 15/700; default `Cards`).
- **Empty state** (when nothing matches): height 300, border 1.5px dashed `#D6D3D1`, radius 14, bg `#FAF9F7`, centered column, `gap:6px`. 72px circle (bg `#FFF1E6`, color `#C2410C`, 32px stock icon, mb 10), "No products found" (18/800), "Search for a product to add it to this request." (15/500 `#6B645E`).
- Footer status `No products selected` (then `N products selected`). Primary **Request stock**, disabled until one product is selected. `margin-top:16px` above the footer.
- Product results use the same tile as Stock Out. The prototype does not design the populated or the List-view states, so build them from the Stock Out tile and the Cart line-item patterns.

---

## 8. Screen: Profile

**Header** `padding:24px 32px 16px`, `h1` "Profile" only. Body `padding:8px 32px 32px`. Content: `max-width:1080px; margin:0 auto; display:grid; grid-template-columns:minmax(0,360px) minmax(0,1fr); gap:20px; align-items:start`. At ≤1000px it becomes one column.

**Left card** (white, border 1px `#E7E5E4`, radius 16, padding 28, centered column):
- Avatar: 96px circle, bg `#FFF1E6`, color `#9A3412`, initials (34/800), mb 14. Initials come from the name (`TP` here).
- Name `testerpostaff None` (22/800), role line `Counter staff` (14/600 `#6B645E`, mt 2). Role is invented, so use real data.
- Detail list: `margin-top:22px; border-top:1px solid #EFEDEA; text-align:left; width:100%`. Each row `padding:14px 0; border-bottom:1px solid #EFEDEA`: overline label (12/700 .06em uppercase `#6B645E`, mb 3) over value (16/700). Rows: `Employee code` → `Not available` (muted `#6B645E`, 600), `Email` → `test4@test.com`, `Mobile` → `9999977777`.
- **Log out** button: `margin-top:22px; width:100%; height:52px`; border 1.5px `#E7B4AF`; radius 12; white; color `#B3261E`; 16/800; icon plus label, `gap:10px`; hover bg `#FDF1F0`.

**Right card** "Quick actions" (white, border 1px `#E7E5E4`, radius 16, padding 8):
- Heading: 13/700 .06em uppercase `#6B645E`, `padding:16px 16px 8px`.
- Rows (links): height 68, `padding:0 16px`, radius 12, `gap:16px`, 17/700, hover bg `#F5F4F2`. Each has a 44×44 tile (bg `#FFF1E6`, color `#C2410C`, radius 12, 20px icon), the label (flex 1), and a chevron (`#78716C`).
- Rows in order: `View Orders` (→ Orders) · `Request Stock` (modal) · `Stock Out` (modal) · `Raise Ticket` (modal) · `Add Expense` (not designed yet).

---

## 9. Accessibility requirements (must keep)

- Real `<button>`, `<a href>`, `<input>` with `<label>`. No clickable `div`/`span`.
- `aria-label` on icon-only buttons (Close, Refresh, Print bill, Order notes, Clear order, Account, Decrease/Increase quantity).
- `aria-pressed` on toggle buttons (chips, segments, order type, product tiles). Diet marks carry `role="img"` and `aria-label` ("Veg" / "Non-veg"). Decorative SVGs get `aria-hidden="true"`.
- Toast is `role="status"`. Modals as in §7.
- Contrast: text at least 4.5:1. `#6B645E` is the lightest allowed grey on white. Dark text on orange only.
- Touch targets at least 44px; primary actions 52–60px.
- Never signal state by colour alone: veg/non-veg shapes, check badges, `×N` counts and status text labels are all required.

---

## 10. Open items for the team

- Placeholder data to replace: Tables 2–8, the order amounts after the first four, non-veg items, and menu items outside Shakes, Cold Coffee and Mojito.
- Real outlet logo (rail tile is a placeholder). The original app showed a broken `outlet-logo` image.
- Not designed: customer picker, order notes sheet, Dine-in table picker, Add Expense screen, populated Request Stock results, List view, tax/discount lines, loading and error states.
- Cart's rail still needs to be wired to the other screens (the other six screens already link).

---

# Appendix A: Verbatim CSS from the prototype

Copy these exactly. Selectors are scoped to `.app`. The Cart screen styles most elements inline, and its inline values are listed in §4.

## A.Main

```css
body{margin:0}
.app *{box-sizing:border-box}
.app{display:flex;height:100vh;min-height:680px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
.app button{font-family:inherit;cursor:pointer;-webkit-tap-highlight-color:transparent}
.app button:focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.app input{font-family:inherit}
.rail-btn:hover{background:#292524 !important}
.rail-btn[aria-current="page"]{background:#FF6A00 !important;color:#1C1917 !important}
.search:focus-within{border-color:#1C1917 !important;box-shadow:0 0 0 4px rgba(255,106,0,.25)}
.search input:focus,.search input:focus-visible{outline:none}
.seg[data-active="true"]{background:#fff !important;color:#1C1917 !important;box-shadow:0 1px 3px rgba(28,25,23,.18)}
.chip:hover{border-color:#A8A29E !important}
.chip[data-active="true"]{background:#FF6A00 !important;border-color:#FF6A00 !important;color:#1C1917 !important}
.card:hover{border-color:#B8B2AB !important;box-shadow:0 4px 12px rgba(28,25,23,.08)}
.card:active{transform:scale(.985)}
.card[data-sel="true"]{background:#FFF6EE !important;border-color:#FF6A00 !important;box-shadow:inset 0 0 0 1px #FF6A00}
.otype:hover{border-color:#A8A29E !important}
.otype[data-active="true"]{background:#1C1917 !important;border-color:#1C1917 !important;color:#fff !important}
.icon-btn:hover:not(:disabled){background:#F5F4F2 !important}
.icon-btn:disabled{opacity:.4;cursor:not-allowed}
.step:hover{background:#F5F4F2 !important}
.ghost-row:hover{background:#F5F4F2 !important}
.btn-ghost:hover:not(:disabled){background:#F5F4F2 !important}
.btn-primary:hover:not(:disabled){background:#F25E00 !important}
.btn-primary:disabled{background:#EDEBE8 !important;color:#8A837C !important;cursor:not-allowed}
.btn-ghost:disabled{color:#A8A29E !important;border-color:#E7E5E4 !important;cursor:not-allowed}
.lines::-webkit-scrollbar,.grid-scroll::-webkit-scrollbar{width:10px}
.lines::-webkit-scrollbar-thumb,.grid-scroll::-webkit-scrollbar-thumb{background:#D6D3D1;border-radius:8px;border:3px solid transparent;background-clip:content-box}
@media (max-width:1280px){.item-grid{grid-template-columns:repeat(3,minmax(0,1fr)) !important}}
@media (max-width:1000px){
.app{flex-direction:column;height:auto}
.rail{width:auto !important;flex-direction:row !important;overflow-x:auto;padding:12px !important}
.panel{width:auto !important;border-left:0 !important;border-top:1px solid #E7E5E4}
.grid-scroll{overflow:visible !important}
.item-grid{grid-template-columns:repeat(2,minmax(0,1fr)) !important}
}
```

## A.Orders

```css
body{margin:0}
.app *{box-sizing:border-box}
.app{position:relative;display:flex;height:100vh;min-height:720px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
.app a,.app button{font-family:inherit;cursor:pointer;text-decoration:none}
.app :is(a,button,input,textarea):focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.ic{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.rail{width:96px;flex:none;background:#1C1917;display:flex;flex-direction:column;align-items:center;gap:8px;padding:20px 12px}
.logo{width:52px;height:52px;border-radius:14px;background:#FF6A00;color:#1C1917;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.rb{width:72px;height:72px;padding:8px 4px;border-radius:14px;color:#D6D3D1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:12px;font-weight:600;line-height:1.15;text-align:center}
.rb .ic{width:24px;height:24px}
.rb:hover{background:#292524}
.rb[data-active="true"]{background:#FF6A00;color:#1C1917}
.rb.av{width:52px;height:52px;padding:0;border-radius:999px;background:#3A332E;color:#FFD9BF}
.rb.av[data-active="true"]{background:#FF6A00;color:#1C1917}
.main{flex:1;min-width:0;display:flex;flex-direction:column}
.top{display:flex;align-items:center;flex-wrap:wrap;gap:16px 20px;padding:24px 32px 16px}
.top h1{margin:0;font-size:28px;font-weight:800;letter-spacing:-.01em}
.sp{margin-left:auto}
.live{height:32px;padding:0 12px;border-radius:999px;background:#fff;border:1px solid #D6D3D1;display:flex;align-items:center;gap:8px;font-size:14px;font-weight:700}
.live i{width:8px;height:8px;border-radius:999px;background:#1E8E3E}
.btn{height:52px;padding:0 24px;border:0;border-radius:12px;background:#FF6A00;color:#1C1917;font-size:16px;font-weight:800;display:inline-flex;align-items:center;gap:8px}
.btn:hover{background:#F25E00}
.btn2{height:44px;padding:0 18px;border:1.5px solid #1C1917;border-radius:12px;background:#fff;color:#1C1917;font-size:14px;font-weight:800;display:inline-flex;align-items:center;gap:8px}
.btn2:hover{background:#F5F4F2}
.ibtn{width:52px;height:52px;border:1px solid #D6D3D1;border-radius:12px;background:#fff;color:#44403C;display:inline-flex;align-items:center;justify-content:center}
.ibtn:hover{background:#F5F4F2}
.chips{display:flex;gap:8px;padding:0 32px 16px;overflow-x:auto;flex:none}
.chip{flex:none;height:48px;padding:0 22px;background:#fff;border:1px solid #D6D3D1;border-radius:12px;color:#292524;font-size:15px;font-weight:700;display:flex;align-items:center;gap:10px;white-space:nowrap}
.chip:hover{border-color:#A8A29E}
.chip[data-active="true"]{background:#FF6A00;border-color:#FF6A00;color:#1C1917}
.chip b{min-width:24px;height:24px;padding:0 6px;border-radius:999px;background:#1C1917;color:#fff;font-size:13px;display:flex;align-items:center;justify-content:center}
.scroll{flex:1;min-height:0;overflow-y:auto;padding:4px 32px 32px}
.ogrid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.ocard{background:#fff;border:1px solid #E7E5E4;border-radius:16px;padding:20px;display:flex;flex-direction:column;gap:16px}
.row{display:flex;align-items:center;justify-content:space-between;gap:12px}
.oid{font-size:16px;font-weight:800;letter-spacing:.02em}
.muted{font-size:13px;font-weight:600;color:#6B645E}
.tag{height:26px;padding:0 10px;border-radius:8px;background:#FFF1E6;color:#9A3412;font-size:12px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;display:flex;align-items:center}
.sep{height:1px;background:#EFEDEA}
.lab{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#6B645E;margin-bottom:4px}
.val{font-size:17px;font-weight:700}
.status{height:28px;padding:0 12px;border-radius:8px;background:#1C1917;color:#fff;font-size:12px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;display:flex;align-items:center}
.amt{font-size:28px;font-weight:800;letter-spacing:-.02em;line-height:1}
@media (max-width:1280px){.ogrid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:1000px){.app{flex-direction:column;height:auto}.rail{width:auto;flex-direction:row;overflow-x:auto}.ogrid{grid-template-columns:repeat(2,minmax(0,1fr))}.scroll{overflow:visible}}
```

## A.Tables

```css
body{margin:0}
.app *{box-sizing:border-box}
.app{position:relative;display:flex;height:100vh;min-height:720px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
.app a,.app button{font-family:inherit;cursor:pointer;text-decoration:none}
.app :is(a,button,input,textarea):focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.ic{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.rail{width:96px;flex:none;background:#1C1917;display:flex;flex-direction:column;align-items:center;gap:8px;padding:20px 12px}
.logo{width:52px;height:52px;border-radius:14px;background:#FF6A00;color:#1C1917;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.rb{width:72px;height:72px;padding:8px 4px;border-radius:14px;color:#D6D3D1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:12px;font-weight:600;line-height:1.15;text-align:center}
.rb .ic{width:24px;height:24px}
.rb:hover{background:#292524}
.rb[data-active="true"]{background:#FF6A00;color:#1C1917}
.rb.av{width:52px;height:52px;padding:0;border-radius:999px;background:#3A332E;color:#FFD9BF}
.rb.av[data-active="true"]{background:#FF6A00;color:#1C1917}
.main{flex:1;min-width:0;display:flex;flex-direction:column}
.top{display:flex;align-items:center;flex-wrap:wrap;gap:16px 20px;padding:24px 32px 16px}
.top h1{margin:0;font-size:28px;font-weight:800;letter-spacing:-.01em}
.sp{margin-left:auto}
.btn{height:52px;padding:0 24px;border:0;border-radius:12px;background:#FF6A00;color:#1C1917;font-size:16px;font-weight:800;display:inline-flex;align-items:center;gap:8px}
.btn:hover{background:#F25E00}
.ibtn{width:52px;height:52px;border:1px solid #D6D3D1;border-radius:12px;background:#fff;color:#44403C;display:inline-flex;align-items:center;justify-content:center}
.ibtn:hover{background:#F5F4F2}
.legend{display:flex;align-items:center;flex-wrap:wrap;gap:8px 20px;margin-left:auto;padding:0 4px}
.lg{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:#44403C}
.dot{width:12px;height:12px;border-radius:999px;background:#9CA3AF;flex:none}
.dot[data-s="running"]{background:#2563EB}
.dot[data-s="printed"]{background:#16A34A}
.dot[data-s="paid"]{background:#EAB308}
.dot[data-s="kot"]{background:#FF6A00}
.scroll{flex:1;min-height:0;overflow-y:auto;padding:8px 32px 32px}
.scroll h2{margin:0 0 14px;font-size:20px;font-weight:800}
.tgrid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:16px}
.tcard{background:#fff;border:1px solid #E7E5E4;border-radius:16px;padding:18px;display:flex;flex-direction:column;gap:18px;min-height:148px;justify-content:space-between}
.tcard[data-s="running"]{background:#EEF4FF;border-color:#BCD1FA}
.tcard[data-s="printed"]{background:#EAF7EF;border-color:#B4E0C4}
.tcard[data-s="paid"]{background:#FFF8DB;border-color:#EFDB8C}
.tcard[data-s="kot"]{background:#FFF1E6;border-color:#FFC8A0}
.row{display:flex;align-items:center;justify-content:space-between;gap:10px}
.tn{font-size:20px;font-weight:800}
.amt{font-size:16px;font-weight:700;margin-top:2px}
.pill{height:26px;padding:0 10px;border-radius:999px;background:#fff;border:1px solid rgba(28,25,23,.12);display:flex;align-items:center;gap:6px;font-size:12px;font-weight:800;white-space:nowrap}
.pill .dot{width:8px;height:8px}
.tbtn{flex:1;height:44px;border:0;border-radius:10px;background:#1C1917;color:#fff;font-size:14px;font-weight:800}
.tbtn:hover{background:#3A332E}
.tcard[data-s="blank"] .tbtn{background:#fff;color:#1C1917;border:1.5px solid #D6D3D1}
.tcard[data-s="blank"] .tbtn:hover{background:#F5F4F2}
.pbtn{width:44px;height:44px;border:1px solid rgba(28,25,23,.18);border-radius:10px;background:#fff;color:#44403C;display:flex;align-items:center;justify-content:center}
@media (max-width:1280px){.tgrid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media (max-width:1000px){.app{flex-direction:column;height:auto}.rail{width:auto;flex-direction:row;overflow-x:auto}.tgrid{grid-template-columns:repeat(2,minmax(0,1fr))}.scroll{overflow:visible}}
```

## A.StockOut

```css
body{margin:0}
.app *{box-sizing:border-box}
.app{position:relative;display:flex;height:100vh;min-height:720px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased;overflow:hidden}
.app a,.app button{font-family:inherit;cursor:pointer;text-decoration:none}
.app :is(a,button,input,textarea):focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.ic{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.rail{width:96px;flex:none;background:#1C1917;display:flex;flex-direction:column;align-items:center;gap:8px;padding:20px 12px}
.logo{width:52px;height:52px;border-radius:14px;background:#FF6A00;color:#1C1917;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.rb{width:72px;height:72px;padding:8px 4px;border-radius:14px;color:#D6D3D1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:12px;font-weight:600;line-height:1.15;text-align:center}
.rb .ic{width:24px;height:24px}
.rb:hover{background:#292524}
.rb[data-active="true"]{background:#FF6A00;color:#1C1917}
.rb.av{width:52px;height:52px;padding:0;border-radius:999px;background:#3A332E;color:#FFD9BF}
.main{flex:1;min-width:0;padding:32px}
.main h1{margin:0 0 24px;font-size:28px;font-weight:800}
.skel-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.skel{height:200px;border-radius:16px;background:#fff;border:1px solid #E7E5E4}
.overlay{position:absolute;inset:0;background:rgba(28,25,23,.6);display:flex;align-items:center;justify-content:center;padding:32px}
.modal{width:min(960px,100%);max-height:100%;background:#fff;border-radius:20px;box-shadow:0 24px 64px rgba(28,25,23,.35);display:flex;flex-direction:column}
.mh{display:flex;align-items:center;justify-content:space-between;padding:24px 28px 16px}
.mh h2{margin:0;font-size:24px;font-weight:800}
.close{width:48px;height:48px;border:1px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;display:flex;align-items:center;justify-content:center}
.close:hover{background:#F5F4F2}
.mb{padding:0 28px 8px;overflow-y:auto;min-height:0}
.field{height:56px;display:flex;align-items:center;gap:12px;padding:0 16px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;color:#6B645E;margin-bottom:16px}
.field:focus-within{border-color:#1C1917;box-shadow:0 0 0 4px rgba(255,106,0,.25)}
.field input{flex:1;min-width:0;height:100%;border:0;background:transparent;font-size:16px;font-weight:500;color:#1C1917;font-family:inherit}
.field input:focus-visible{outline:none}
.pgrid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;max-height:340px;overflow-y:auto;padding:2px 2px 8px}
.pc{position:relative;min-height:84px;padding:14px 16px;text-align:left;border:1px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;display:flex;flex-direction:column;justify-content:center;gap:4px}
.pc:hover{border-color:#A8A29E}
.pc[data-sel="true"]{background:#FFF6EE;border-color:#FF6A00;box-shadow:inset 0 0 0 1px #FF6A00}
.pc b{font-size:15px;font-weight:700;line-height:1.25}
.pc span{font-size:13px;font-weight:600;color:#6B645E}
.pc i{position:absolute;top:10px;right:10px;width:22px;height:22px;border-radius:999px;background:#FF6A00;color:#1C1917;display:none;align-items:center;justify-content:center}
.pc[data-sel="true"] i{display:flex}
.pc i .ic{width:14px;height:14px;stroke-width:3}
.mf{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:20px 28px;border-top:1px solid #E7E5E4}
.cnt{font-size:15px;font-weight:700;color:#44403C}
.btn{height:56px;padding:0 28px;border:0;border-radius:12px;background:#FF6A00;color:#1C1917;font-size:16px;font-weight:800}
.btn:hover{background:#F25E00}
.btn2{height:56px;padding:0 24px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;font-size:16px;font-weight:800}
.btn2:hover{background:#F5F4F2}
.btn:disabled{background:#EDEBE8;color:#8A837C;cursor:not-allowed}
@media (max-width:1000px){.pgrid{grid-template-columns:repeat(2,minmax(0,1fr))}.rail{display:none}}
```

## A.RaiseTicket

```css
body{margin:0}
.app *{box-sizing:border-box}
.app{position:relative;display:flex;height:100vh;min-height:720px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased;overflow:hidden}
.app a,.app button{font-family:inherit;cursor:pointer;text-decoration:none}
.app :is(a,button,input,textarea):focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.ic{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.rail{width:96px;flex:none;background:#1C1917;display:flex;flex-direction:column;align-items:center;gap:8px;padding:20px 12px}
.logo{width:52px;height:52px;border-radius:14px;background:#FF6A00;color:#1C1917;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.rb{width:72px;height:72px;padding:8px 4px;border-radius:14px;color:#D6D3D1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:12px;font-weight:600;line-height:1.15;text-align:center}
.rb .ic{width:24px;height:24px}
.rb:hover{background:#292524}
.rb[data-active="true"]{background:#FF6A00;color:#1C1917}
.rb.av{width:52px;height:52px;padding:0;border-radius:999px;background:#3A332E;color:#FFD9BF}
.main{flex:1;min-width:0;padding:32px}
.main h1{margin:0 0 24px;font-size:28px;font-weight:800}
.skel-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.skel{height:200px;border-radius:16px;background:#fff;border:1px solid #E7E5E4}
.overlay{position:absolute;inset:0;background:rgba(28,25,23,.6);display:flex;align-items:center;justify-content:center;padding:32px}
.modal{width:min(760px,100%);max-height:100%;background:#fff;border-radius:20px;box-shadow:0 24px 64px rgba(28,25,23,.35);display:flex;flex-direction:column}
.mh{display:flex;align-items:center;justify-content:space-between;padding:24px 28px 16px}
.mh h2{margin:0;font-size:24px;font-weight:800}
.close{width:48px;height:48px;border:1px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;display:flex;align-items:center;justify-content:center}
.close:hover{background:#F5F4F2}
.mb{padding:0 28px 24px;overflow-y:auto;min-height:0;display:flex;flex-direction:column;gap:20px}
.lab{display:block;font-size:15px;font-weight:700;color:#292524;margin-bottom:8px}
.lab small{font-weight:600;color:#6B645E}
.in{width:100%;height:56px;padding:0 16px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;font-family:inherit;font-size:16px;font-weight:500;color:#1C1917}
.in:focus{outline:none;border-color:#1C1917;box-shadow:0 0 0 4px rgba(255,106,0,.25)}
textarea.in{height:132px;padding:14px 16px;resize:vertical;line-height:1.5}
.drop{height:164px;border:2px dashed #D6D3D1;border-radius:14px;background:#FAF9F7;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;text-align:center;color:#44403C}
.drop:hover{border-color:#FF6A00;background:#FFF6EE}
.drop .up{width:48px;height:48px;border-radius:999px;background:#FFF1E6;color:#C2410C;display:flex;align-items:center;justify-content:center;margin-bottom:6px}
.drop b{font-size:16px;font-weight:700}
.drop span{font-size:13px;font-weight:600;color:#6B645E}
.mf{display:flex;align-items:center;justify-content:flex-end;gap:12px;padding:20px 28px;border-top:1px solid #E7E5E4}
.btn{height:56px;padding:0 32px;border:0;border-radius:12px;background:#FF6A00;color:#1C1917;font-size:16px;font-weight:800}
.btn:hover{background:#F25E00}
.btn2{height:56px;padding:0 24px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;font-size:16px;font-weight:800;display:flex;align-items:center}
.btn2:hover{background:#F5F4F2}
@media (max-width:1000px){.rail{display:none}}
```

## A.RequestStock

```css
body{margin:0}
.app *{box-sizing:border-box}
.app{position:relative;display:flex;height:100vh;min-height:720px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased;overflow:hidden}
.app a,.app button{font-family:inherit;cursor:pointer;text-decoration:none}
.app :is(a,button,input,textarea):focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.ic{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.rail{width:96px;flex:none;background:#1C1917;display:flex;flex-direction:column;align-items:center;gap:8px;padding:20px 12px}
.logo{width:52px;height:52px;border-radius:14px;background:#FF6A00;color:#1C1917;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.rb{width:72px;height:72px;padding:8px 4px;border-radius:14px;color:#D6D3D1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:12px;font-weight:600;line-height:1.15;text-align:center}
.rb .ic{width:24px;height:24px}
.rb:hover{background:#292524}
.rb[data-active="true"]{background:#FF6A00;color:#1C1917}
.rb.av{width:52px;height:52px;padding:0;border-radius:999px;background:#3A332E;color:#FFD9BF}
.main{flex:1;min-width:0;padding:32px}
.main h1{margin:0 0 24px;font-size:28px;font-weight:800}
.skel-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.skel{height:200px;border-radius:16px;background:#fff;border:1px solid #E7E5E4}
.overlay{position:absolute;inset:0;background:rgba(28,25,23,.6);display:flex;align-items:center;justify-content:center;padding:32px}
.modal{width:min(960px,100%);max-height:100%;background:#fff;border-radius:20px;box-shadow:0 24px 64px rgba(28,25,23,.35);display:flex;flex-direction:column}
.mh{display:flex;align-items:center;justify-content:space-between;padding:24px 28px 16px}
.mh h2{margin:0;font-size:24px;font-weight:800}
.close{width:48px;height:48px;border:1px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;display:flex;align-items:center;justify-content:center}
.close:hover{background:#F5F4F2}
.mb{padding:0 28px 8px;min-height:0}
.bar{display:flex;gap:12px;align-items:center;margin-bottom:16px}
.field{flex:1;height:56px;display:flex;align-items:center;gap:12px;padding:0 16px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;color:#6B645E}
.field:focus-within{border-color:#1C1917;box-shadow:0 0 0 4px rgba(255,106,0,.25)}
.field input{flex:1;min-width:0;height:100%;border:0;background:transparent;font-size:16px;font-weight:500;color:#1C1917;font-family:inherit}
.field input:focus-visible{outline:none}
.seg{display:flex;gap:4px;padding:4px;background:#E7E5E4;border-radius:12px}
.seg button{height:48px;padding:0 18px;border:0;border-radius:9px;background:transparent;color:#44403C;font-size:15px;font-weight:700;display:flex;align-items:center;gap:8px}
.seg button[data-active="true"]{background:#fff;color:#1C1917;box-shadow:0 1px 3px rgba(28,25,23,.18)}
.empty{height:300px;border:1.5px dashed #D6D3D1;border-radius:14px;background:#FAF9F7;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;text-align:center}
.empty .ring{width:72px;height:72px;border-radius:999px;background:#FFF1E6;color:#C2410C;display:flex;align-items:center;justify-content:center;margin-bottom:10px}
.empty b{font-size:18px;font-weight:800}
.empty span{font-size:15px;font-weight:500;color:#6B645E}
.mf{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:20px 28px;border-top:1px solid #E7E5E4;margin-top:16px}
.cnt{font-size:15px;font-weight:700;color:#44403C}
.btn{height:56px;padding:0 28px;border:0;border-radius:12px;background:#FF6A00;color:#1C1917;font-size:16px;font-weight:800}
.btn:disabled{background:#EDEBE8;color:#8A837C;cursor:not-allowed}
.btn2{height:56px;padding:0 24px;border:1.5px solid #D6D3D1;border-radius:12px;background:#fff;color:#1C1917;font-size:16px;font-weight:800;display:flex;align-items:center}
.btn2:hover{background:#F5F4F2}
@media (max-width:1000px){.rail{display:none}}
```

## A.Profile

```css
body{margin:0}
.app *{box-sizing:border-box}
.app{position:relative;display:flex;height:100vh;min-height:720px;background:#F4F3F0;color:#1C1917;font-family:'Manrope',system-ui,sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
.app a,.app button{font-family:inherit;cursor:pointer;text-decoration:none;color:inherit}
.app :is(a,button,input,textarea):focus-visible{outline:3px solid #1C1917;outline-offset:2px}
.ic{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.rail{width:96px;flex:none;background:#1C1917;display:flex;flex-direction:column;align-items:center;gap:8px;padding:20px 12px}
.logo{width:52px;height:52px;border-radius:14px;background:#FF6A00;color:#1C1917;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.rb{width:72px;height:72px;padding:8px 4px;border-radius:14px;color:#D6D3D1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:12px;font-weight:600;line-height:1.15;text-align:center}
.rb .ic{width:24px;height:24px}
.rb:hover{background:#292524}
.rb[data-active="true"]{background:#FF6A00;color:#1C1917}
.rb.av{width:52px;height:52px;padding:0;border-radius:999px;background:#3A332E;color:#FFD9BF}
.rb.av[data-active="true"]{background:#FF6A00;color:#1C1917}
.main{flex:1;min-width:0;display:flex;flex-direction:column}
.top{padding:24px 32px 16px}
.top h1{margin:0;font-size:28px;font-weight:800;letter-spacing:-.01em}
.scroll{flex:1;min-height:0;overflow-y:auto;padding:8px 32px 32px}
.wrap{max-width:1080px;margin:0 auto;display:grid;grid-template-columns:minmax(0,360px) minmax(0,1fr);gap:20px;align-items:start}
.card{background:#fff;border:1px solid #E7E5E4;border-radius:16px}
.me{padding:28px;display:flex;flex-direction:column;align-items:center;text-align:center}
.avatar{width:96px;height:96px;border-radius:999px;background:#FFF1E6;color:#9A3412;font-size:34px;font-weight:800;display:flex;align-items:center;justify-content:center;margin-bottom:14px}
.me h2{margin:0;font-size:22px;font-weight:800}
.role{font-size:14px;font-weight:600;color:#6B645E;margin-top:2px}
.kv{width:100%;margin-top:22px;border-top:1px solid #EFEDEA;text-align:left}
.kv div{padding:14px 0;border-bottom:1px solid #EFEDEA}
.kv span{display:block;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#6B645E;margin-bottom:3px}
.kv b{font-size:16px;font-weight:700}
.kv .na{color:#6B645E;font-weight:600}
.logout{margin-top:22px;width:100%;height:52px;border:1.5px solid #E7B4AF;border-radius:12px;background:#fff;color:#B3261E !important;font-size:16px;font-weight:800;display:flex;align-items:center;justify-content:center;gap:10px}
.logout:hover{background:#FDF1F0}
.acts{padding:8px}
.acts h3{margin:0;padding:16px 16px 8px;font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#6B645E}
.act{height:68px;padding:0 16px;border-radius:12px;display:flex;align-items:center;gap:16px;font-size:17px;font-weight:700}
.act:hover{background:#F5F4F2}
.act .tile{width:44px;height:44px;border-radius:12px;background:#FFF1E6;color:#C2410C;display:flex;align-items:center;justify-content:center}
.act .grow{flex:1}
.act .chev{color:#78716C}
@media (max-width:1000px){.app{flex-direction:column;height:auto}.rail{width:auto;flex-direction:row;overflow-x:auto}.wrap{grid-template-columns:minmax(0,1fr)}.scroll{overflow:visible}}
```
