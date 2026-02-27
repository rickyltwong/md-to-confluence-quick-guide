# md-to-confluence-quick-guide

Publish a Markdown git repo to self-hosted Confluence Data Center using [mark](https://github.com/kovetskiy/mark). Just put your `.md` files in `docs/`, configure `.env`, and run the publish script. The directory structure becomes the Confluence page tree automatically.

## Quick Start

```bash
# 1. Clone
git clone git@github.com:rickyltwong/md-to-confluence-quick-guide.git
cd md-to-confluence-quick-guide

# 2. Install mark
bash scripts/install_mark.sh ~/.local/bin

# 3. Configure
cp .env.example .env
# Edit .env with your Confluence PAT, URL, space key
```

### Create a Personal Access Token

1. Log in to Confluence
2. Avatar (top-right) > **Profile** > **Personal Access Tokens** > **Create token**
3. Copy the token and paste it into `.env`

### Configure `.env`

```bash
CONFLUENCE_PAT="your-token"
CONFLUENCE_URL="https://kcniconfluence.camh.ca"
CONFLUENCE_SPACE="~Your_Username"

# (Optional) deploy under an existing page -- use its exact title
CONFLUENCE_PARENT=""
```

To find a page's exact title from its URL, replace `+` with spaces:

```
https://kcniconfluence.camh.ca/.../pages/182780546/Standard+Operating+Procedures
                                                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                                                   Title = "Standard Operating Procedures"
```

### Write your docs

Put Markdown files in `docs/`. The directory structure becomes the page hierarchy:

```
docs/
  index.md              --> root page
  troubleshooting.md    --> child of root
  setup/
    index.md            --> section parent (child of root)
    installation.md     --> child of Setup
    configuration.md    --> child of Setup
```

Each file's `# H1` heading becomes the Confluence page title. Each directory's `index.md` is the parent for files in that directory.

### Publish

```bash
# Preview (no changes to Confluence)
bash scripts/publish.sh --dry-run

# Publish for real
bash scripts/publish.sh

# (Optional) auto-publish on every git commit
git config core.hooksPath .githooks
```

Source files are never modified -- headers are injected into a temp staging directory and cleaned up automatically.

## What's in this repo

```
scripts/
  install_mark.sh       # Downloads the mark binary
  inject_headers.py     # Stages docs/ with mark headers (called by publish.sh)
  publish.sh            # Inject headers -> publish -> cleanup
docs/
  index.md              # Root page + full guide
  troubleshooting.md    # Common errors + REST API reference
  setup/
    index.md            # Setup section parent
    installation.md     # Installing mark
    configuration.md    # .env configuration
  api/
    index.md            # API section parent
    authentication.md   # Auth methods
.githooks/
  post-commit           # Optional auto-publish hook
.env.example            # Credentials template
```

## Full Guide

See [docs/index.md](docs/index.md) for the complete guide covering `mark` CLI flags, metadata headers, troubleshooting, and the Confluence REST API.
