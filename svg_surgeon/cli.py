"""CLI for svg-surgeon: clean, optimize, and animate SVGs."""

import json
import os
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from .parser import parse_svg, SVGInfo, to_string
from .optimizer import optimize_svg
from .animator import add_animation
from .cleaner import clean_svg
from .reporter import (OptimizationReport, generate_terminal_report,
                       generate_json_report, format_size)

console = Console()


@click.group()
def cli():
    """svg-surgeon: Clean, optimize, and auto-animate SVGs."""
    pass


@cli.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Output file (default: input with .opt.svg)")
@click.option("--precision", "-p", default=2, help="Decimal precision for coordinates")
@click.option("--no-defaults", is_flag=True, help="Skip removing default attribute values")
@click.option("--no-inline", is_flag=True, help="Skip inlining styles to attributes")
@click.option("--no-collapse", is_flag=True, help="Skip collapsing empty groups")
@click.option("--json-report", is_flag=True, help="Output report as JSON")
def optimize(input_file, output, precision, no_defaults, no_inline, no_collapse, json_report):
    """Optimize an SVG file: remove bloat, round coordinates, minify."""
    content = Path(input_file).read_text(encoding="utf-8")
    original_size = len(content.encode("utf-8"))

    root, info = parse_svg(content)

    operations = []
    if not no_defaults:
        operations.append("Remove default attribute values")
    if not no_inline:
        operations.append("Inline styles to attributes")
    if not no_collapse:
        operations.append("Collapse empty groups")
    operations.append(f"Round coordinates to {precision} decimals")
    operations.append("Minify color values")

    optimized_root = optimize_svg(
        root,
        precision=precision,
        remove_defaults=not no_defaults,
        inline_styles=not no_inline,
        collapse_groups=not no_collapse,
    )

    result = '<?xml version="1.0" encoding="UTF-8"?>\n' + to_string(optimized_root)
    optimized_size = len(result.encode("utf-8"))

    if output is None:
        stem = Path(input_file).stem
        output = str(Path(input_file).parent / f"{stem}.opt.svg")

    Path(output).write_text(result, encoding="utf-8")

    report = OptimizationReport(
        original_size=original_size,
        optimized_size=optimized_size,
        original_info=info,
        operations=operations,
    )

    if json_report:
        click.echo(json.dumps(generate_json_report(report), indent=2))
    else:
        console.print(generate_terminal_report(report))
        console.print(f"\n  [green]Saved to:[/green] {output}")


@cli.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Output file")
@click.option("--keep-comments", is_flag=True, help="Keep XML comments")
@click.option("--keep-metadata", is_flag=True, help="Keep metadata elements")
def clean(input_file, output, keep_comments, keep_metadata):
    """Deep clean: remove editor metadata, fix viewBox, strip namespaces."""
    content = Path(input_file).read_text(encoding="utf-8")
    original_size = len(content.encode("utf-8"))

    result = clean_svg(
        content,
        remove_comments=not keep_comments,
        remove_metadata=not keep_metadata,
    )
    cleaned_size = len(result.encode("utf-8"))

    if output is None:
        stem = Path(input_file).stem
        output = str(Path(input_file).parent / f"{stem}.clean.svg")

    Path(output).write_text(result, encoding="utf-8")

    savings = original_size - cleaned_size
    pct = (savings / original_size * 100) if original_size > 0 else 0

    console.print(f"\n  [bold]Cleaned:[/bold] {input_file}")
    console.print(f"  {format_size(original_size)} -> {format_size(cleaned_size)} "
                  f"([green]-{format_size(savings)}, {pct:.1f}%[/green])")
    console.print(f"  [green]Saved to:[/green] {output}")


@cli.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.option("--effect", "-e", default="draw",
              type=click.Choice(["draw", "fade-in", "scale-in", "slide-in"]),
              help="Animation effect")
@click.option("--duration", "-d", default=2.0, help="Animation duration (seconds)")
@click.option("--stagger", "-s", default=0.1, help="Delay between elements (seconds)")
@click.option("--easing", default="ease-in-out", help="CSS easing function")
@click.option("--output", "-o", default=None, help="Output file")
def animate(input_file, effect, duration, stagger, easing, output):
    """Add CSS animations to SVG elements."""
    content = Path(input_file).read_text(encoding="utf-8")
    root, info = parse_svg(content)

    animated_root = add_animation(
        root, effect=effect, duration=duration,
        stagger=stagger, easing=easing,
    )

    result = '<?xml version="1.0" encoding="UTF-8"?>\n' + to_string(animated_root)

    if output is None:
        stem = Path(input_file).stem
        output = str(Path(input_file).parent / f"{stem}.animated.svg")

    Path(output).write_text(result, encoding="utf-8")

    console.print(f"\n  [bold]Animated:[/bold] {input_file}")
    console.print(f"  Effect: [cyan]{effect}[/cyan], Duration: {duration}s, Stagger: {stagger}s")
    console.print(f"  Elements animated: {info.total_paths if effect == 'draw' else info.total_elements - 1}")
    console.print(f"  [green]Saved to:[/green] {output}")


@cli.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.option("--json-output", is_flag=True, help="Output as JSON")
def info(input_file, json_output):
    """Show SVG statistics and element breakdown."""
    content = Path(input_file).read_text(encoding="utf-8")
    _, svg_info = parse_svg(content)

    if json_output:
        data = {
            "file": input_file,
            "size": svg_info.file_size,
            "dimensions": {
                "width": svg_info.width,
                "height": svg_info.height,
                "viewBox": svg_info.viewbox,
            },
            "elements": svg_info.element_counts,
            "totals": {
                "elements": svg_info.total_elements,
                "paths": svg_info.total_paths,
                "groups": svg_info.total_groups,
            },
            "path_data_bytes": svg_info.path_data_size,
            "approximate_path_length": round(svg_info.approximate_path_length, 1),
            "has_metadata": svg_info.has_metadata,
            "has_styles": svg_info.has_style,
            "namespaces": svg_info.namespaces,
        }
        click.echo(json.dumps(data, indent=2))
        return

    console.print(Panel(f"[bold]{input_file}[/bold]", border_style="cyan"))

    table = Table(show_header=True, header_style="bold")
    table.add_column("Property", style="cyan")
    table.add_column("Value")

    table.add_row("File Size", format_size(svg_info.file_size))
    table.add_row("Width", svg_info.width or "not set")
    table.add_row("Height", svg_info.height or "not set")
    table.add_row("ViewBox", svg_info.viewbox or "not set")
    table.add_row("Total Elements", str(svg_info.total_elements))
    table.add_row("Paths", str(svg_info.total_paths))
    table.add_row("Groups", str(svg_info.total_groups))
    table.add_row("Rects", str(svg_info.total_rects))
    table.add_row("Circles", str(svg_info.total_circles))
    table.add_row("Text", str(svg_info.total_text))
    table.add_row("Path Data", format_size(svg_info.path_data_size))
    table.add_row("Has Metadata", "Yes" if svg_info.has_metadata else "No")
    table.add_row("Has Styles", "Yes" if svg_info.has_style else "No")
    table.add_row("Namespaces", str(len(svg_info.namespaces)))

    console.print(table)

    if svg_info.element_counts:
        elem_table = Table(title="Element Breakdown", show_header=True)
        elem_table.add_column("Element", style="cyan")
        elem_table.add_column("Count", justify="right")
        for elem, count in sorted(svg_info.element_counts.items(), key=lambda x: -x[1]):
            elem_table.add_row(elem, str(count))
        console.print(elem_table)


@cli.command()
@click.argument("directory", type=click.Path(exists=True))
@click.option("--operation", "-op", default="optimize",
              type=click.Choice(["optimize", "clean", "animate"]),
              help="Operation to perform")
@click.option("--effect", "-e", default="draw", help="Animation effect (for animate)")
@click.option("--precision", "-p", default=2, help="Decimal precision (for optimize)")
@click.option("--suffix", "-s", default=None, help="Output suffix (default: .opt/.clean/.animated)")
def batch(directory, operation, effect, precision, suffix):
    """Process all SVGs in a directory."""
    svg_files = list(Path(directory).glob("*.svg"))
    # Exclude already-processed files
    svg_files = [f for f in svg_files
                 if not any(f.stem.endswith(s) for s in (".opt", ".clean", ".animated"))]

    if not svg_files:
        console.print("[yellow]No SVG files found in directory.[/yellow]")
        return

    console.print(f"\n  Processing {len(svg_files)} SVG file(s) with [cyan]{operation}[/cyan]...\n")

    total_original = 0
    total_optimized = 0

    suffix_map = {"optimize": ".opt", "clean": ".clean", "animate": ".animated"}
    out_suffix = suffix or suffix_map[operation]

    for svg_file in svg_files:
        content = svg_file.read_text(encoding="utf-8")
        original_size = len(content.encode("utf-8"))
        total_original += original_size

        try:
            if operation == "optimize":
                root, _ = parse_svg(content)
                optimized = optimize_svg(root, precision=precision)
                result = '<?xml version="1.0" encoding="UTF-8"?>\n' + to_string(optimized)
            elif operation == "clean":
                result = clean_svg(content)
            elif operation == "animate":
                root, _ = parse_svg(content)
                animated = add_animation(root, effect=effect)
                result = '<?xml version="1.0" encoding="UTF-8"?>\n' + to_string(animated)
            else:
                continue

            output_path = svg_file.parent / f"{svg_file.stem}{out_suffix}.svg"
            output_path.write_text(result, encoding="utf-8")
            result_size = len(result.encode("utf-8"))
            total_optimized += result_size

            savings = original_size - result_size
            pct = (savings / original_size * 100) if original_size > 0 else 0
            color = "green" if savings > 0 else "yellow"
            console.print(f"  [{color}]{svg_file.name}[/{color}]: "
                          f"{format_size(original_size)} -> {format_size(result_size)} "
                          f"([{color}]{pct:+.1f}%[/{color}])")

        except Exception as e:
            console.print(f"  [red]{svg_file.name}[/red]: Error - {e}")

    if total_original > 0:
        total_savings = total_original - total_optimized
        total_pct = (total_savings / total_original * 100)
        console.print(f"\n  [bold]Total:[/bold] {format_size(total_original)} -> "
                      f"{format_size(total_optimized)} "
                      f"([green]-{format_size(total_savings)}, {total_pct:.1f}%[/green])")


if __name__ == "__main__":
    cli()
