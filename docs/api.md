# API

Default base URL: `http://localhost:5000`. Data endpoints require the JWT cookie or bearer token returned by auth.

## Capture

- `POST /api/capture` — store a CapturePackage; highlighted HTML queues atomic extraction.
- `GET /api/capture` — list source captures.
- `GET|PATCH|DELETE /api/capture/{id}` — read, edit metadata, or delete a capture and its atomics.
- `POST /api/capture/{id}/reextract` — delete derived atomics and queue extraction again.
- `GET /api/capture/{id}/markdown` — render that capture's atomics as Markdown.

Capture detail and listing expose two independently stored fields. Nodecast assigns both fields based on the authenticated entry point.

| Entry point | `saved_by` | `save_channel` |
| --- | --- | --- |
| Paired browser extension | `human` | `browser_extension` |
| Web session using the Capture API | `human` | `web_app` |
| General bearer client using the Capture API | `human` | `capture_api` |
| MCP note tool | `ai` | `mcp` |

Older records use `unknown` for fields that were unavailable when they were saved. The original source address, when supplied, stays in `source.url`. To add a channel, assign it at the authenticated entry point and reuse the capture workflow.

## MCP for ChatGPT

Nodecast serves OAuth-protected Streamable HTTP at `/mcp`. The available tools are `search_memory` and `get_note` with `nodecast:read`, and `save_note` with `nodecast:write`.

In Nodecast, open **Settings → Connect ChatGPT** or visit `/mcp/setup` for instance-specific setup instructions.

### Configure the Nodecast instance

- Deploy behind HTTPS and set `NODECAST_PUBLIC_ORIGIN=https://your-nodecast-host`, `COOKIE_SECURE=true`, and `NODECAST_MCP_OAUTH_ENABLED=true`. Keep the Nodecast backend on loopback behind the reverse proxy.
- Use an instance with a Nodecast Library member account. For the first Internet-facing test, use a test instance and sample data. The browser also needs to reach the Nodecast sign-in and consent pages.
- Make the following paths reachable on that hostname: `/mcp` and `/mcp/*`, `/.well-known/oauth-protected-resource` and `/.well-known/oauth-protected-resource/mcp`, `/.well-known/oauth-authorization-server`, and the ordinary Nodecast login page and its assets and auth endpoints. Do not select individual target accounts in proxy configuration.
- In ChatGPT add a custom MCP server using the HTTPS URL ending in `/mcp`. Select OAuth and Client ID Metadata Document (CIMD) if prompted. This build supports the stable ChatGPT client document `https://chatgpt.com/oauth/client.json` and its stable callback. No client secret or preview token is required.

### Verify with ChatGPT

1. Open a chat with the connection enabled and invoke a Nodecast tool. Sign in to Nodecast if prompted. In Personal mode approve your sole Library account. In Shared mode, choose from Library accounts already signed into the current Nodecast browser session. Use the normal Nodecast sign-in first to add other accounts to that session.
2. Ask ChatGPT to save a sample note. It should report `saved_by: ai` and `save_channel: mcp`. Ask it to read the note by ID in a new chat. After indexing, try a search.
3. For Shared mode, authorize as a second account using a separate ChatGPT connection or disconnect and reconnect. Reading the first Library's sample capture by its ID should fail, even if you supply that ID to ChatGPT. Switching active accounts on the Nodecast website does not move an existing grant to another Library.
4. Sign in as a Library member and open `/mcp/connections` to revoke ChatGPT access for that member. The old connection should require authorization again.

The existing Nodecast login authenticates the user. The OAuth flow binds short-lived access tokens and rotating refresh tokens to the selected member and exact HTTPS MCP resource. The installation administrator and moderator roles do not represent Libraries.

## Knowledge

- `GET /api/atomics?q=&type=&limit=50`
- `GET|DELETE /api/atomics/{id}`
- `GET /api/atomics/{id}/children`
- `POST /api/atomics/dedup`
- `GET /api/entities` and `GET /api/entity/{id}` — entity projections over atomics.
- `GET /api/facts?q=` — fact projections over `atomic(type=fact)`.
- `GET /search?q=` — local atomic search.
- `GET /api/library` — lightweight discovery summary.

## Personal recall

- `POST /api/memory/query` — retrieve a small, source-diverse evidence packet for a natural-language question. The response always contains `items`, `evidence`, `sources`, `synthesis_status` and `capabilities`; `answer` is present only when a configured Recall synthesis model returned cited sections.
- `GET /api/memory` — recent saved evidence.
- `GET /api/memory/{id}`, `/sources`, `/evidence` and `/graph` — progressively reveal a selected memory and its provenance.
- `POST /api/memory/{id}/feedback` and `POST /api/relations/{id}/feedback` — record usefulness and relation corrections.

## AI

- `POST /api/ai/chatgpt/start` creates a short-lived PKCE transaction and returns the
  official ChatGPT authorization URL.
- `GET /api/ai/chatgpt/callback` validates the OAuth callback and attaches encrypted
  ChatGPT-plan credentials to the Nodecast user represented by the one-time state.

ChatGPT plan inference is stateless: Responses API calls set `store:false` and contain
only Nodecast-selected evidence.

- `/api/ai/providers*` — provider CRUD, connection/model lookup.
- `/api/ai/assignments*` — models assigned to atomic extraction, Recall synthesis, entity extraction and aggregate creation.
- `POST /api/ai/process-unprocessed`
- `POST /api/ai/regenerate-all`
- `GET /api/ai/batch-status` — returns the active operation, running state,
  processed/error/skipped/total counts, remaining pending jobs and current source title.
- `GET /api/ai/relation-graph` — atomic nodes and atomic relations.

## Auth

Auth routes are under `/auth`; register/login return credentials usable by the browser extension and API clients.
