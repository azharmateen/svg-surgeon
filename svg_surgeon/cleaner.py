"""Deep SVG cleaner: remove editor metadata and unnecessary content."""

import re
import xml.etree.ElementTree as ET
from typing import Optional

from .parser import strip_ns, get_all_elements


# Namespace URIs used by various editors
EDITOR_NAMESPACES = {
    "http://www.inkscape.org/namespaces/inkscape",
    "http://sodipodi.sourceforge.net/DTD/sodipodi-0.0.dtd",
    "http://ns.adobe.com/AdobeIllustrator/10.0/",
    "http://ns.adobe.com/AdobeSVGViewerExtensions/3.0/",
    "http://ns.adobe.com/Extensibility/1.0/",
    "http://ns.adobe.com/Flows/1.0/",
    "http://ns.adobe.com/Variables/1.0/",
    "http://www.bohemiancoding.com/sketch/ns",
    "http://www.figma.com/figma/ns",
    "http://creativecommons.org/ns#",
    "http://purl.org/dc/elements/1.1/",
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
}

# Editor-specific element tags
EDITOR_ELEMENTS = {
    "metadata", "sodipodi:namedview", "namedview",
    "sodipodi:guide", "guide",
    "RDF", "Work", "format", "type",
}

# Editor-specific attribute prefixes
EDITOR_ATTR_PREFIXES = (
    "inkscape:", "sodipodi:", "sketch:", "figma:",
    "data-name",  # Common in export tools
)


def clean_svg(content: str, remove_comments: bool = True,
              remove_metadata: bool = True,
              remove_editor_data: bool = True,
              fix_viewbox: bool = True,
              remove_empty_defs: bool = True,
              strip_extra_namespaces: bool = True) -> str:
    """Deep clean an SVG string.

    This operates on the raw string first (for comments, namespaces)
    then parses and modifies the tree.
    """
    # Phase 1: String-level cleaning
    if remove_comments:
        content = _remove_xml_comments(content)

    # Remove XML processing instructions (except xml declaration)
    content = re.sub(r'<\?(?!xml\s)[^?]*\?>', '', content)

    # Phase 2: Parse and clean tree
    # Register namespaces before parsing
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

    root = ET.fromstring(content)

    if remove_metadata:
        _remove_metadata(root)

    if remove_editor_data:
        _remove_editor_attributes(root)
        _remove_editor_elements(root)

    if remove_empty_defs:
        _remove_empty_defs(root)

    if fix_viewbox:
        _fix_viewbox(root)

    # Phase 3: Convert back to string
    result = ET.tostring(root, encoding="unicode", xml_declaration=False)

    # Phase 4: Post-process string
    if strip_extra_namespaces:
        result = _strip_unused_namespaces(result)

    # Clean up whitespace
    result = re.sub(r'\n\s*\n', '\n', result)

    # Ensure proper SVG declaration
    if not result.strip().startswith("<?xml"):
        result = '<?xml version="1.0" encoding="UTF-8"?>\n' + result

    return result


def _remove_xml_comments(content: str) -> str:
    """Remove XML comments."""
    return re.sub(r'<!--[\s\S]*?-->', '', content)


def _remove_metadata(root: ET.Element):
    """Remove metadata elements."""
    to_remove = []
    for parent in root.iter():
        for child in list(parent):
            tag = strip_ns(child.tag)
            if tag in ("metadata", "title", "desc"):
                to_remove.append((parent, child))

    for parent, child in to_remove:
        parent.remove(child)


def _remove_editor_attributes(root: ET.Element):
    """Remove editor-specific attributes from all elements."""
    for elem in root.iter():
        attrs_to_remove = []
        for attr in elem.attrib:
            # Check for editor namespace attributes
            for ns_uri in EDITOR_NAMESPACES:
                if ns_uri in attr:
                    attrs_to_remove.append(attr)
                    break
            else:
                # Check plain-name prefixes
                plain = attr.split("}")[-1] if "}" in attr else attr
                if any(plain.startswith(p) for p in EDITOR_ATTR_PREFIXES):
                    attrs_to_remove.append(attr)

        for attr in attrs_to_remove:
            del elem.attrib[attr]


def _remove_editor_elements(root: ET.Element):
    """Remove editor-specific elements."""
    to_remove = []
    for parent in root.iter():
        for child in list(parent):
            tag = strip_ns(child.tag)

            # Check if element belongs to editor namespace
            if "}" in child.tag:
                ns = child.tag.split("}")[0][1:]
                if ns in EDITOR_NAMESPACES:
                    to_remove.append((parent, child))
                    continue

            if tag in EDITOR_ELEMENTS:
                to_remove.append((parent, child))

    for parent, child in to_remove:
        parent.remove(child)


def _remove_empty_defs(root: ET.Element):
    """Remove empty <defs> elements."""
    to_remove = []
    for parent in root.iter():
        for child in list(parent):
            if strip_ns(child.tag) == "defs" and len(child) == 0:
                to_remove.append((parent, child))

    for parent, child in to_remove:
        parent.remove(child)


def _fix_viewbox(root: ET.Element):
    """Ensure viewBox is set if width/height are present."""
    viewbox = root.get("viewBox")
    width = root.get("width")
    height = root.get("height")

    if not viewbox and width and height:
        # Try to extract numeric values
        w = _extract_number(width)
        h = _extract_number(height)
        if w is not None and h is not None:
            root.set("viewBox", f"0 0 {w} {h}")


def _extract_number(value: str) -> Optional[float]:
    """Extract a number from a dimension string like '100px' or '50'."""
    match = re.match(r"([-+]?\d*\.?\d+)", value)
    if match:
        num = float(match.group(1))
        return int(num) if num == int(num) else num
    return None


def _strip_unused_namespaces(svg_string: str) -> str:
    """Remove namespace declarations that aren't used in the SVG."""
    # Find all namespace declarations
    ns_decls = re.findall(r'xmlns:(\w+)="([^"]+)"', svg_string)

    for prefix, uri in ns_decls:
        # Check if prefix is actually used in the document (beyond the declaration)
        pattern = f'{prefix}:'
        # Count occurrences: one for the xmlns declaration itself
        occurrences = svg_string.count(pattern)
        if occurrences <= 1:  # Only the declaration, not used
            svg_string = re.sub(r'\s*xmlns:' + re.escape(prefix) + r'="[^"]*"', '', svg_string)

    return svg_string
