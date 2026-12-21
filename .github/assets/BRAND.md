# The Prompt mark

The mark of this repository is a stepped `>` with a split-off cursor block. Read together, they make `>_`: a prompt waiting for the next command, because these skills are tools you run in Claude Code.

It belongs to the same family as the stepped "D" of [dipjyotisikder.com](https://dipjyotisikder.com). It uses the same grid, the same square steps and the same palette, and has one part that stays separate. The glyph is different, so the two never get confused.

## Construction

Drawn on a 12 × 10 grid of square units, the same grid as the D. Every edge sits on a whole unit, so the mark is pixel-sharp whenever one unit is a whole number of pixels (12 px wide: 1 px per unit; 24 px: 2 px).

- **Chevron:** five 4 × 2-unit blocks that step 2 units right for every 2 rows, out to the tip (rows 4 to 6, columns 4 to 8), then back again.
- **Cursor:** one 4 × 2-unit block in the bottom row, columns 8 to 12, flush with the right edge of the tip.
- **No rounding:** square corners only.

```text
████........
..████......
....████....
..████......
████....████
```

(Each character is one unit wide and two units tall.)

## Colors

These are the same as the D's palette.

| Name | Hex | Use |
|---|---|---|
| Ink | `#11151c` | Mark on light backgrounds |
| White | `#ffffff` | Mark on dark, teal or gradient backgrounds |
| Teal | `#0f766e` | Accent mark on light backgrounds (the README uses it) |
| Gradient | `#51ceb7` → `#006d87`, left to right | App icon background only |

## Rules

- **Clear space:** keep at least a quarter of the mark's width clear around it.
- **Smallest size:** 12 px wide.
- **Color:** draw the mark in one flat color. The gradient belongs to the app icon tile only.
- **Busy backgrounds:** on photos or busy backgrounds, use the app icon, not the bare mark.
- **Shape:** don't stretch, rotate, outline or round the mark, and don't add shadows or move the cursor. The gap and the steps are the mark.

## Files

| File | Use |
|---|---|
| `logo.svg` | Teal mark, for light backgrounds (README header) |
| `logo-white.svg` | White mark, for dark backgrounds (README header in dark mode) |
| `logo-ink.svg` | Ink mark, for documents and print |
| `app-icon.svg` | 1024 × 1024 gradient tile with the white mark, for avatars and social images. Platforms crop it to a circle, and the mark stays in the safe area |
