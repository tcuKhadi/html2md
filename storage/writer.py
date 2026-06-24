"""
storage/writer.py
-----------------
Responsible for writing converted Markdown content to disk.

This module has one job: take a filename and a Markdown string, resolve
the correct output path, and write the file. It handles directory creation,
filename slugification, and collision avoidance.

It does not parse HTML or build Markdown - those are the extractor and
transformer's responsibilities.

Pipeline position:
    CLI → ingestion → parser → converter → [writer]
"""

from __future__ import annotations

import logging
from pathlib import Path

from slugify import slugify

from config.settings import OUTPUT_DIR

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def write_markdown(title: str, content: str, source_file: str = "") -> Path:
    """
    Write a Markdown string to disk under the configured output directory.

    The output filename is derived from the page title - slugified to produce
    a clean, filesystem-safe name. If a file with the same name already exists,
    a numeric suffix is appended to avoid silent overwrites.

    Args:
        title   : Page title used to generate the output filename.
        content : Complete Markdown string including frontmatter and body.

    Returns:
        Path to the file that was written.

    Raises:
        OSError: If the output directory cannot be created or the file
                 cannot be written due to permissions or disk issues.
    """
    _ensure_output_dir()

    filename = _build_filename(title, source_file)
    output_path = _resolve_path(filename)

    logger.info("Writing output to: %s", output_path)
    output_path.write_text(content, encoding="utf-8")
    logger.info("Write complete: %s", output_path.name)

    return output_path


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _ensure_output_dir() -> None:
    """
    Create the output directory if it does not already exist.

    Uses mkdir with parents=True so the full path is created in one call
    even if intermediate directories are missing. exist_ok=True means this
    is a no-op when the directory already exists.

    Raises:
        OSError: If the directory cannot be created due to permissions.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    logger.debug("Output directory confirmed: %s", OUTPUT_DIR)


def _build_filename(title: str, source_file: str = "") -> str:
    """
    Convert a page title into a clean, filesystem-safe Markdown filename.

    If the source file has a numeric prefix (e.g. "03-some-page.html"),
    that prefix is extracted and prepended to the output filename so that
    output files sort in the same order as the input files.

    Uses python-slugify to:
        - Lowercase the title.
        - Replace spaces and special characters with hyphens.
        - Strip leading/trailing hyphens.
        - Collapse consecutive hyphens into one.

    Args:
        title       : Raw page title string extracted from the HTML.
        source_file : Original input file path. Used to extract numeric prefix.

    Returns:
        Slugified filename string with .md extension.
        Falls back to "untitled.md" if the title slugifies to an empty string.

    Examples:
        "Getting Started with Python!", ""             -> "getting-started-with-python.md"
        "Getting Started with Python!", "03-page.html" -> "03-getting-started-with-python.md"
        "   "                                          -> "untitled.md"
    """
    import re

    slug = slugify(title, separator="-", lowercase=True)

    if not slug:
        logger.warning("Title '%s' produced an empty slug - using 'html2md'.", title)
        slug = "html2md"

    # Extract leading numeric prefix from source filename if present.
    # e.g. "03-some-page.html" -> "03-"
    prefix = ""
    if source_file:
        match = re.match(r"^(\d+)-", Path(source_file).name)
        if match:
            prefix = match.group(1).zfill(2) + "-"

    return f"{prefix}{slug}.md"


def _resolve_path(filename: str) -> Path:
    """
    Resolve the full output path, appending a numeric suffix if the file
    already exists to prevent silent overwrites.

    Collision resolution pattern:
        getting-started.md → getting-started-1.md → getting-started-2.md

    Args:
        filename: Slugified filename string including .md extension.

    Returns:
        A Path object pointing to a file that does not yet exist on disk.
    """
    candidate = OUTPUT_DIR / filename

    if not candidate.exists():
        return candidate

    # Strip the .md extension, append a counter, reattach extension.
    stem = candidate.stem
    counter = 1

    while True:
        new_name = f"{stem}-{counter}.md"
        candidate = OUTPUT_DIR / new_name

        if not candidate.exists():
            logger.debug(
                "Filename collision resolved - writing to: %s", candidate.name
            )
            return candidate

        counter += 1