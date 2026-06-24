"""
extractors/parser.py
--------------------
Responsible for reading a raw HTML file and returning a clean, structured
representation of its content.

This module has one job: take HTML in, return a ParsedPage dataclass out.
It does not convert to Markdown - that is the transformer's responsibility.

Pipeline position:
    CLI → ingestion → [parser] → transformer → storage
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup, Tag

from config.settings import NOISE_TAGS, UNWRAP_TAGS

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data contract
# ---------------------------------------------------------------------------


@dataclass
class ParsedPage:
    """
    Structured representation of a parsed HTML page.

    Attributes:
        title       : Page title extracted from <title> or first <h1>.
        source_file : Original HTML filename (stem only, no extension).
        body        : Cleaned BeautifulSoup Tag representing the page body.
        raw_html    : Original HTML string before any processing.
        headings    : Ordered list of (level, text) tuples found in the body.
        has_tables  : True if at least one <table> element exists in the body.
        has_code    : True if at least one <pre> or <code> element exists.
    """

    title: str
    source_file: str
    body: Tag
    raw_html: str
    headings: list[tuple[int, str]] = field(default_factory=list)
    has_tables: bool = False
    has_code: bool = False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def parse_html_file(file_path: str | Path) -> ParsedPage:
    """
    Read an HTML file from disk and return a ParsedPage.

    This is the single entry point for this module. All internal steps
    (reading, cleaning, extracting metadata) are called from here.

    Args:
        file_path: Absolute or relative path to the .html file.

    Returns:
        ParsedPage dataclass with cleaned body and extracted metadata.

    Raises:
        FileNotFoundError : If the file does not exist at the given path.
        ValueError        : If the file is empty or contains no parseable HTML.
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"HTML file not found: {file_path}")

    logger.info("Reading file: %s", file_path)
    raw_html = file_path.read_text(encoding="utf-8", errors="replace")

    if not raw_html.strip():
        raise ValueError(f"File is empty: {file_path}")

    soup = BeautifulSoup(raw_html, "lxml")

    # Remove noise and unwrap structural chrome before any extraction.
    # Order matters - strip noise first, then unwrap chrome, then strip
    # nav lists whose wrapper tags have already been removed.
    _strip_noise(soup)
    _unwrap_chrome(soup)
    _strip_nav_lists(soup)

    title = _extract_title(soup)
    body = _extract_body(soup)
    headings = _extract_headings(body)
    has_tables = bool(body.find("table"))
    has_code = bool(body.find(["pre", "code"]))

    logger.info(
        "Parsed '%s' - headings: %d, tables: %s, code: %s",
        title,
        len(headings),
        has_tables,
        has_code,
    )

    return ParsedPage(
        title=title,
        source_file=file_path.stem,
        body=body,
        raw_html=raw_html,
        headings=headings,
        has_tables=has_tables,
        has_code=has_code,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _strip_noise(soup: BeautifulSoup) -> None:
    """
    Decompose noise tags entirely - both the tag and its inner content
    are removed from the tree.

    Operates in-place on the soup object.

    Args:
        soup: Parsed BeautifulSoup document.
    """
    for tag_name in NOISE_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()
            logger.debug("Removed noise tag: <%s>", tag_name)


def _unwrap_chrome(soup: BeautifulSoup) -> None:
    """
    Unwrap structural chrome tags - the wrapper is removed but its
    inner content is preserved in the tree.

    This keeps text inside <nav>, <header>, <footer>, and <aside>
    out of the output without silently discarding content.

    Args:
        soup: Parsed BeautifulSoup document.
    """
    for tag_name in UNWRAP_TAGS:
        for tag in soup.find_all(tag_name):
            tag.unwrap()
            logger.debug("Unwrapped chrome tag: <%s>", tag_name)


def _strip_nav_lists(soup: BeautifulSoup) -> None:
    """
    Decompose any <ul> or <ol> where every <li> contains only an <a> tag.

    These are navigation lists - sidebar menus, breadcrumbs, table of
    contents links - not content. A list is classified as navigation if
    100% of its <li> elements contain nothing but an anchor tag and
    optional whitespace.

    Operates in-place on the soup object.

    Args:
        soup: Parsed BeautifulSoup document.
    """
    for list_tag in soup.find_all(["ul", "ol"]):
        items = list_tag.find_all("li", recursive=False)

        # Skip empty lists - nothing to classify.
        if not items:
            continue

        # A list is nav-only if every <li> has an <a> as its sole
        # meaningful child (ignoring whitespace text nodes).
        all_nav = all(_is_link_only_item(li) for li in items)

        if all_nav:
            logger.debug(
                "Stripped nav list with %d link-only items.", len(items)
            )
            list_tag.decompose()


def _is_link_only_item(li_tag: Tag) -> bool:
    """
    Return True if a <li> element contains only an <a> tag and whitespace.

    A <li> qualifies as link-only when its non-whitespace children consist
    of exactly one element and that element is an <a> tag. Nested <ul>
    inside a <li> (dropdown menus) also qualify - they are nav structure,
    not content.

    Args:
        li_tag: A <li> BeautifulSoup Tag to inspect.

    Returns:
        True if the <li> is link-only, False if it contains real content.
    """
    # Collect all child elements, ignoring pure whitespace text nodes.
    children = [
        child for child in li_tag.children
        if not (isinstance(child, str) and child.strip() == "")
    ]

    if not children:
        return True

    # Single child that is an <a> tag - classic nav item.
    if len(children) == 1 and getattr(children[0], "name", None) == "a":
        return True

    # Single child that is a nested <ul> or <ol> - dropdown nav structure.
    if len(children) == 1 and getattr(children[0], "name", None) in ("ul", "ol"):
        return True

    # <a> tag followed by a nested <ul> - expandable nav item.
    if (
        len(children) == 2
        and getattr(children[0], "name", None) == "a"
        and getattr(children[1], "name", None) in ("ul", "ol")
    ):
        return True

    return False


def _extract_title(soup: BeautifulSoup) -> str:
    """
    Extract the page title using a fallback chain:
        1. <title> tag content
        2. First <h1> tag content
        3. Filename fallback - handled upstream by the caller

    Args:
        soup: Parsed BeautifulSoup document.

    Returns:
        Title string, stripped of whitespace. Returns "Untitled" if nothing found.
    """
    # Prefer the <title> tag - most reliable source for page intent.
    title_tag = soup.find("title")
    if title_tag and title_tag.get_text(strip=True):
        return title_tag.get_text(strip=True)

    # Fall back to the first <h1> in the document.
    h1_tag = soup.find("h1")
    if h1_tag and h1_tag.get_text(strip=True):
        logger.debug("No <title> found - using first <h1> as title.")
        return h1_tag.get_text(strip=True)

    logger.warning("No title or <h1> found - defaulting to 'Untitled'.")
    return "Untitled"


def _extract_body(soup: BeautifulSoup) -> Tag:
    """
    Return the <body> tag if present, otherwise return the full document.

    Some downloaded HTML files omit <body> - falling back to the full
    soup prevents silent data loss in those cases.

    Args:
        soup: Parsed BeautifulSoup document.

    Returns:
        A BeautifulSoup Tag representing the content root.
    """
    body = soup.find("body")
    if body:
        return body

    logger.warning("No <body> tag found - using full document as content root.")
    return soup


def _extract_headings(body: Tag) -> list[tuple[int, str]]:
    """
    Walk the body and collect all headings in document order.

    Args:
        body: Cleaned body Tag from the parsed document.

    Returns:
        List of (level, text) tuples, e.g. [(1, "Intro"), (2, "Background")].
        Level is an integer 1–6 matching the heading tag number.
    """
    heading_tags = ["h1", "h2", "h3", "h4", "h5", "h6"]
    headings = []

    for tag in body.find_all(heading_tags):
        level = int(tag.name[1])  # "h2" → 2
        text = tag.get_text(strip=True)
        if text:
            headings.append((level, text))

    return headings