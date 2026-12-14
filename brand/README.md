# CityPulse brand

The mark is a map pin with a pulse line running through it: the city and its
rhythm. The wordmark is set in Space Grotesk Bold, with "City" in ink and "Pulse"
in coral. The brand is fixed after the first sprint; later work applies it and
does not change it.

| Folder | Contents |
| --- | --- |
| `logo/` | `logo-light.svg`, `logo-dark.svg`, `logo-mono.svg` (inherits `currentColor`), `icon.svg`, `icon-mono.svg` |
| `favicon/` | SVG and PNG favicons, touch icon, web manifest. Served as the web client's public folder |
| `tokens/` | `tokens.css` (the source of truth) and `tokens.json` for scripts and notebooks |
| `design-system/` | `components.css` shared with the client, and `index.html`, the living style guide |

Open `design-system/index.html` in a browser to see every token and component.

The wordmark uses live text rather than outlines, so it renders in Space Grotesk
wherever the font is loaded (the client bundles it) and falls back to the system
sans-serif elsewhere.

After editing `logo/icon.svg`, regenerate the favicon set:

```sh
npm --prefix web run icons
```

## Colour rules

- Coral marks the single primary action on a screen.
- The air quality scale is used for air quality only, always with a text label.
- Each pilot city keeps one colour on every chart. The order was checked for
  colour-vision deficiency on adjacent pairs; four of the six hues are below 3:1
  against white, so charts using them carry direct labels or a table view.
