# POS Counter: Design Spec for Frontend

Reference for implementing the redesigned counter screens. The visual source of truth is the "POS Counter Redesign" canvas. The exact CSS values below come from that prototype, so match them 1:1.

Target: touch-first counter display, landscape, 1280–1440px wide. Must still reflow at phone width.

---

## 1. Principles

1. **Orange is a signal, not decoration.** It marks the active nav item, the selected state, items in the order, and the single primary action per screen. Everything else is neutral.
2. **Blocky and modular.** Everything sits in a rectangular card or tile on a flat grey ground. Use borders rather than shadows to separate things.
3. **Touch first.** Every tappable target is at least 44px. Primary actions are 52–60px.
4. **Never rely on colour alone.** Veg and non-veg use different shapes. Selected items get an outline plus a count or check. Table status gets a label, not just a colour.
5. **One primary action per screen.** There is one filled orange button; all others are outlined or ghost.
6. **Disabled means grey.** Actions that can't run yet stay grey until they can.

---

## 2. Tokens

### Colour

| Token | Hex | Use |
|---|---|---|
| `--brand` | `#FF6A00` | Primary buttons, active nav, selected chip, quantity badge |
| `--brand-hover` | `#F25E00` | Primary hover |
| `--brand-tint` | `#FFF1E6` | Icon tiles, add-button circle, count pill background |
| `--brand-tint-2` | `#FFF6EE` | Selected card and chip background |
| `--brand-ink` | `#9A3412` | Text on brand-tint (passes contrast) |
| `--ink` | `#1C1917` | Primary text, rail background, text on orange |
| `--ink-2` | `#44403C` | Secondary text, icons |
| `--ink-3` | `#6B645E` | Labels, helper text (min contrast 4.5:1 on white) |
| `--ground` | `#F4F3F0` | App background |
| `--surface` | `#FFFFFF` | Cards, panels, modals |
| `--surface-2` | `#FAF9F7` | Quiet rows, drop zones |
| `--line` | `#E7E5E4` | Card borders, dividers |
| `--line-2` | `#D6D3D1` | Input and button borders |
| `--line-3` | `#EFEDEA` | List-row dividers |
| `--disabled-bg` / `--disabled-fg` | `#EDEBE8` / `#8A837C` | Disabled buttons |
| `--veg` | `#1E8E3E` | Veg symbol |
| `--nonveg` | `#B3261E` | Non-veg symbol, destructive text |

**Text on orange is always `#1C1917`, never white.** White on `#FF6A00` is about 2.9:1 and fails.

**Table status colours** (card background / border / dot):

| Status | Background | Border | Dot |
|---|---|---|---|
| Blank | `#FFFFFF` | `#E7E5E4` | `#9CA3AF` |
| Running | `#EEF4FF` | `#BCD1FA` | `#2563EB` |
| Printed | `#EAF7EF` | `#B4E0C4` | `#16A34A` |
| Paid | `#FFF8DB` | `#EFDB8C` | `#EAB308` |
| Running KOT | `#FFF1E6` | `#FFC8A0` | `#FF6A00` |

### Type

Font: **Manrope** (Google Fonts, weights 500, 600, 700, 800). Fallback: `system-ui, sans-serif`.
Use `font-variant-numeric: tabular-nums` everywhere so amounts and quantities align.

| Role | Size / weight |
|---|---|
| Page title | 28 / 800, letter-spacing −0.01em |
| Modal title | 24 / 800 |
| Panel title, section heading | 20 / 800 |
| Total amount | 34 / 800, letter-spacing −0.02em |
| Order-card amount | 28 / 800 |
| Item name, line name | 16 / 700 |
| Price | 16 / 800 |
| Body, input | 16 / 500 |
| Button label | 15–17 / 800 |
| Chip label | 15 / 700 |
| Helper text | 13–14 / 500–600 |
| Overline label (UPPERCASE) | 12 / 700, letter-spacing 0.06em |

### Spacing, radius, elevation

- Spacing scale: 4, 8, 12, 16, 20, 24, 28, 32. Page gutter is 28–32px. Grid gaps are 10–16px.
- Radius: 8 (tags, status) · 10–12 (buttons, inputs, chips) · 14–16 (cards) · 20 (modals) · 999 (pills, avatars).
- Elevation: cards use a border and no shadow. Hover on a card adds `0 4px 12px rgba(28,25,23,.08)`. Modals use `0 24px 64px rgba(28,25,23,.35)` on a `rgba(28,25,23,.6)` scrim. Toasts use `0 8px 24px rgba(28,25,23,.3)`.
- Focus ring: `3px solid #1C1917`, offset 2px, on all interactive elements. Text inputs instead get a `#1C1917` border plus a `0 0 0 4px rgba(255,106,0,.25)` glow.

### Sizes

| Thing | Size |
|---|---|
| Left rail | 96px wide, `#1C1917` |
| Rail button | 72 × 72, radius 14 |
| Logo tile / avatar button | 52 × 52 |
| Order panel (Cart) | 400px wide |
| Input / search | 52–56px high |
| Chip | 48px high |
| Segmented control button | 44–48px high |
| Stepper button | 44 × 44 |
| Primary action button | 52px (page), 56–60px (modal, cart footer) |
| Item card min-height | 116px |

---

## 3. Layout

**App shell** (all screens): a flex row with the 96px rail on the left and the main area on the right (`flex:1; min-width:0`). The app height is `100vh`, and the content area scrolls, not the page.

**Rail** order, top to bottom: logo tile, Cart, Orders, Tables, Stock Out, Raise Ticket, Request Stock, then a spacer, then the account avatar. The active item is orange with dark text. Inactive items are `#D6D3D1` and get `#292524` on hover. Icons are 24px stroke icons, and the label is 12/600 below the icon.

**Breakpoints**
- At 1280px and below, item grids drop from 4 columns to 3 (Table grid: 5 to 4).
- At 1000px and below, the rail becomes a horizontal bar and the Cart order panel stacks under the items. Order grids go to 2 columns.

---

## 4. Components

### Buttons
- **Primary:** `#FF6A00` background, `#1C1917` text, 800 weight, radius 12.
- **Secondary:** white background, 1.5px `#D6D3D1` border, `#1C1917` text. On order cards, use a 1.5px `#1C1917` border.
- **Icon button:** 44–52px square, 1px `#D6D3D1` border, white background.
- **Destructive:** white background, `#E7B4AF` border, `#B3261E` text.
- **Disabled:** `#EDEBE8` background, `#8A837C` text, `cursor:not-allowed`.

### Search field
52–56px high, white, 1px `#D6D3D1` border, radius 12, leading search icon. On focus it gets the ink border and the orange glow.

### Segmented control (diet filter, view toggle)
Track `#E7E5E4`, 4px padding, radius 12. The active segment is white with `0 1px 3px rgba(28,25,23,.18)`.
- Diet filter: **All · Veg · Non-veg**. This replaces the two separate toggles, so a "both on" state can't happen.

### Category chip
48px high, radius 12, white with 1px `#D6D3D1` border. Active: `#FF6A00` fill and border, dark text. Use `aria-pressed`. The row scrolls horizontally, and the "All" chip comes first.

### Item card (Cart)
Whole card is one `<button>`. White, 1px `#E7E5E4` border, radius 14, padding 16.
- Top row: name (16/700) with the veg or non-veg mark at the right.
- Bottom row: price (16/800) with a 32px circle.
  - Not in cart: `#FFF1E6` circle with a plus icon.
  - In cart: orange pill showing `×N`. The card gets a `#FF6A00` border, an inset 1px ring, and `#FFF6EE` background.
- Tapping adds 1. Pressed state: `scale(.985)`.

### Veg / non-veg mark
18px rounded square with a 1.8px border. Veg: green border and green circle inside. Non-veg: red border and red triangle inside. Always include `role="img"` and `aria-label`.

### Order panel (Cart, right)
Top to bottom:
1. Header: "Current order", an item-count pill, an order-notes icon button, and a clear icon button (disabled when empty).
2. Order type switch: **Takeaway · Dine-in · Delivery**, 3 equal buttons. Active is dark (`#1C1917`, white text).
3. "Add customer" row (optional).
4. Line items (scrollable): name and line total, then the unit price and a stepper. The stepper is `−` / qty / `+`, in a bordered pill with 44px buttons. Going below 1 removes the line.
5. Footer: "Total amount" with a "N items in this order" caption, the total at 34/800, then **Save Draft** (secondary, 1 part) and **Save & KOT** (primary, 1.5 parts), both 60px.
6. Empty state: circular tinted icon, "Order is empty", and "Tap an item on the left to add it."

### Order card (Orders)
White, 1px `#E7E5E4` border, radius 16, padding 20. Sections separated by 1px `#EFEDEA` lines:
1. Order ID (16/800, with `#` prefix) and time.
2. Type tag (`#FFF1E6` / `#9A3412`, uppercase 12/800) and relative age.
3. Overline "Customer / table", name, and a status pill (`#1C1917` background, white text).
4. Overline "Total payable", amount (28/800), and a secondary **Details** button.

Filter chips above the grid are All Active, Drafts, Takeaway, Table Orders, Ready to Serve, Pending Payment and Settled. The active chip is orange, and chips with counts show a dark circular count badge.

### Table card (Tables)
Radius 16, padding 18, min-height 148, tinted per status (see tokens). Top: table name (20/800), amount (16/700), and a status pill (white, with a dot and a text label). Bottom: a 44px dark action button with a label that depends on status, plus a 44px print icon button when a bill exists.

| Status | Action label |
|---|---|
| Blank | New order (white button, outlined) |
| Running | View order |
| Printed | Settle |
| Paid | Clear |
| Running KOT | View KOT |

The legend sits in the header with a dot and a label for each status, plus a refresh icon button and the primary **Take Away** button.

### Modal (Stock Out, Raise Ticket, Request Stock)
Centered, radius 20, max-width 960 (Stock Out, Request Stock) or 760 (Raise Ticket), white. Title at the top left and a 48px close button at the top right. A footer with a top border holds, on the left, a status text (for example "2 products selected"), and on the right a **Cancel** secondary button and the primary action. The body scrolls and the header and footer stay fixed. The scrim is `rgba(28,25,23,.6)`. Closing returns to the screen behind it.

- **Stock Out:** search field, then a 4-column grid of product tiles. Each tile has a name and a size. Selected tiles get an orange border, `#FFF6EE` background and a check badge. Primary action: "Mark out of stock", disabled until something is selected.
- **Raise Ticket:** Subject (input), Description (textarea, 132px), Attachment (dashed drop zone, 164px, accepting `.png .jpg .jpeg .pdf .doc .docx`). Primary action: "Raise ticket". Labels are dark 15/700, not orange.
- **Request Stock:** search field, a Cards / List segmented toggle, then a product area. The empty state reads "No products found". Primary action: "Request stock", disabled until something is selected.

### Profile
Two columns. Left card: initials avatar, name, role, then the key/value rows for employee code, email and mobile (overline labels with 16/700 values), then a destructive **Log out** button. Right card: "Quick actions" as 68px rows (tinted icon tile, label, chevron) for View Orders, Request Stock, Stock Out, Raise Ticket and Add Expense.

### Toast
Bottom centre of the item area, `#1C1917` background, white 15/700 text, radius 12, auto-dismiss after about 2.4s, `role="status"`. Used for "Draft saved" and "KOT sent to kitchen".

---

## 5. Behaviour

**Cart**
- Tap an item: add 1, or increment if it's already there. Lines keep the order they were first added.
- Filters combine: category AND diet AND search text (case-insensitive substring on the name).
- If nothing matches, show "No items found / Try a different name or clear the filters."
- Save Draft and Save & KOT are disabled while the order is empty. On save, clear the order and show the toast.
- Amounts use Indian grouping with two decimals: `₹1,820.00` (`toLocaleString('en-IN')`).

**Navigation:** The rail items go to Cart, Orders, Tables, Stock Out, Raise Ticket and Request Stock. The avatar goes to Profile. Stock Out, Raise Ticket and Request Stock open as modals over the current screen and are not separate pages. In the prototype they sit over Orders.

---

## 6. Accessibility checklist

- Use real `<button>`, `<a href>`, `<input>` + `<label>`. Never use a clickable `div`.
- Icon-only buttons need `aria-label`. Decorative SVGs get `aria-hidden="true"`.
- Toggle-style buttons (chips, segments, order type, product tiles) use `aria-pressed`. The current rail page uses `aria-current="page"`.
- Modals use `role="dialog"`, `aria-modal="true"` and `aria-labelledby`. Trap focus inside and return it to the trigger on close.
- Text contrast is at least 4.5:1. `#6B645E` on white is the lightest allowed grey. Don't use orange text on white for body copy.
- Keep the visible focus ring on everything.

---

## 7. Open items and sample data

These need real data or a decision before build:
- **Placeholder data:** Tables 2–8 and their amounts, the last four order amounts, the non-veg items, and all menu items outside Shakes and Cold Coffee were invented. Replace them with real data.
- **Relative time:** the originals showed raw hours ("1082H 17M AGO"). The design shows "45 days ago", so please format it properly (minutes, hours, days).
- **Add Expense** has no destination screen yet.
- **Customer picker, notes sheet and the Dine-in table picker** are not designed. The buttons exist in the panel.
- **No tax or discount lines** in the order panel. Add them above the total if GST needs to show.
- **Logo:** the logo tile is a placeholder icon. Swap in the real outlet logo.
