# Mac System 1 (128k) — Visual Design Reference

Reference: original Macintosh 128k running System 1.0 (1984).

---

## 1. Display Fundamentals

- **Resolution:** 512 × 342 pixels
- **Color depth:** 1-bit monochrome — strictly black (`#000000`) and white (`#FFFFFF`), no true grays
- **Pixel density:** 72 PPI
- **Simulated gray:** achieved exclusively through dithering patterns (checkerboard, alternating rows, etc.)
- **Aspect ratio:** pixels are square

---

## 2. Typography

| Usage | Typeface | Size | Weight |
|---|---|---|---|
| Menu bar, window titles, labels | Chicago (bitmap) | 12px | Bold |
| File names, dialog text | Geneva (bitmap) | 9px or 12px | Normal |
| Small labels / status text | Geneva | 9px | Normal |

- All text is bitmap-rendered — no anti-aliasing, no sub-pixel rendering
- Text is always black on white, or white on black (inverted selection)
- Letter spacing follows the original bitmap glyph tables exactly
- No italic in system UI; **bold** used sparingly for emphasis

---

## 3. Desktop

- **Background pattern:** 50% dither — a strict checkerboard of alternating black/white pixels, producing a mid-gray appearance
- The pattern tiles seamlessly at 2×2 pixels (one black, one white per row, offset on alternate rows)
- No wallpapers, gradients, or color
- **Trash can:** fixed position, bottom-right corner of the screen, 32×32 icon with drop shadow
- No taskbar or dock — the menu bar is the only persistent chrome at the bottom edge

---

## 4. Menu Bar

- Occupies the full top edge, height: **20px**
- Background: **solid white**
- Bottom border: **1px solid black**
- **Apple logo (⌘):** leftmost item, bitmap glyph
- Menu items: Chicago 12px, separated by equal padding (~8px horizontal)
- Active/open menu: item background inverts (black fill, white text)
- No hover states — interaction is click-only

---

## 5. Windows

### 5a. Title Bar

- Height: **18px**
- **Active window:** filled with a horizontal stripe pattern — alternating 1px black and 1px white rows (like a fine comb), running full width
- **Inactive window:** plain white fill, no stripes
- Title text: Chicago 12px, centered horizontally, black
- In the active window the text appears to "float" over the stripes because the stripes are drawn behind white letter forms
- **Close box:** 11×11px square, 1px black border, positioned 4px from the left edge of the title bar, vertically centered; contains a small inner square when hovered/clicked

### 5b. Window Border

- 1px solid black on all four sides
- Corners: square (no border-radius)
- Windows cast a **drop shadow**: 2px offset to the right and bottom, solid black, no blur

### 5c. Content Area

- Background: solid white
- No padding enforced by the OS — content begins at pixel 0 inside the border

### 5d. Scroll Bars

- Width: **15px**
- Arrows at **both** ends (top/bottom for vertical; left/right for horizontal) — 15×15px each
- Arrow glyphs: solid black triangle on white square, 1px border
- Scroll thumb: filled with the same horizontal stripe pattern as the active title bar
- Track (empty scroll area): white with a fine dot or light dither pattern
- Scroll bar sits flush inside the window border on the right/bottom edge

### 5e. Resize Handle

- Bottom-right corner: a small **resize grip** — typically drawn as a series of diagonal lines or a solid square, 15×15px
- Only present on resizable windows

### 5f. Status Bar (Finder windows)

- Immediately below the title bar, height ~16px
- White background, 1px black bottom border
- Displays: `N items   XXXk in disk   XXXk available` in Geneva 9px
- Content is left-aligned with ~4px left padding

---

## 6. Icons

| Type | Size | Description |
|---|---|---|
| Desktop / Finder | 32 × 32 px | Main icons with optional drop shadow |
| Small / list view | 16 × 16 px | Simplified version of the 32px icon |
| Disk / volume | 32 × 32 px | Distinctive rectangular shape |

- All icons: 1-bit black and white, hand-drawn pixel art
- Icons have a **1px black border** drawn around the silhouette
- Drop shadow: 1px offset right + 1px offset down, solid black
- **Selected state:** icon bitmap is inverted (XOR with solid black rectangle), creating a black selection rectangle
- Icon labels: Geneva 9px, centered below the icon, white text on black rounded rectangle when selected
- Folder icon: distinctive shape — rectangular body with a small tab protruding from the top-left corner
- Application icons: unique illustrated artwork per application (e.g., Finder, Imagewriter, Note Pad)
- Document icons: "dog-eared" page shape (top-right corner folded), with application-specific illustration inside

---

## 7. Dialog Boxes & Alerts

- Centered on screen, no title bar
- Border: 1px solid black, with a **double border** on alerts (1px gap between inner and outer border)
- Background: solid white
- Icon (if present): application or alert icon, 32×32, left-aligned inside dialog
- Buttons: rounded rectangle, 1px black border, white fill, Chicago 12px text
- **Default button:** has a thick ~3px outer ring around the rounded rectangle to indicate it accepts the Return key
- Buttons arranged horizontally at the bottom-right of the dialog
- No animations — dialogs appear and disappear instantly

---

## 8. Buttons & Controls

### Push Buttons
- Shape: rounded rectangle (radius ~8px at this scale)
- Border: 1px solid black
- Fill: white
- Label: Chicago 12px, centered
- Pressed state: fill inverts to black, text inverts to white
- Default button: additional 3px concentric rounded rectangle ring outside normal border

### Checkboxes & Radio Buttons
- Checkbox: 12×12px square, 1px border; checked state shows an `✕` or check drawn in black pixels
- Radio button: 12×12px circle (pixel-approximated); selected state shows a small filled circle inside

---

## 9. Selection & Highlighting

- **Text selection:** white text on solid black background (full inversion)
- **Icon selection:** full icon bounding box inverted (black rectangle XOR)
- **Menu item selection:** full item row inverted
- No blue, no color — inversion is the only selection indicator

---

## 10. Dither Patterns Reference

The OS uses a small fixed set of patterns, applied consistently:

| Pattern name | Description | Usage |
|---|---|---|
| 50% gray | Alternating B/W checkerboard, 1×1px | Desktop background |
| Active title / scroll thumb | Alternating 1px horizontal black/white rows | Title bar stripes, scroll thumb |
| Light gray | 25% black (every 4th pixel black in a 2×2 tile) | Some dialog backgrounds, disabled states |
| Solid black | All pixels black | Selection, borders, shadows |
| Solid white | All pixels white | Window content areas, menu bar |

---

## 11. Layout & Spacing Conventions

- **Menu bar height:** 20px
- **Title bar height:** 18px
- **Status bar height:** 16px
- **Scroll bar width:** 15px
- **Icon grid:** 64×64px cells (32px icon + 32px label space)
- **Window minimum size:** ~100×100px
- All spacing values are in whole pixels — no fractional positioning
- Elements snap to the pixel grid with no exceptions

---

## 12. Key Aesthetic Rules (Summary)

1. **Zero color** — black, white, and dithered patterns only
2. **No anti-aliasing** — all edges are hard pixel boundaries
3. **No gradients** — depth and hierarchy are communicated through borders, drop shadows, and fill patterns
4. **Shadows are flat** — 1–2px solid black offset, no blur radius
5. **Inversion is the interaction language** — hover and selection are shown by flipping black/white
6. **Bitmap fonts only** — every glyph is a hand-crafted pixel pattern
7. **Stripe pattern = active / focus** — the horizontal stripe fill consistently marks the active window and selected scrollable elements
8. **Drop shadows on everything floating** — windows, dialogs, and icons all cast a 1–2px hard shadow
