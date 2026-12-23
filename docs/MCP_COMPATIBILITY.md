# MCP and plugin compatibility

Checked on 2026-12-23 (UTC) against the public documents listed at the end. The column "Example" names rows of `tests/test_compat.py`, which uses the made-up server `tests/fakemcp.py` on this Mac. Run them with:

    build/runtime/bin/python3 -I tests/test_compat.py -v

Rows marked "connect" are in `tests/test_connect.py`, against the same server (`build/runtime/bin/python3 -I tests/test_connect.py`).

No real outside server, account or published plugin was used. "Read in the code" means there is no example. The model sees and calls a tool only after the owner allowed it; see PERMISSIONS.md.

## The short answer

DENBOX AI is a client for **tools**. It speaks the MCP versions that start with a greeting (`initialize`), 2024-11-05 to 2025-11-25, and since card M47 the part of the current version **2026-07-28** that tools need: requests without a greeting, their headers, and cancelling. This was tested against the made-up server only, not against a published one.

**Not supported:** signing in through a browser (OAuth), and everything in MCP that is not a tool: resources, prompts, tasks, extensions, change messages, and servers that ask for more information during a call.

## Protocol versions and negotiation

| Version | Status in the specification | DENBOX AI today | Example |
| - | - | - | - |
| 2026-07-28 | Current. No greeting or session; version and abilities are in every request | Supported for tools, tested only against the made-up server | V5, H2, connect |
| 2025-11-25 | Earlier | Accepted when a server answers with it. Its additions (tasks, sign-in changes, reconnecting to a stream) are not used | V2, V3 |
| 2025-06-18 | Earlier | This is the version DENBOX AI asks for | V1, H1 |
| 2025-03-26, 2024-11-05 | Earlier | Accepted when a server answers with them; only the version check, no example server | V2 |
| Anything else | | Refused, with the versions the server named | V4, V6 |

| Negotiation | DENBOX AI today | Example |
| - | - | - |
| `initialize`, then `notifications/initialized` | Yes, always first, so that nothing changes for existing servers. Asks for 2025-06-18 and not for 2025-11-25, because a server of that version may end a stream early and expect the client to come back | V1, V3 |
| `MCP-Protocol-Version` header after the greeting | Yes, for web addresses | H1 (the version kept) |
| `server/discover`, `_meta` in every request | Yes, when a server answers the greeting with an error. The specification recommends asking a program with `server/discover` first; DENBOX AI does it the other way round. A server of 2026-07-28 that gives no answer at all to the greeting is not recognized | V5, H2, connect |
| `Mcp-Method`, `Mcp-Name` and `Mcp-Param-…` headers | Yes, for 2026-07-28. A tool with a wrong `x-mcp-header` rule is left out | connect |

## Transports

| Transport | Status in the specification | DENBOX AI today | Example |
| - | - | - | - |
| stdio | Current | Yes. The program runs in a sandbox, without internet unless allowed. At the end its input is closed; half a second later it gets SIGTERM, and half a second after that it is ended by force with everything it started, also helpers that left its process group | T1, T2 |
| Streamable HTTP, POST with a JSON or event-stream answer | Current | Yes. https only, or http on this Mac. Redirects are refused | H1, H5 |
| Streamable HTTP sessions (`Mcp-Session-Id`) | Removed in 2026-07-28 | Sent back while connected, and closed with DELETE. When the server forgets it, the call fails with that reason and the next one opens a new connection | H1, connect |
| Streamable HTTP, GET stream and `Last-Event-ID` | Removed in 2026-07-28 | No. A server that ends the stream before its answer gives an error | read in the code |
| HTTP+SSE of 2024-11-05 | Deprecated | No. The address is refused by the server's own error | H3 |
| WebSocket (`ws`) | Not in the specification; Claude Code accepts it | No | H4 |

## What travels over a connection

| Part | DENBOX AI today | Example |
| - | - | - |
| `tools/list`, in pages | Yes, up to 20 pages and 300 tools. Names up to 128 characters (was 100). A tool with an unusual name or over 60,000 characters is left out, and named on the Tools page | T1, connect |
| `tools/call` | Yes, at most 180 seconds | T1 |
| Results | Text and text files inside a result. Pictures, sound and links to resources are named and left out. `structuredContent` is used only when there is no other content; it is not checked against `outputSchema` | T3 |
| Errors of a tool (`isError`) | Passed on as an error | T4 |
| Cancelling, also after too long a wait | Programs and web servers with a greeting get `notifications/cancelled`; for a web server of 2026-07-28 the closed answer is the message. Then the program is ended or the web connection closed. While a web address is still being reached, Stop can take up to 15 seconds | connect |
| Resources, prompts, completions, tasks, extensions | No | read in the code |
| Requests from the server: sampling, elicitation, roots | Answered with "not supported" (-32601); `ping` is answered. `input_required` results end the call with a message | T2, connect |
| Changed tools | Found at the next connection; a changed tool stays off until the owner looks at it. `list_changed` messages are not used | `tests/test_extend.py` |

## Authorization

| Part | DENBOX AI today | Example |
| - | - | - |
| Program: password in its environment | Yes, kept in the Keychain | `tests/test_extend.py` |
| Web address: fixed access token, sent as `Authorization: Bearer` | Yes, kept in the Keychain | H1 |
| Token missing, wrong or withdrawn | Refused with 401 and a message that it may have expired or been withdrawn; nothing is tried again | A1, A2, connect |
| Sign-in through a browser (OAuth 2.1, resource metadata, PKCE, `resource`, `iss`, refresh, more rights after 403) | No. The specification makes authorization optional, but many public servers need it | A1 |
| Other header names, such as `X-Key` | From a plugin: yes, with one password at most. A connection added by hand always sends `Authorization: Bearer` | J2, connect |
| A password belongs to one connection | It is sent only to the program or address it was entered for. If the list of connections says another one, for example after restoring an older backup, it has to be entered again | connect |
| No traces | Passwords are removed from tool descriptions, results, errors and the last words of a program, also written as Base64 or in a web address, before anything is cut, shown, saved or given to the model. What a program writes into its own folder (`tooldata`) is not checked | connect |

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
| `headers` | Sent as written, with one password at most | J2 |
| `headersHelper`, `oauth` | Not used and not named | read in the code |
| `${NAME}` in `env` | Asked for as a password | J1 |
| `${NAME}` in `args` | Not asked for. It becomes empty unless the same name is in `env` | read in the code |
| `${NAME:-default}` | Not understood; stays as text | J3 |
| `${CLAUDE_PLUGIN_ROOT}` | Yes, in `command`, `args` and `env` | J1; run in `tests/test_extend.py` |
| `${CLAUDE_PLUGIN_DATA}`, `${CLAUDE_PROJECT_DIR}`, `${user_config.…}` | Not supported. In `env` the first two are asked for as passwords | read in the code |
| Servers listed without the outer `mcpServers` | Accepted | J4 |

## Open points

**Connections, after M47**
1. Sign-in through a browser (OAuth 2.1).
2. Ask for 2025-11-25, after adding reconnection to an ended stream.
3. Try 2026-07-28 against published servers; resources, prompts and `input_required`.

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
- Discovery and cancelling: https://modelcontextprotocol.io/specification/2026-07-28/server/discover, https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/cancellation and https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/cancellation
- Streamable HTTP: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http
- Authorization: https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization
- Tools: https://modelcontextprotocol.io/specification/2026-07-28/server/tools
- Plugin manifest and layout: https://code.claude.com/docs/en/plugins-reference
- Skills: https://code.claude.com/docs/en/skills (the last part of this page was not read)
- `.mcp.json`: https://code.claude.com/docs/en/mcp (the last part of this page was only skimmed)
