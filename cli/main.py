"""
cli/main.py
-----------
Entry point for the html2md pipeline.

Wires together all pipeline stages in order:
    ingestion → extraction → transformation → storage

Usage:
    # Convert a single HTML file
    uv run python -m cli.main /path/to/file.html

    # Convert all HTML files in a directory (recursive)
    uv run python -m cli.main /path/to/directory/

The script exits with code 0 if all files processed successfully.
If some files fail, it exits with code 1 and prints a summary.
If the input path is invalid, it exits immediately with code 2.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from ingestion.loader import resolve_input
from extractors.parser import parse_html_file
from transformers.converter import convert
from storage.writer import write_markdown

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

# Configure logging for the entire pipeline here at the entry point.
# All modules use logging.getLogger(__name__) and inherit this config.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s - %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CLI argument definition
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    """
    Build and return the CLI argument parser.

    Returns:
        Configured ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="html2md",
        description=(
            "Convert local HTML files to structured Markdown.\n"
            "Accepts a single .html file or a directory of .html files."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run python -m cli.main ./pages/index.html\n"
            "  uv run python -m cli.main ./pages/\n"
            "  uv run python -m cli.main ./pages/ --verbose"
        ),
    )

    parser.add_argument(
        "input",
        type=str,
        help="Path to a single .html file or a directory containing .html files.",
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        default=False,
        help="Enable debug-level logging for detailed pipeline output.",
    )

    return parser


# ---------------------------------------------------------------------------
# Pipeline orchestration
# ---------------------------------------------------------------------------


def _process_file(file_path: Path) -> Path | None:
    """
    Run a single HTML file through the full pipeline.

    Stages:
        1. parse_html_file  - read and clean the HTML, extract metadata.
        2. convert          - build structured Markdown with frontmatter.
        3. write_markdown   - write the output .md file to disk.

    Args:
        file_path: Resolved path to a single .html file.

    Returns:
        Path to the written .md file on success.
        None if any stage raises an exception (error is logged, not re-raised).
    """
    logger.info("Processing: %s", file_path.name)

    try:
        # Stage 1 - Parse
        page = parse_html_file(file_path)

        # Stage 2 - Convert
        markdown = convert(page)

        # Stage 3 - Write
        output_path = write_markdown(page.title, markdown, str(file_path))

        logger.info("Done: %s → %s", file_path.name, output_path.name)
        return output_path

    except FileNotFoundError as exc:
        logger.error("File not found - %s", exc)
    except ValueError as exc:
        logger.error("Conversion error - %s", exc)
    except OSError as exc:
        logger.error("File system error - %s", exc)
    except Exception as exc:  # noqa: BLE001
        # Catch-all so one bad file never kills the rest of the batch.
        logger.error("Unexpected error processing '%s' - %s", file_path.name, exc)

    return None


def _run(input_path: str) -> int:
    """
    Resolve input, iterate over all HTML files, and run the pipeline.

    Args:
        input_path: Raw string path from the CLI argument.

    Returns:
        Exit code - 0 for full success, 1 if any files failed, 2 for
        invalid input path.
    """
    # ---------------------------------------------------------------------------
    # Stage 0 - Resolve input to a list of HTML file paths
    # ---------------------------------------------------------------------------
    try:
        html_files = resolve_input(input_path)
    except FileNotFoundError as exc:
        logger.error("Invalid input - %s", exc)
        return 2
    except ValueError as exc:
        logger.error("Invalid input - %s", exc)
        return 2

    total = len(html_files)
    logger.info("Starting pipeline - %d file(s) to process.", total)

    # ---------------------------------------------------------------------------
    # Stage 1–3 - Process each file through the full pipeline
    # ---------------------------------------------------------------------------
    succeeded: list[Path] = []
    failed: list[Path] = []

    for file_path in html_files:
        result = _process_file(file_path)

        if result is not None:
            succeeded.append(result)
        else:
            failed.append(file_path)

    # ---------------------------------------------------------------------------
    # Summary
    # ---------------------------------------------------------------------------
    print()  # Visual separator before summary
    print("─" * 50)
    print(f"  html2md - run complete")
    print(f"  Total   : {total}")
    print(f"  Success : {len(succeeded)}")
    print(f"  Failed  : {len(failed)}")
    print("─" * 50)

    if failed:
        print("\nFailed files:")
        for f in failed:
            print(f"  ✗  {f}")
        print()

    if succeeded:
        print(f"\nOutput written to: {succeeded[0].parent}")
        print()

    return 0 if not failed else 1


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """
    Parse CLI arguments and run the pipeline.

    Handles --verbose flag by raising the root logger to DEBUG level
    before any pipeline code runs.
    """
    parser = _build_parser()
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Verbose mode enabled.")

    exit_code = _run(args.input)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()