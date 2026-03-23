"""CSS animation generator for SVGs."""

import re
import xml.etree.ElementTree as ET
from typing import Optional

from .parser import strip_ns, get_all_paths, get_all_elements, SVG_NS


def add_animation(root: ET.Element, effect: str = "draw",
                  duration: float = 2.0, stagger: float = 0.1,
                  easing: str = "ease-in-out",
                  iteration: str = "1") -> ET.Element:
    """Add CSS animation to SVG elements.

    Effects:
        draw: Stroke-dashoffset animation on paths (line drawing effect)
        fade-in: Opacity fade on all visible elements with stagger
        scale-in: Transform scale with stagger delay
        slide-in: Translate from offset with stagger
    """
    if effect == "draw":
        css = _generate_draw_animation(root, duration, stagger, easing, iteration)
    elif effect == "fade-in":
        css = _generate_fade_animation(root, duration, stagger, easing, iteration)
    elif effect == "scale-in":
        css = _generate_scale_animation(root, duration, stagger, easing, iteration)
    elif effect == "slide-in":
        css = _generate_slide_animation(root, duration, stagger, easing, iteration)
    else:
        raise ValueError(f"Unknown effect: {effect}. Use: draw, fade-in, scale-in, slide-in")

    _inject_style(root, css)
    return root


def _generate_draw_animation(root: ET.Element, duration: float,
                              stagger: float, easing: str,
                              iteration: str) -> str:
    """Generate stroke-dashoffset draw animation for paths."""
    paths = get_all_paths(root)
    if not paths:
        return "/* No paths found for draw animation */"

    css_parts = [
        "@keyframes svg-surgeon-draw {",
        "  from { stroke-dashoffset: var(--path-length); }",
        "  to { stroke-dashoffset: 0; }",
        "}",
        "",
    ]

    for i, path in enumerate(paths):
        # Estimate path length from d attribute
        d = path.get("d", "")
        length = _estimate_path_length_from_d(d)

        # Assign a class
        cls = f"svg-surgeon-path-{i}"
        existing_cls = path.get("class", "")
        path.set("class", f"{existing_cls} {cls}".strip())

        # Ensure stroke is visible
        if not path.get("stroke"):
            fill = path.get("fill", "")
            if fill and fill != "none":
                path.set("stroke", fill)
            else:
                path.set("stroke", "currentColor")

        delay = round(i * stagger, 2)
        css_parts.extend([
            f".{cls} {{",
            f"  --path-length: {length};",
            f"  stroke-dasharray: {length};",
            f"  stroke-dashoffset: {length};",
            f"  animation: svg-surgeon-draw {duration}s {easing} {delay}s {iteration} forwards;",
            f"}}",
            "",
        ])

    return "\n".join(css_parts)


def _generate_fade_animation(root: ET.Element, duration: float,
                              stagger: float, easing: str,
                              iteration: str) -> str:
    """Generate fade-in animation for visible elements."""
    elements = _get_animatable_elements(root)

    css_parts = [
        "@keyframes svg-surgeon-fade {",
        "  from { opacity: 0; }",
        "  to { opacity: 1; }",
        "}",
        "",
    ]

    for i, elem in enumerate(elements):
        cls = f"svg-surgeon-fade-{i}"
        existing_cls = elem.get("class", "")
        elem.set("class", f"{existing_cls} {cls}".strip())

        delay = round(i * stagger, 2)
        css_parts.extend([
            f".{cls} {{",
            f"  opacity: 0;",
            f"  animation: svg-surgeon-fade {duration}s {easing} {delay}s {iteration} forwards;",
            f"}}",
            "",
        ])

    return "\n".join(css_parts)


def _generate_scale_animation(root: ET.Element, duration: float,
                               stagger: float, easing: str,
                               iteration: str) -> str:
    """Generate scale-in animation."""
    elements = _get_animatable_elements(root)

    css_parts = [
        "@keyframes svg-surgeon-scale {",
        "  from { transform: scale(0); opacity: 0; }",
        "  to { transform: scale(1); opacity: 1; }",
        "}",
        "",
    ]

    for i, elem in enumerate(elements):
        cls = f"svg-surgeon-scale-{i}"
        existing_cls = elem.get("class", "")
        elem.set("class", f"{existing_cls} {cls}".strip())

        delay = round(i * stagger, 2)
        css_parts.extend([
            f".{cls} {{",
            f"  transform: scale(0);",
            f"  opacity: 0;",
            f"  transform-origin: center;",
            f"  animation: svg-surgeon-scale {duration}s {easing} {delay}s {iteration} forwards;",
            f"}}",
            "",
        ])

    return "\n".join(css_parts)


def _generate_slide_animation(root: ET.Element, duration: float,
                               stagger: float, easing: str,
                               iteration: str) -> str:
    """Generate slide-in animation from below."""
    elements = _get_animatable_elements(root)

    css_parts = [
        "@keyframes svg-surgeon-slide {",
        "  from { transform: translateY(20px); opacity: 0; }",
        "  to { transform: translateY(0); opacity: 1; }",
        "}",
        "",
    ]

    for i, elem in enumerate(elements):
        cls = f"svg-surgeon-slide-{i}"
        existing_cls = elem.get("class", "")
        elem.set("class", f"{existing_cls} {cls}".strip())

        delay = round(i * stagger, 2)
        css_parts.extend([
            f".{cls} {{",
            f"  transform: translateY(20px);",
            f"  opacity: 0;",
            f"  animation: svg-surgeon-slide {duration}s {easing} {delay}s {iteration} forwards;",
            f"}}",
            "",
        ])

    return "\n".join(css_parts)


def _get_animatable_elements(root: ET.Element) -> list[ET.Element]:
    """Get elements suitable for animation (paths, groups, shapes)."""
    animatable_tags = {"path", "g", "rect", "circle", "ellipse",
                       "line", "polygon", "polyline", "text"}
    result = []
    for elem, tag in get_all_elements(root):
        if tag in animatable_tags and elem is not root:
            result.append(elem)
    return result


def _inject_style(root: ET.Element, css: str):
    """Inject a <style> block into the SVG."""
    style_elem = ET.SubElement(root, "style")
    style_elem.text = "\n" + css + "\n"
    # Move style to be the first child
    root.remove(style_elem)
    root.insert(0, style_elem)


def _estimate_path_length_from_d(d: str) -> int:
    """Rough estimate of path length for dasharray."""
    if not d:
        return 100

    numbers = re.findall(r"[-+]?\d*\.?\d+", d)
    if len(numbers) < 2:
        return 100

    # Rough heuristic based on coordinate spread and command count
    coords = [float(n) for n in numbers]
    if len(coords) < 4:
        return 100

    total = 0.0
    for i in range(0, len(coords) - 3, 2):
        dx = coords[i + 2] - coords[i]
        dy = coords[i + 3] - coords[i + 1]
        total += (dx * dx + dy * dy) ** 0.5

    return max(int(total), 100)
