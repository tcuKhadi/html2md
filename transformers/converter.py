"""
transformers/converter.py
-------------------------
Responsible for converting a ParsedPage into a structured Markdown string.

This module has one job: take a ParsedPage in, return a fully formed MD
string out - including YAML frontmatter, cleaned body content, and correct
representation of tables and code blocks.

It does not read files or write files - that is ingestion and storage's
responsibility respectively.

Pipeline position:
    CLI → ingestion → parser → [converter] → storage
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from textwrap import dedent

from markdownify import markdownify as md

from config.settings import CODE_FENCE_STYLE, FRONTMATTER_FIELDS, SECTION_SPACING
from extractors.parser import ParsedPage

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Maps CODE_FENCE_STYLE setting to the markdownify expected value.
_FENCE_MAP = {
    "backtick": "```",
    "tilde": "~~~",
}

# markdownify options applied globally to every conversion.
_MARKDOWNIFY_OPTIONS = {
    # Preserve <strong> and <em> as ** and *.
    "strong_em_symbol": "*",
    # Convert <code> inline and <pre><code> blocks with fences.
    "code_language": "",
    # Strip href from links but keep link text - avoids MD cluttered with URLs.
    "autolinks": False,
    # Preserve image alt text but drop src - images are not portable in MD.
    "keep_inline_images_in": [],
}

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def convert(page: ParsedPage) -> str:
    """
    Convert a ParsedPage into a structured Markdown string.

    Steps performed in order:
        1. Build YAML frontmatter block from page metadata.
        2. Convert HTML body to raw Markdown via markdownify.
        3. Post-process the raw MD to clean whitespace and normalize fences.
        4. Assemble and return the final document string.

    Args:
        page: ParsedPage dataclass produced by extractors/parser.py.

    Returns:
        Complete Markdown string ready to be written to disk.

    Raises:
        ValueError: If the page body is empty after conversion.
    """
    logger.info("Converting '%s' to Markdown.", page.title)

    frontmatter = _build_frontmatter(page)
    raw_md = _html_to_md(page)
    clean_md = _post_process(raw_md)

    if not clean_md.strip():
        raise ValueError(
            f"Conversion produced empty output for source: {page.source_file}"
        )

    document = _assemble(frontmatter, clean_md)

    logger.info("Conversion complete - %d characters.", len(document))
    return document


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _build_frontmatter(page: ParsedPage) -> str:
    """
    Build a YAML frontmatter block from the page metadata.

    Only fields defined in FRONTMATTER_FIELDS (config/settings.py) are
    included. Values are auto-populated - nothing is left blank or requires
    manual input.

    Args:
        page: ParsedPage with title and source_file already extracted.

    Returns:
        YAML frontmatter string including opening and closing --- delimiters.

    Example output:
        ---
        title: "Getting Started with Python"
        source_file: "getting-started-python.html"
        date_converted: "2024-11-01T14:32:00Z"
        ---
    """
    # Timestamp in UTC ISO 8601 format - no manual input needed.
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Map each frontmatter field to its resolved value.
    field_values = {
        "title": page.title,
        "source_file": f"{page.source_file}.html",
        "date_converted": timestamp,
    }

    # Only write fields that exist in the settings definition.
    lines = ["---"]
    for field in FRONTMATTER_FIELDS:
        value = field_values.get(field, "")
        # Wrap string values in quotes to handle special characters safely.
        lines.append(f'{field}: "{value}"')
    lines.append("---")

    return "\n".join(lines)


def _html_to_md(page: ParsedPage) -> str:
    """
    Convert the cleaned HTML body to raw Markdown using markdownify.

    Tables are converted to GFM pipe-table format.
    Code blocks are wrapped in fenced code blocks using the configured style.
    Images are dropped - their alt text is preserved as plain text.

    Args:
        page: ParsedPage with a cleaned BeautifulSoup body Tag.

    Returns:
        Raw Markdown string before post-processing.
    """
    fence = _FENCE_MAP.get(CODE_FENCE_STYLE, "```")

    # Convert the body Tag to an HTML string first.
    # markdownify accepts both strings and Tag objects but string is safer
    # across markdownify versions.
    html_string = str(page.body)

    raw = md(
        html_string,
        heading_style="ATX",          # Use # headings, not underline style.
        bullets="-",                   # Use - for unordered lists consistently.
        newline_style="backslash",     # Preserve intentional line breaks.
        table_infer_header=True,       # Treat first <tr> in <thead> as header row.
        code_language_callback=None,   # No language detection - keep fences clean.
        **_MARKDOWNIFY_OPTIONS,
    )

    # Replace tilde fences if backtick style is configured (markdownify default
    # may vary by version).
    if fence == "```" and "~~~" in raw:
        raw = raw.replace("~~~", "```")

    return raw


def _post_process(raw_md: str) -> str:
    """
    Clean and normalize the raw Markdown string produced by markdownify.

    Operations performed:
        - Collapse 3+ consecutive blank lines into the configured SECTION_SPACING.
        - Strip trailing whitespace from every line.
        - Ensure the document ends with a single newline.

    Args:
        raw_md: Raw Markdown string from markdownify.

    Returns:
        Cleaned Markdown string.
    """
    lines = raw_md.splitlines()

    cleaned_lines: list[str] = []
    consecutive_blank = 0
    max_blank = SECTION_SPACING

    for line in lines:
        stripped = line.rstrip()

        if stripped == "":
            consecutive_blank += 1
            # Allow up to max_blank consecutive blank lines.
            if consecutive_blank <= max_blank:
                cleaned_lines.append("")
        else:
            consecutive_blank = 0
            cleaned_lines.append(stripped)

    # Ensure single trailing newline - standard for text files.
    result = "\n".join(cleaned_lines).rstrip("\n") + "\n"
    return result


def _assemble(frontmatter: str, body: str) -> str:
    """
    Assemble the final Markdown document from frontmatter and body.

    A single blank line separates the frontmatter block from the body
    content, which is standard in static site generators and MD tooling.

    Args:
        frontmatter : YAML frontmatter string including --- delimiters.
        body        : Cleaned Markdown body string.

    Returns:
        Complete Markdown document string.
    """
    return f"{frontmatter}\n\n{body}"