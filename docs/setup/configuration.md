# Configuration

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

## Required Variables

| Variable | Description |
|---|---|
| `CONFLUENCE_PAT` | Personal Access Token |
| `CONFLUENCE_URL` | Base URL of your Confluence instance |
| `CONFLUENCE_SPACE` | Space key (e.g. `~Ricky_Wong`) |

## Optional Variables

| Variable | Description |
|---|---|
| `CONFLUENCE_PARENT` | Nest docs under an existing page (use exact title) |
