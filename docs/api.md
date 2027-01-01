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

## MCP preview

The opt-in `POST /mcp` endpoint serves stateless Streamable HTTP JSON to clients that can send a custom bearer header. It offers `search_memory` (local Recall) `save_note` (an AI-authored capture that follows the normal indexing pipeline), and `get_note` (an immediate read by capture ID).

1. On a separate Nodecast test instance, create a Library member and obtain its user ID.
2. Set `NODECAST_MCP_PREVIEW_MEMBER_ID` and `NODECAST_MCP_PREVIEW_TOKEN` in the instance environment. Generate a dedicated token with `python -c 'import secrets; print(secrets.token_urlsafe(32))'`. Both settings are required. The token grants read and write access to that member's Library.
3. For remote testing, set `NODECAST_PUBLIC_ORIGIN` to the HTTPS origin and reverse-proxy the exact `/mcp` path to the loopback Nodecast instance. Leave other Nodecast routes private. Supply `Authorization: Bearer <token>` in the client. If the client sends an Origin header, it must match the configured origin.
4. Initialize with protocol version `2025-11-25`, then list the tools. Save a synthetic note, read it back with `get_note` from a new client connection, and check for `ai` / `mcp`. Create a new capture with the paired extension and check for `human` / `browser_extension`. Once indexing completes, search with `search_memory`. Check that requests without the token get HTTP 401.

This preview supports one dedicated Library member per instance. It requires a client with configurable bearer headers. OAuth-based connection flows are outside the preview.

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
