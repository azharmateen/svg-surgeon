"""Report generator: before/after sizes, element counts, optimization breakdown."""

from dataclasses import dataclass
from typing import Optional

from .parser import SVGInfo


@dataclass
class OptimizationReport:
    original_size: int
    optimized_size: int
    original_info: SVGInfo
    optimized_info: Optional[SVGInfo] = None
    operations: list = None

    def __post_init__(self):
        if self.operations is None:
            self.operations = []

    @property
    def savings_bytes(self) -> int:
        return self.original_size - self.optimized_size

    @property
    def savings_percent(self) -> float:
        if self.original_size == 0:
            return 0.0
        return (self.savings_bytes / self.original_size) * 100

    @property
    def compression_ratio(self) -> float:
        if self.original_size == 0:
            return 1.0
        return self.optimized_size / self.original_size


def format_size(bytes_val: int) -> str:
    """Format bytes to human-readable string."""
    if bytes_val < 1024:
        return f"{bytes_val} B"
    elif bytes_val < 1024 * 1024:
        return f"{bytes_val / 1024:.1f} KB"
    else:
        return f"{bytes_val / (1024 * 1024):.1f} MB"


def generate_terminal_report(report: OptimizationReport) -> str:
    """Generate a terminal-friendly report."""
    lines = []
    lines.append("=" * 50)
    lines.append("  SVG Surgeon - Optimization Report")
    lines.append("=" * 50)
    lines.append("")

    # Size comparison
    lines.append(f"  Original:   {format_size(report.original_size)}")
    lines.append(f"  Optimized:  {format_size(report.optimized_size)}")
    lines.append(f"  Savings:    {format_size(report.savings_bytes)} ({report.savings_percent:.1f}%)")
    lines.append("")

    # Element counts
    info = report.original_info
    lines.append("  Elements:")
    lines.append(f"    Total:     {info.total_elements}")
    lines.append(f"    Paths:     {info.total_paths}")
    lines.append(f"    Groups:    {info.total_groups}")
    lines.append(f"    Rects:     {info.total_rects}")
    lines.append(f"    Circles:   {info.total_circles}")
    lines.append(f"    Text:      {info.total_text}")
    lines.append("")

    if info.viewbox:
        lines.append(f"  ViewBox: {info.viewbox}")
    if info.width and info.height:
        lines.append(f"  Dimensions: {info.width} x {info.height}")
    lines.append("")

    # Operations performed
    if report.operations:
        lines.append("  Operations:")
        for op in report.operations:
            lines.append(f"    - {op}")
        lines.append("")

    # Metadata flags
    flags = []
    if info.has_metadata:
        flags.append("metadata")
    if info.has_style:
        flags.append("inline-styles")
    if info.has_defs:
        flags.append("defs")
    if info.namespaces:
        extra_ns = [p for p, u in info.namespaces
                    if p not in ("default", "xlink")]
        if extra_ns:
            flags.append(f"namespaces({','.join(extra_ns)})")

    if flags:
        lines.append(f"  Detected: {', '.join(flags)}")
        lines.append("")

    lines.append("=" * 50)
    return "\n".join(lines)


def generate_json_report(report: OptimizationReport) -> dict:
    """Generate a JSON-serializable report."""
    info = report.original_info
    return {
        "size": {
            "original": report.original_size,
            "optimized": report.optimized_size,
            "savings_bytes": report.savings_bytes,
            "savings_percent": round(report.savings_percent, 1),
        },
        "elements": {
            "total": info.total_elements,
            "paths": info.total_paths,
            "groups": info.total_groups,
            "rects": info.total_rects,
            "circles": info.total_circles,
            "ellipses": info.total_ellipses,
            "lines": info.total_lines,
            "text": info.total_text,
        },
        "dimensions": {
            "width": info.width,
            "height": info.height,
            "viewBox": info.viewbox,
        },
        "path_data": {
            "total_bytes": info.path_data_size,
            "approximate_length": round(info.approximate_path_length, 1),
        },
        "operations": report.operations,
        "flags": {
            "has_metadata": info.has_metadata,
            "has_styles": info.has_style,
            "has_defs": info.has_defs,
            "namespace_count": len(info.namespaces),
        },
    }
