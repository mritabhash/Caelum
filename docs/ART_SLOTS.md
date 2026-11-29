# Art slots (placeholders awaiting final artwork)

Every illustration is a named slot. The placeholders are labelled "PLACEHOLDER · slot-name" so they're easy to spot.

**To replace one:** put the final file in `apps/web/public/art/` and update its `src` in `apps/web/src/components/ArtSlot.tsx` (for example change `.svg` to `.webp`). Then run `node build.mjs`.

| Slot | Where it appears | Ratio | Suggested export | Background |
|---|---|---|---|---|
| `hero-atlas` | Welcome screen, left panel (behind the animated orrery) | 4:3, cropped to fill | 1600×1200 WebP + 2× | Midnight; the orrery draws over it, so keep the centre calm |
| `onboarding-sky` | Onboarding, left panel (top band on mobile) | 16:9, cropped to fill | 1600×900 | Midnight |
| `astrologer-portrait` | Chat empty state (circle), home link card | 1:1 | 1200×1200 | Ivory; shown in a circle crop |
| `chart-frame` | Home "Your chart" link card | 1:1 | 1200×1200 | Ivory |
| `compat-emblem` | Home compatibility card, compatibility empty state | 1:1 | 1200×1200 | Ivory |
| `empty-state` | Reserved for empty lists | 3:2 | 1800×1200 | Ivory |

Visual direction (from the brief): historical celestial cartography, Renaissance astronomical manuscripts, hand-engraved line work, antique gold on midnight or charcoal on ivory. Avoid culturally exclusive religious imagery, purple gradients, glow effects and stereotypical zodiac clip-art.

Palette tokens are in `apps/web/src/styles.css`: `--midnight #0f1b2d`, `--ivory #f5efe3`, `--charcoal #26262a`, `--gold #a9844c`.

The original tarot deck (Phase 4) will need 78 card slots; it isn't wired up yet.
