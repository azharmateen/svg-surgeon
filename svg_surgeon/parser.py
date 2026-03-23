"""SVG parser: extract elements and compute statistics."""

import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Optional


SVG_NS = "http://www.w3.org/2000/svg"
NAMESPACES = {
    "svg": SVG_NS,
    "xlink": "http://www.w3.org/1999/xlink",
    "inkscape": "http://www.inkscape.org/namespaces/inkscape",
    "sodipodi": "http://sodipodi.sourceforge.net/DTD/sodipodi-0.0.dtd",
    "sketch": "http://www.bohemiancoding.com/sketch/ns",
    "figma": "http://www.figma.com/figma/ns",
    "ai": "http://ns.adobe.com/AdobeIllustrator/10.0/",
}


@dataclass
class SVGElement:
    tag: str
    attrib: dict
    text: Optional[str] = None
    children_count: int = 0


@dataclass
class PathStats:
    total_commands: int = 0
    total_length_approx: float = 0.0


@dataclass
class SVGInfo:
    width: Optional[str] = None
    height: Optional[str] = None
    viewbox: Optional[str] = None
    element_counts: dict = field(default_factory=dict)
    total_elements: int = 0
    total_paths: int = 0
    total_groups: int = 0
    total_text: int = 0
    total_rects: int = 0
    total_circles: int = 0
    total_ellipses: int = 0
    total_lines: int = 0
    total_polygons: int = 0
    total_polylines: int = 0
    namespaces: list = field(default_factory=list)
    has_style: bool = False
    has_defs: bool = False
    has_metadata: bool = False
    file_size: int = 0
    path_data_size: int = 0
    approximate_path_length: float = 0.0


def strip_ns(tag: str) -> str:
    """Remove namespace from tag name."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def parse_svg(content: str) -> tuple[ET.Element, SVGInfo]:
    """Parse SVG content and return root element and info."""
    # Register known namespaces to preserve them
    for prefix, uri in NAMESPACES.items():
        ET.register_namespace(prefix, uri)
    ET.register_namespace("", SVG_NS)

    root = ET.fromstring(content)
    info = SVGInfo()

    # Basic attributes
    info.width = root.get("width")
    info.height = root.get("height")
    info.viewbox = root.get("viewBox")
    info.file_size = len(content.encode("utf-8"))

    # Detect namespaces
    ns_pattern = re.compile(r'xmlns(?::(\w+))?="([^"]+)"')
    for match in ns_pattern.finditer(content):
        prefix = match.group(1) or "default"
        uri = match.group(2)
        info.namespaces.append((prefix, uri))

    # Count elements
    _count_elements(root, info)

    return root, info


def _count_elements(element: ET.Element, info: SVGInfo):
    """Recursively count SVG elements."""
    tag = strip_ns(element.tag)
    info.element_counts[tag] = info.element_counts.get(tag, 0) + 1
    info.total_elements += 1

    if tag == "path":
        info.total_paths += 1
        d = element.get("d", "")
        info.path_data_size += len(d)
        info.approximate_path_length += _estimate_path_length(d)
    elif tag == "g":
        info.total_groups += 1
    elif tag == "text":
        info.total_text += 1
    elif tag == "rect":
        info.total_rects += 1
    elif tag == "circle":
        info.total_circles += 1
    elif tag == "ellipse":
        info.total_ellipses += 1
    elif tag == "line":
        info.total_lines += 1
    elif tag == "polygon":
        info.total_polygons += 1
    elif tag == "polyline":
        info.total_polylines += 1
    elif tag == "style":
        info.has_style = True
    elif tag == "defs":
        info.has_defs = True
    elif tag == "metadata":
        info.has_metadata = True

    for child in element:
        _count_elements(child, info)


def _estimate_path_length(d: str) -> float:
    """Rough estimate of path length from d attribute."""
    if not d:
        return 0.0

    # Extract numeric coordinates
    numbers = re.findall(r"[-+]?\d*\.?\d+", d)
    if len(numbers) < 4:
        return 0.0

    total = 0.0
    coords = [float(n) for n in numbers]

    # Simple pairwise distance estimation
    for i in range(0, len(coords) - 3, 2):
        dx = coords[i + 2] - coords[i]
        dy = coords[i + 3] - coords[i + 1]
        total += math.sqrt(dx * dx + dy * dy)

    return total


def get_all_paths(root: ET.Element) -> list[ET.Element]:
    """Get all path elements."""
    paths = []
    for elem in root.iter():
        if strip_ns(elem.tag) == "path":
            paths.append(elem)
    return paths


def get_all_elements(root: ET.Element) -> list[tuple[ET.Element, str]]:
    """Get all elements with their stripped tag names."""
    result = []
    for elem in root.iter():
        result.append((elem, strip_ns(elem.tag)))
    return result


def to_string(root: ET.Element) -> str:
    """Convert element tree back to string."""
    return ET.tostring(root, encoding="unicode", xml_declaration=False)
