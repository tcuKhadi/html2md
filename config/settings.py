"""
config/settings.py
------------------
Central configuration for the html2md pipeline.

All path resolution and environment variable loading happens here.
No other module should hardcode paths or read from .env directly.

Usage:
    from config.settings import OUTPUT_DIR, FRONTMATTER_FIELDS
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

# Load variables from .env at the project root.
# This must run before any setting that reads os.environ.
load_dotenv()

# ---------------------------------------------------------------------------
# Project root
# ---------------------------------------------------------------------------

# Resolves to the html2md/ directory regardless of where the script is called from.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

# All converted MD files land here.
# Override by setting OUTPUT_DIR in .env, otherwise defaults to output/md/.
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", PROJECT_ROOT / "output" / "md"))

# ---------------------------------------------------------------------------
# Frontmatter
# ---------------------------------------------------------------------------

# Fields automatically populated in every output MD file.
# Values are extracted from the HTML - nothing is filled in manually.
FRONTMATTER_FIELDS = {
    "title": None,          # Extracted from <title> tag or first <h1>
    "source_file": None,    # Original HTML filename passed to the CLI
    "date_converted": None, # UTC timestamp generated at conversion time
}

# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

# HTML tags that are stripped entirely - content inside them is also removed.
# These are noise elements that never contain meaningful page content.
NOISE_TAGS = [
    "script",
    "style",
    "noscript",
    "iframe",
    "head",
]

# HTML tags that are removed as wrappers but whose inner content is kept.
# Nav, header, and footer are structural chrome, not content.
UNWRAP_TAGS = [
    "nav",
    "header",
    "footer",
    "aside",
]

# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------

# Number of blank lines between top-level MD sections.
SECTION_SPACING = 1

# Markdown code fence style. Options: "backtick" (```) or "tilde" (~~~).
CODE_FENCE_STYLE = "backtick"