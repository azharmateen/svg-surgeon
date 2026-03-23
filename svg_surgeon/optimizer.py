"""SVG optimizer: remove bloat, round coordinates, minify."""

import re
import xml.etree.ElementTree as ET
from typing import Optional

from .parser import strip_ns, SVG_NS, get_all_elements


# Style properties that can be converted to attributes
STYLE_TO_ATTR = {
    "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
    "stroke-dasharray", "stroke-dashoffset", "stroke-miterlimit", "opacity",
    "fill-opacity", "stroke-opacity", "fill-rule", "clip-rule", "font-size",
    "font-family", "font-weight", "text-anchor", "text-decoration",
    "letter-spacing", "word-spacing", "display", "visibility",
}

# Default attribute values that can be removed
DEFAULT_VALUES = {
    "fill": "black",
    "stroke": "none",
    "stroke-width": "1",
    "opacity": "1",
    "fill-opacity": "1",
    "stroke-opacity": "1",
    "stroke-linecap": "butt",
    "stroke-linejoin": "miter",
    "stroke-dasharray": "none",
    "stroke-dashoffset": "0",
    "fill-rule": "nonzero",
    "clip-rule": "nonzero",
    "display": "inline",
    "visibility": "visible",
}


def optimize_svg(root: ET.Element, precision: int = 2,
                 remove_defaults: bool = True,
                 inline_styles: bool = True,
                 collapse_groups: bool = True,
                 remove_hidden: bool = True) -> ET.Element:
    """Optimize an SVG element tree."""
    if remove_hidden:
        _remove_hidden_elements(root)

    if collapse_groups:
        _collapse_empty_groups(root)

    for elem, tag in get_all_elements(root):
        if inline_styles:
            _inline_style_to_attrs(elem)

        if remove_defaults:
            _remove_default_attrs(elem)

        # Round coordinates in path data
        if tag == "path":
            d = elem.get("d", "")
            if d:
                elem.set("d", _round_path_data(d, precision))

        # Round numeric attributes
        _round_numeric_attrs(elem, precision)

        # Minify color values
        _minify_colors(elem)

    return root


def _inline_style_to_attrs(elem: ET.Element):
    """Convert inline style to presentation attributes."""
    style = elem.get("style")
    if not style:
        return

    remaining = []
    for declaration in style.split(";"):
        declaration = declaration.strip()
        if not declaration:
            continue
        if ":" not in declaration:
            remaining.append(declaration)
            continue

        prop, _, value = declaration.partition(":")
        prop = prop.strip()
        value = value.strip()

        if prop in STYLE_TO_ATTR:
            # Only set if not already defined as attribute
            if not elem.get(prop):
                elem.set(prop, value)
        else:
            remaining.append(declaration)

    if remaining:
        elem.set("style", "; ".join(remaining))
    else:
        if "style" in elem.attrib:
            del elem.attrib["style"]


def _remove_default_attrs(elem: ET.Element):
    """Remove attributes that match their default values."""
    for attr, default in DEFAULT_VALUES.items():
        if elem.get(attr) == default:
            del elem.attrib[attr]


def _remove_hidden_elements(root: ET.Element):
    """Remove elements with display:none or visibility:hidden."""
    to_remove = []
    for parent in root.iter():
        for child in list(parent):
            style = child.get("style", "")
            display = child.get("display", "")
            visibility = child.get("visibility", "")

            if ("display:none" in style.replace(" ", "") or
                "display: none" in style or
                display == "none" or
                visibility == "hidden"):
                to_remove.append((parent, child))

    for parent, child in to_remove:
        parent.remove(child)


def _collapse_empty_groups(root: ET.Element):
    """Remove empty groups and collapse single-child groups."""
    changed = True
    while changed:
        changed = False
        for parent in root.iter():
            for child in list(parent):
                if strip_ns(child.tag) != "g":
                    continue

                # Remove completely empty groups
                if len(child) == 0 and not child.text:
                    parent.remove(child)
                    changed = True
                    continue

                # Collapse groups with no attributes and single child
                group_attrs = {k: v for k, v in child.attrib.items()
                               if not k.startswith("{")}
                if len(child) == 1 and not group_attrs:
                    # Move the single child up
                    grandchild = child[0]
                    idx = list(parent).index(child)
                    parent.remove(child)
                    parent.insert(idx, grandchild)
                    changed = True


def _round_path_data(d: str, precision: int) -> str:
    """Round numeric values in path data."""
    def round_match(match):
        num = float(match.group())
        rounded = round(num, precision)
        # Remove trailing zeros
        if rounded == int(rounded):
            return str(int(rounded))
        result = f"{rounded:.{precision}f}".rstrip("0").rstrip(".")
        return result

    return re.sub(r"-?\d+\.?\d*", round_match, d)


def _round_numeric_attrs(elem: ET.Element, precision: int):
    """Round numeric values in common attributes."""
    numeric_attrs = {"x", "y", "cx", "cy", "r", "rx", "ry",
                     "x1", "y1", "x2", "y2", "width", "height",
                     "stroke-width", "font-size"}

    for attr in numeric_attrs:
        value = elem.get(attr)
        if value is None:
            continue
        try:
            num = float(value)
            rounded = round(num, precision)
            if rounded == int(rounded):
                elem.set(attr, str(int(rounded)))
            else:
                elem.set(attr, f"{rounded:.{precision}f}".rstrip("0").rstrip("."))
        except ValueError:
            pass  # Has units or isn't numeric


def _minify_colors(elem: ET.Element):
    """Convert long hex colors to short form where possible."""
    color_attrs = {"fill", "stroke", "color", "stop-color", "flood-color"}

    for attr in color_attrs:
        value = elem.get(attr)
        if not value:
            continue

        # #rrggbb -> #rgb when possible
        match = re.match(r"^#([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})$", value)
        if match:
            r, g, b = match.groups()
            if r[0] == r[1] and g[0] == g[1] and b[0] == b[1]:
                elem.set(attr, f"#{r[0]}{g[0]}{b[0]}")

        # Named colors to shorter hex
        named_to_hex = {
            "white": "#fff", "black": "#000", "red": "#f00",
            "blue": "#00f", "green": "#008000",
        }
        lower = value.lower()
        if lower in named_to_hex and len(named_to_hex[lower]) < len(value):
            elem.set(attr, named_to_hex[lower])
