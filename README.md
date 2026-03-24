# svg-surgeon

[![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-blue?logo=anthropic&logoColor=white)](https://claude.ai/code)


**CLI to clean, optimize, and auto-animate SVGs.**

Remove editor bloat, round coordinates, add CSS animations -- all from the command line. No dependencies beyond Python.

```
pip install svg-surgeon
svg-surgeon optimize icon.svg
```

> Typical savings: 20-60% file size reduction. Zero quality loss.

## Why svg-surgeon?

- **Clean** - Strip Figma, Illustrator, Inkscape, Sketch metadata in one command
- **Optimize** - Round coordinates, collapse groups, remove hidden elements, minify colors
- **Animate** - Auto-generate CSS draw, fade, scale, slide animations
- **Batch** - Process entire icon directories at once
- **Inspect** - Full element breakdown and size analysis
- **Zero deps** - Uses only Python stdlib XML parser + Click + Rich for CLI

## Quick Start

```bash
# Optimize: round coords, remove defaults, collapse groups
svg-surgeon optimize logo.svg
svg-surgeon optimize logo.svg --precision 1 --output logo.min.svg

# Clean: remove editor metadata, fix viewBox, strip namespaces
svg-surgeon clean exported-from-figma.svg

# Animate: add CSS draw animation to paths
svg-surgeon animate icon.svg --effect draw --duration 1.5

# Info: show element breakdown and stats
svg-surgeon info complex-illustration.svg

# Batch: process all SVGs in a directory
svg-surgeon batch ./icons/ --operation optimize
svg-surgeon batch ./icons/ --operation animate --effect fade-in
```

## Animation Effects

| Effect | Description |
|--------|-------------|
| `draw` | Stroke-dashoffset line drawing (paths only) |
| `fade-in` | Opacity fade with stagger delay |
| `scale-in` | Scale from center with stagger |
| `slide-in` | Slide up with stagger |

All animations are pure CSS injected as a `<style>` block inside the SVG. No JavaScript required.

```bash
# Draw effect with custom timing
svg-surgeon animate logo.svg --effect draw --duration 3 --stagger 0.2

# Fade with custom easing
svg-surgeon animate chart.svg --effect fade-in --easing "cubic-bezier(0.4, 0, 0.2, 1)"
```

## Optimization Details

| Operation | What it does |
|-----------|-------------|
| Round coordinates | Reduce decimal precision (default: 2) |
| Remove defaults | Strip fill="black", opacity="1", etc. |
| Inline styles | Convert `style="fill:red"` to `fill="red"` |
| Collapse groups | Remove empty `<g>` elements |
| Remove hidden | Strip `display:none` and `visibility:hidden` elements |
| Minify colors | `#ff0000` to `#f00`, `white` to `#fff` |

## Cleaning Targets

| Editor | What gets removed |
|--------|------------------|
| Figma | figma: namespace attributes |
| Illustrator | ai: namespace, Adobe extensions |
| Inkscape | inkscape:, sodipodi: attributes and elements |
| Sketch | sketch: namespace attributes |
| All | metadata, comments, empty defs, unused namespaces |

## CLI Reference

| Command | Description |
|---------|-------------|
| `svg-surgeon optimize <file>` | Optimize SVG |
| `svg-surgeon clean <file>` | Deep clean editor data |
| `svg-surgeon animate <file>` | Add CSS animation |
| `svg-surgeon info <file>` | Show SVG statistics |
| `svg-surgeon batch <dir>` | Process all SVGs in directory |

## License

MIT
