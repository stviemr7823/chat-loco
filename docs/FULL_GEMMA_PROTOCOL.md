# Full Gemma connection (protocol v1)

ChatLoco starts one long-running subprocess on its memory worker thread. The
command and optional working directory are set in **Memory → Full Gemma
Settings**. The process keeps its memory/session state until the backend is
switched off or ChatLoco exits. ChatLoco owns the model call, including local
or API model selection, streaming, and stop handling. Gemma supplies a prompt
and accepts completed assistant replies.

Each request is one UTF-8 JSON object followed by `\n` on standard input.
Each reply is one UTF-8 JSON object followed by `\n` on standard output.
Write diagnostics to standard error; any other standard-output text corrupts
the protocol. Replies must arrive within the configured timeout. The process
must flush each reply.

| Request | Successful reply | Effect |
| --- | --- | --- |
| `{"op":"hello"}` | `{"protocol":1,"name":"Gemma"}` | Handshake |
| `{"op":"prepare","text":"..."}` | `{"messages":[{"role":"system","content":"..."},{"role":"user","content":"..."}],"evidence":"..."}` | Retrieve evidence and prepare messages for ChatLoco's model |
| `{"op":"record_reply","text":"..."}` | `{"ok":true}` | Store a completed assistant response |
| `{"op":"new_session"}` | `{"ok":true}` | Clear short conversation context while retaining durable memory |
| `{"op":"close"}` | `{"ok":true}` | Flush and exit |

Any operation may reply `{"error":"explanation"}`. `prepare` must return
OpenAI-compatible `role`/`content` messages and plain evidence text; ChatLoco
shows the evidence in its Log window. The user text passed to `prepare` is
already displayed in ChatLoco. The adapter should preserve the user turn
exactly once, after retrieval, and `record_reply` should store the assistant
turn exactly once. Interrupted or failed model responses are not sent to
`record_reply`. Repeated `close` is harmless from ChatLoco's side.

This document defines the transport expected by `ProcessBackend`; it does
not claim that a Java Gemma executable currently implements these operations.
