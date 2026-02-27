# Troubleshooting and REST API Reference

## Common Errors

### `Error parsing xhtml: expected </br>`

Confluence uses XHTML (not HTML5). The parser is strict about self-closing tags:

| Wrong | Right |
|---|---|
| `<br>` | `<br/>` |
| `<img src="...">` | `<img src="..." />` |
| `&` in URLs | `&amp;` |

`mark` handles most Markdown-to-XHTML conversion, but if your Markdown contains raw HTML (common in tables), make sure it's valid XHTML.

### `FATAL unable to resolve page -- the page has fewer parents than expected`

This happens when `mark` auto-creates a parent page at the wrong hierarchy level. If child pages are processed before the parent page file, `mark` creates a placeholder at the space root instead of the correct location.

**Fix options:**

1. **Publish root first:** Process root docs before section files (the publish script does this by publishing in multiple parent-first passes).
2. **Delete and retry:** Delete the orphaned page in the Confluence UI, then re-run publish.
3. **Move via API:** Use the REST API to move the page under the correct parent (see below).

### `ERROR specified file doesn't contain metadata`

The file was matched by the glob but has no mark headers. Add headers or exclude the file from the glob.

### SSL/TLS Certificate Errors

Self-hosted Confluence instances often use internal CAs or self-signed certificates:

- **mark:** `--insecure-skip-tls-verify`
- **curl:** `-k` or `--insecure`

## Confluence REST API Basics

Useful for debugging hierarchy issues, searching for pages, or manual operations. Data Center uses **REST API v1 only** at `/rest/api/`.

> The v2 API (`/wiki/api/v2/`) is Cloud-exclusive and does **not** work on Data Center.

### Authentication

| Method | Header | Since |
|---|---|---|
| PAT (recommended) | `Authorization: Bearer <token>` | DC 7.9+ |
| Basic auth | `Authorization: Basic <base64(user:pass)>` | Always |

### Common Operations

**Search for a page by title:**

```bash
curl -sk -H "Authorization: Bearer $CONFLUENCE_PAT" \
  "$CONFLUENCE_URL/rest/api/search?cql=title=%22Page+Title%22" \
  | python3 -m json.tool
```

**Get page with version and ancestors:**

```bash
curl -sk -H "Authorization: Bearer $CONFLUENCE_PAT" \
  "$CONFLUENCE_URL/rest/api/content/PAGE_ID?expand=ancestors,version"
```

**Move a page under a different parent** (version number must be incremented):

```bash
curl -sk -X PUT \
  -H "Authorization: Bearer $CONFLUENCE_PAT" \
  -H "Content-Type: application/json" \
  "$CONFLUENCE_URL/rest/api/content/PAGE_ID" \
  -d '{
    "id": "PAGE_ID",
    "type": "page",
    "title": "Page Title",
    "version": {"number": CURRENT_VERSION_PLUS_ONE},
    "ancestors": [{"id": CORRECT_PARENT_ID}]
  }'
```

**Upload an attachment** (requires XSRF bypass header):

```bash
curl -sk -X POST \
  -H "Authorization: Bearer $CONFLUENCE_PAT" \
  -H "X-Atlassian-Token: nocheck" \
  -F "file=@./diagram.png" \
  "$CONFLUENCE_URL/rest/api/content/PAGE_ID/child/attachment"
```

### Personal Space Keys

Personal spaces use `~Username` as the space key (e.g. `~Ricky_Wong`). The tilde may need URL-encoding (`%7E`) in some API endpoints but not in `spaceKey` query parameters.

> Note: `/rest/api/space/~Username` may return 404 even when the space exists. Use CQL search or `/rest/api/space?limit=200` to verify.

### Rate Limiting (DC 9.x)

Confluence DC 9.x uses token-bucket rate limiting. When throttled, the API returns HTTP 429 with:

- `x-ratelimit-interval-seconds` -- refill interval
- `x-ratelimit-fillrate` -- tokens per interval
- `retry-after` -- seconds to wait
