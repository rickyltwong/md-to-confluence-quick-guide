# Publishing Markdown to Confluence with mark

A guide for deploying a Markdown-based git repository to self-hosted Confluence Data Center using [mark](https://github.com/kovetskiy/mark).

Tested against **Confluence 9.2.x** but applies to any Data Center release **7.9+**.

## Overview

`mark` is a single Go binary that reads Markdown files, converts them to Confluence XHTML storage format, and pushes them to Confluence via the REST API. Each Markdown file gets a small block of HTML comment headers that tell `mark` which Confluence space, parent page, and title to use.

These headers are invisible in every Markdown renderer (GitHub, Docsify, MkDocs) so they don't affect your existing docs site.

```
Markdown file  -->  mark reads headers  -->  Converts to XHTML  -->  REST API PUT  -->  Confluence page
```

## How mark Works

`mark` identifies pages by **title within a Confluence space**. It uses HTML comment headers at the top of each Markdown file to determine:

- Which **space** the page belongs to
- Which **parent page** it sits under (hierarchy)
- What **title** to use in Confluence

On each run, `mark` either creates the page (if it doesn't exist) or updates it (if the title already exists under the same parent).

### Key CLI Flags

| What you want | Flag | NOT this |
|---|---|---|
| PAT authentication | `-p "$TOKEN"` (no `-u` needed) | `--token` does not exist |
| Base Confluence URL | `--base-url` or `-b` | |
| Skip TLS verification | `--insecure-skip-tls-verify` | `--ssl-no-verify` does not exist |
| Don't stop on errors | `--continue-on-error` | |
| Suppress email notifications | `--minor-edit` | |
| Preview without publishing | `--dry-run` | |
| File glob (must quote) | `--files '**/*.md'` | |

### PAT Authentication

PATs go through the **`-p` (password) flag**. Do not pass `-u` when using a PAT -- the absence of a username signals bearer-token mode.

```bash
mark -b "https://confluence.example.com" \
     -p "$CONFLUENCE_PAT" \
     --files 'docs/**/*.md'
```

> **Wrong:** `--token` does not exist as a flag. `-u` is not needed with PATs.

## Metadata Headers (How mark Knows Where Pages Go)

`mark` uses HTML comment headers at the top of each Markdown file to determine the Confluence space, parent page, and title. After injection, a file looks like this:

```markdown
<!-- Space: ~Your_Username -->
<!-- Parent: Parent Page Title -->
<!-- Title: This Page Title -->

# Your Heading Here

Content...
```

**Doc writers do not add these manually.** This repo includes `scripts/inject_headers.py` which handles it. The publish script runs injection automatically before every publish. Source files are never modified -- headers are injected into a temporary staging directory (`.confluence-stage/`) which is cleaned up after publishing.

### How the Injection Script Works

`scripts/inject_headers.py` reads configuration from `.env`:

- `CONFLUENCE_SPACE` -- which space to publish to
- `CONFLUENCE_PARENT` -- (optional) nest everything under an existing Confluence page

It copies `docs/` into `.confluence-stage/` with headers prepended. The **directory structure defines the page hierarchy** -- no sidebar or config file needed:

- `docs/index.md` is the **root page**
- Each subdirectory's `index.md` becomes a **section parent page**
- Other `.md` files are **children** of the `index.md` in their directory
- Page titles are derived from each file's `# H1` heading

```
docs/
  index.md                --> root page
  troubleshooting.md      --> child of root
  setup/
    index.md              --> child of root, parent for setup/*
    installation.md       --> child of "setup/index.md"
    configuration.md      --> child of "setup/index.md"
  api/
    index.md              --> child of root, parent for api/*
    authentication.md     --> child of "api/index.md"
```

On Confluence (with `CONFLUENCE_PARENT="Standard Operating Procedures"`):

```
Standard Operating Procedures        <-- existing page (not touched)
  +-- My Docs Root                   <-- docs/index.md
        +-- Troubleshooting          <-- docs/troubleshooting.md
        +-- Setup Guide              <-- docs/setup/index.md
        |     +-- Installation       <-- docs/setup/installation.md
        |     +-- Configuration      <-- docs/setup/configuration.md
        +-- API Reference            <-- docs/api/index.md
              +-- Authentication     <-- docs/api/authentication.md
```

Run it standalone to preview what would be staged:

```bash
# Load .env then dry-run
set -a; source .env; set +a
python scripts/inject_headers.py --dry-run
```

### Header Fields

| Header | Required | Description |
|---|---|---|
| `Space` | Yes | Confluence space key. Personal spaces use `~Username` format |
| `Parent` | No | Title of the parent page. Omit for root-level pages |
| `Title` | Yes | Page title in Confluence. Must be unique under its parent |
| `Label` | No | Comma-separated labels |

### Critical Rule: Unique Titles

`mark` identifies pages by **title within a space**. If two files have the same `<!-- Title: -->` under the same parent, the second one **silently overwrites** the first. No warning, no error.

The injection script derives titles from `# H1` headings, so make sure each doc has a unique H1.

## The Publish Script

This repo includes `scripts/publish.sh`:

```bash
# Publish all docs with mark headers
bash scripts/publish.sh

# Dry run (preview, no changes made)
bash scripts/publish.sh --dry-run
```

### What It Does

1. Loads credentials from `.env`
2. Runs `inject_headers.py` to inject/refresh mark headers
3. Verifies `mark` is installed
4. Publishes all `*.md` files under `docs/`

### Customizing Globs

The default script publishes `docs/**/*.md`. Edit the glob patterns in `scripts/publish.sh` to match your repo layout.

**Important:** Avoid `**/*.md` as it matches `.venv/`, `node_modules/`, `_drafts/`, and other directories. Files without mark headers produce noisy errors. Use targeted globs instead:

```bash
for pattern in \
  'docs/**/*.md' \
  'guides/**/*.md'; do
  mark "${MARK_OPTS[@]}" --files "$pattern"
done
```

## Automatic Publishing via Git Hook

This repo includes a post-commit hook at `.githooks/post-commit`.

### Enable It

```bash
git config core.hooksPath .githooks
```

After this, every `git commit` automatically publishes all pages to Confluence.

### Disable It

```bash
git config --unset core.hooksPath
```

Or skip it for a single commit:

```bash
git commit --no-verify -m "your message"
```
