# html2md

A local HTML-to-Markdown pipeline. Drop an HTML file or a directory of HTML
files in, get structured Markdown out. Filenames are derived from page titles,
output includes YAML frontmatter, and the pipeline handles tables, code blocks,
and heading hierarchies automatically.

---

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) - Python package manager

---

## Installation

```bash
git clone https://github.com/your-username/html2md.git
cd html2md
uv sync
```

---

## Usage

### Convert a single HTML file

```bash
uv run python -m cli.main /path/to/file.html
```

### Convert all HTML files in a directory (recursive)

```bash
uv run python -m cli.main /path/to/directory/
```

### Verbose output (debug logging)

```bash
uv run python -m cli.main /path/to/directory/ --verbose
```

Output files are written to `output/md/`. Filenames are slugified from the
page title - for example, `Getting Started with Python` becomes
`getting-started-with-python.md`.

---

## Output format

Every converted file includes a YAML frontmatter block followed by the page
body in Markdown:

```markdown
---
title: "Getting Started with Python"
source_file: "getting-started-python.html"
date_converted: "2026-06-24T07:38:45Z"
---

# Getting Started with Python

...
```

Frontmatter fields are populated automatically - nothing is filled in manually.

---

## Configuration

All settings live in `config/settings.py`. The output directory can be
overridden by setting `OUTPUT_DIR` in a `.env` file at the project root:

```
OUTPUT_DIR=/custom/path/to/output
```

---

## Project structure

```
html2md/
├── cli/
│   └── main.py          # Entry point - parses CLI args, runs the pipeline
├── config/
│   └── settings.py      # Central config - paths, frontmatter fields, extraction rules
├── extractors/
│   └── parser.py        # Reads HTML, strips noise, returns a ParsedPage dataclass
├── ingestion/
│   └── loader.py        # Resolves CLI input to a list of HTML file paths
├── transformers/
│   └── converter.py     # Converts ParsedPage to structured Markdown with frontmatter
├── storage/
│   └── writer.py        # Writes Markdown to disk, handles filename collisions
├── workers/             # Reserved for future async/queue-based processing
├── output/md/           # All converted Markdown files land here (gitignored)
└── input/               # Drop HTML files here for batch processing (gitignored)
```

---

## Pipeline flow

```
CLI input
   ↓
ingestion/loader.py     - resolves path to list of .html files
   ↓
extractors/parser.py    - parses HTML, strips nav/noise, extracts metadata
   ↓
transformers/converter.py  - builds frontmatter, converts body to Markdown
   ↓
storage/writer.py       - writes .md file to output/md/
```

Each stage has a single responsibility. Failures in one file are logged and
skipped - the pipeline always completes the rest of the batch.

---

## Exit codes

| Code | Meaning                                     |
| ---- | ------------------------------------------- |
| 0    | All files processed successfully            |
| 1    | One or more files failed during processing  |
| 2    | Invalid input path - pipeline did not start |

---

## Dependencies

| Package        | Purpose                                    |
| -------------- | ------------------------------------------ |
| beautifulsoup4 | HTML parsing and DOM traversal             |
| lxml           | Fast HTML parser backend for BeautifulSoup |
| markdownify    | HTML-to-Markdown conversion                |
| python-slugify | Generates clean filenames from page titles |
| python-dotenv  | Loads environment variables from `.env`    |

---

## What it handles

- Full HTML pages downloaded from the browser
- Heading hierarchy (`h1`–`h6`) preserved as ATX-style MD headings
- Tables converted to GFM pipe-table format
- Code blocks wrapped in fenced backtick blocks
- YAML frontmatter auto-populated from page metadata
- Filename collisions resolved automatically with numeric suffixes
- Non-HTML files in batch directories skipped with a warning
- Empty or unreadable files logged and skipped without killing the run

---

## License

MIT
