"""
ingestion/loader.py
-------------------
Responsible for resolving the CLI input into a list of HTML file paths
ready for the pipeline to process.

Accepts either:
    - A single .html file path
    - A directory path (scanned recursively for .html files)

Non-HTML files are skipped with a warning. The pipeline always continues
regardless of skipped files - a bad file never kills the whole run.

Pipeline position:
    CLI → [loader] → parser → converter → writer
"""

from __future__ import annotations

import logging
from pathlib import Path

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Only files with this extension are accepted as valid input.
HTML_EXTENSION = ".html"

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def resolve_input(input_path: str | Path) -> list[Path]:
    """
    Resolve a CLI-supplied path into an ordered list of HTML file paths.

    Behavior:
        - Single file  : Validated and returned as a one-item list.
        - Directory    : Recursively walked. All .html files collected.
        - Non-HTML file: Skipped with a warning, never raises.
        - Empty result : Raises ValueError so the CLI can surface a clear
                         message instead of silently doing nothing.

    Args:
        input_path: Path to a single .html file or a directory containing
                    .html files. Accepts str or Path.

    Returns:
        List of resolved Path objects pointing to .html files, in the order
        they were discovered (depth-first for directories).

    Raises:
        FileNotFoundError : If the given path does not exist on disk.
        ValueError        : If no .html files are found at the given path.
    """
    input_path = Path(input_path).resolve()

    if not input_path.exists():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")

    if input_path.is_file():
        return _resolve_single_file(input_path)

    if input_path.is_dir():
        return _resolve_directory(input_path)

    # Covers edge cases like broken symlinks.
    raise ValueError(f"Input path is neither a file nor a directory: {input_path}")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _resolve_single_file(file_path: Path) -> list[Path]:
    """
    Validate and return a single HTML file as a one-item list.

    Args:
        file_path: Path to the file to validate.

    Returns:
        List containing the single validated Path.

    Raises:
        ValueError: If the file does not have an .html extension.
    """
    if file_path.suffix.lower() != HTML_EXTENSION:
        raise ValueError(
            f"Expected an .html file, got: {file_path.name}\n"
            f"Only {HTML_EXTENSION} files are supported as input."
        )

    logger.info("Single file mode - resolved: %s", file_path)
    return [file_path]


def _resolve_directory(dir_path: Path) -> list[Path]:
    """
    Recursively walk a directory and collect all .html files.

    Files with any other extension are logged as warnings and skipped.
    The walk is depth-first. Files within the same directory are returned
    in filesystem order (typically alphabetical on Linux).

    Args:
        dir_path: Path to the directory to scan.

    Returns:
        List of Path objects for every .html file found, in discovery order.

    Raises:
        ValueError: If no .html files are found anywhere in the directory tree.
    """
    logger.info("Directory mode - scanning: %s", dir_path)

    html_files: list[Path] = []
    skipped: int = 0

    # rglob("*") walks all files in the directory and all subdirectories.
    # Sorting ensures consistent, reproducible processing order across runs.
    all_files = sorted(dir_path.rglob("*"))

    for file_path in all_files:
        # Skip directories themselves - rglob returns both files and dirs.
        if file_path.is_dir():
            continue

        if file_path.suffix.lower() == HTML_EXTENSION:
            html_files.append(file_path)
            logger.debug("Queued: %s", file_path.name)
        else:
            logger.warning(
                "Skipping non-HTML file: %s (extension: '%s')",
                file_path.name,
                file_path.suffix or "none",
            )
            skipped += 1

    if skipped:
        logger.warning(
            "%d non-HTML file(s) were skipped. Only .html files are processed.",
            skipped,
        )

    if not html_files:
        raise ValueError(
            f"No .html files found in directory: {dir_path}\n"
            "Ensure the directory contains .html files and try again."
        )

    logger.info(
        "Found %d HTML file(s) to process in: %s", len(html_files), dir_path
    )
    return html_files