# Full Gemma bridge

Full Gemma uses a local Java process. Gemma owns the turn, memory exchanges,
and the final reply. Chat Loco supplies each model call with the currently
selected local or API model. Intermediate model text stays out of the chat
display because it may contain a memory packet or another internal step.

Build Gemma and its dependencies first. Start this checkout with
`python main.py`, then choose **Memory → Full Gemma Settings...** and enter
an argv command such as:

```text
java -cp /path/to/gemma/gemma-cli/target/classes:/path/to/gemma/gemma-cli/target/lib/* io.github.stviemr7823.gemma.cli.GemmaCli chat-loco --root /path/to/gemma-world --topic chatloco
```

The classpath wildcard must remain in the value as a single argument; Chat Loco
uses `shlex.split`, not a shell. The runner writes protocol JSON to stdout,
and diagnostics to stderr. The settings dialog also accepts an optional working
directory and response timeout. The source repository's Java build requires JDK 21.

Protocol 2 is newline-delimited JSON. `hello` returns capabilities. A
`turn` supplies `event_id` and `text`; Gemma may send one or more
`model_call` packets, each answered with `model_result` and the same
`call_id`. It eventually returns `turn_result` with a final reply and
report path. `new_session` preserves durable memory while starting a fresh
conversation. `close` finishes review and closes the store. The Python
bridge keeps one process on one Qt worker thread.

The caller assigns a stable event ID before a turn. If an answer is lost,
retrying the same event ID can return Gemma's preserved reply; assigning a new
ID would make a new turn. Chat Loco currently generates an ID for each send
and does not yet offer a UI retry of an interrupted send.
