# MCP and plugin compatibility

Checked on 2026-12-23 (UTC) against the public documents listed at the end. The column "Example" names rows of `tests/test_compat.py`, which uses the made-up server `tests/fakemcp.py` on this Mac. Run them with:

    build/runtime/bin/python3 -I tests/test_compat.py -v

No real outside server, account or published plugin was used. "Read in the code" means there is no example. The model sees and calls a tool only after the owner allowed it; see PERMISSIONS.md.

## The short answer

DENBOX AI is a client for **tools** in the MCP versions that start with a greeting (`initialize`), 2024-11-05 to 2025-11-25. The current version, **2026-07-28**, removed the greeting. A server that speaks only that version is refused with a clear message; a server that speaks both kinds is expected to work, because it still answers the greeting.

## Protocol versions and negotiation

| Version | Status in the specification | DENBOX AI today | Example |
| - | - | - | - |
| 2026-07-28 | Current. No greeting or session; version and abilities are in every request | Not supported; refused by name | V5, H2 |
| 2025-11-25 | Earlier | Accepted when a server answers with it (new in this check). Its additions (tasks, sign-in changes, reconnecting to a stream) are not used | V2, V3 |
| 2025-06-18 | Earlier | This is the version DENBOX AI asks for | V1, H1 |
| 2025-03-26, 2024-11-05 | Earlier | Accepted when a server answers with them; only the version check, no example server | V2 |
| Anything else | | Refused | V4 |

| Negotiation | DENBOX AI today | Example |
| - | - | - |
| `initialize`, then `notifications/initialized` | Yes. Asks for 2025-06-18, although the specification advises asking for the newest version a client knows | V1, V3 |
| `MCP-Protocol-Version` header after the greeting | Yes, for web addresses | H1 (the version kept) |
| `server/discover`, `_meta` in every request, retry after `UnsupportedProtocolVersionError` | No. The error is only recognized to explain the refusal | V5, H2 |
| `Mcp-Method`, `Mcp-Name` and `Mcp-Param-…` headers | No | read in the code |

## Transports

| Transport | Status in the specification | DENBOX AI today | Example |
| - | - | - | - |
| stdio | Current | Yes. The program runs in a sandbox, without internet unless allowed. At the end its input is closed and after half a second it is stopped by force (no SIGTERM first) | T1, T2 |
| Streamable HTTP, POST with a JSON or event-stream answer | Current | Yes. https only, or http on this Mac. Redirects are refused | H1, H5 |
| Streamable HTTP sessions (`Mcp-Session-Id`) | Removed in 2026-07-28 | Sent back while connected. Not closed with DELETE, and not started again after the server forgets it | H1 |
| Streamable HTTP, GET stream and `Last-Event-ID` | Removed in 2026-07-28 | No. A server that ends the stream before its answer gives an error | read in the code |
| HTTP+SSE of 2024-11-05 | Deprecated | No. The address is refused by the server's own error | H3 |
| WebSocket (`ws`) | Not in the specification; Claude Code accepts it | No | H4 |

## What travels over a connection

| Part | DENBOX AI today | Example |
| - | - | - |
| `tools/list`, in pages | Yes, up to 20 pages and 300 tools. Names up to 128 characters (was 100). A tool with an unusual name or over 60,000 characters is left out without a message | T1 |
| `tools/call` | Yes, at most 180 seconds | T1 |
| Results | Text and text files inside a result. Pictures, sound and links to resources are named and left out. `structuredContent` is used only when there is no other content; it is not checked against `outputSchema` | T3 |
| Errors of a tool (`isError`) | Passed on as an error | T4 |
| Cancelling | The program is stopped, or the web connection closed. `notifications/cancelled` is not sent | read in the code; the stop itself is in `tests/test_extend.py` |
| Resources, prompts, completions, tasks, extensions | No | read in the code |
| Requests from the server: sampling, elicitation, roots | Answered with "not supported" (-32601); `ping` is answered. `input_required` results are not understood | T2 |
| Changed tools | Found at the next connection; a changed tool stays off until the owner looks at it. `list_changed` messages are not used | `tests/test_extend.py` |

## Authorization

| Part | DENBOX AI today | Example |
| - | - | - |
| Program: password in its environment | Yes, kept in the Keychain | `tests/test_extend.py` |
| Web address: fixed access token, sent as `Authorization: Bearer` | Yes, kept in the Keychain | H1 |
| Token missing, wrong or withdrawn | Refused with 401 and a message; nothing is tried again | A1, A2 |
| Sign-in through a browser (OAuth 2.1, resource metadata, PKCE, `resource`, `iss`, refresh, more rights after 403) | No. The specification makes authorization optional, but many public servers need it | A1 |
| Other header names, such as `X-Key` | No. The value is asked for as one access token and sent as Bearer | J2 |

## Plugins

`.claude-plugin/plugin.json` and `denbox-plugin.json` are read in the same way; when both exist, the first is used. `denbox-plugin.json` is DENBOX AI's own name and is not part of the Claude layout.

| Part of the Claude layout | DENBOX AI today | Example |
| - | - | - |
| `plugin.json`: `name`, `version`, `description` | Read | P1, P2 |
| No `plugin.json` (optional for Claude Code) | Refused: "not a plugin" | P3 |
| `plugin.json`: `mcpServers`, `skills`, `commands`, `userConfig`, `channels`, `dependencies` | Not used; named before the plugin is added (new in this check) | P4 |
| `hooks`, `agents`, `.lsp.json`, `output-styles`, `workflows`, `themes`, `monitors`, `bin` | Not used, never run; named before the plugin is added (hooks, agents and language servers were already) | P4, P5 |
| Other `plugin.json` fields (`author`, `license`, `engines`, `network`, …) | Not used and not named | read in the code |
| `skills/<name>/SKILL.md` | Read | S1 |
| One `SKILL.md` at the top of the plugin | Not found | S3 |
| `commands/*.md` | Become prompts. `$ARGUMENTS` is removed; `$1` and named arguments stay as text | S5 |
| Marketplaces, updates, going back to an earlier version | No. Remove the plugin and add the new folder | read in the code |

### SKILL.md

| Part | DENBOX AI today | Example |
| - | - | - |
| `name`, `description` | Read from simple lines. Without a name the folder name is used. The description is cut at 400 characters | S1, S2 |
| Instructions | Given to the model as text, cut at 12,000 characters without a message | S4 |
| `allowed-tools` | Not used: a skill never gives permissions | S4 |
| `disable-model-invocation` | **Not respected**: the model may choose the skill | read in the code |
| `` !`command` ``, `$ARGUMENTS`, `${CLAUDE_SKILL_DIR}` | Stay as text; nothing is run | S4 |
| Files next to `SKILL.md` | Copied with the plugin, but there is no way for the model to open them | read in the code |

### .mcp.json

| Part | DENBOX AI today | Example |
| - | - | - |
| `command`, `args`, `env` | Read. The owner must connect and allow each tool; nothing starts by itself | J1 |
| `url` | Read; `type` is not looked at, so `sse` and `ws` entries fail later, when connecting or adding | J2, H3, H4 |
| `headers` | Any header becomes one access token (see Authorization) | J2 |
| `headersHelper`, `oauth` | Not used and not named | read in the code |
| `${NAME}` in `env` | Asked for as a password | J1 |
| `${NAME}` in `args` | Not asked for. It becomes empty unless the same name is in `env` | read in the code |
| `${NAME:-default}` | Not understood; stays as text | J3 |
| `${CLAUDE_PLUGIN_ROOT}` | Yes, in `command`, `args` and `env` | J1; run in `tests/test_extend.py` |
| `${CLAUDE_PLUGIN_DATA}`, `${CLAUDE_PROJECT_DIR}`, `${user_config.…}` | Not supported. In `env` the first two are asked for as passwords | read in the code |
| Servers listed without the outer `mcpServers` | Accepted | J4 |

## Open points

**M47, connections**
1. Support 2026-07-28 beside the older versions: `server/discover` first for programs, a modern request first for web addresses, then the greeting. `tests/fakemcp.py` has the mode `modern`, which refuses the greeting and answers requests that carry the version.
2. Ask for the newest greeting version (2025-11-25), after adding reconnection to an ended stream.
3. Send `notifications/cancelled` to programs of the older versions and to modern ones; keep closing the stream for web addresses.
4. Start a new session after a 404 and close it with DELETE (older versions).
5. Tokens: send a header under its own name; say when a token was withdrawn; decide about sign-in through a browser.
6. Name tools that are left out.

**M48, import**
1. Respect `disable-model-invocation`.
2. Read or refuse by name: `mcpServers`, `skills` and `commands` in `plugin.json`, a missing manifest, a single `SKILL.md`, `type`, `headersHelper`, `oauth`.
3. Variables: defaults, names in `args`, `${CLAUDE_PLUGIN_DATA}`, `userConfig`.
4. Say when a skill or description is cut; decide whether files next to `SKILL.md` may be read.

**M49, versions**
1. Replace a plugin with a newer copy, keep the earlier one and go back to it, without bringing back removed permissions.
2. Read `engines` and `dependencies`, at least to warn.

## Sources

All read on 2026-12-23 (UTC). The specification pages carry their version in the address; the Claude Code pages have no version and can change.

- Versions: https://modelcontextprotocol.io/specification/versioning and https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning
- Changes: https://modelcontextprotocol.io/specification/2026-07-28/changelog and https://modelcontextprotocol.io/specification/2025-11-25/changelog
- Greeting of the older versions: https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle
- stdio: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio
- Streamable HTTP: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http
- Authorization: https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization
- Tools: https://modelcontextprotocol.io/specification/2026-07-28/server/tools
- Plugin manifest and layout: https://code.claude.com/docs/en/plugins-reference
- Skills: https://code.claude.com/docs/en/skills (the last part of this page was not read)
- `.mcp.json`: https://code.claude.com/docs/en/mcp (the last part of this page was only skimmed)
