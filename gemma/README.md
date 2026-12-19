# Gemma integration

The Java `GemmaCli chat-loco` process owns each conversation turn, memory
exchange, and final reply. This Python package owns protocol validation, the
process lifetime, model callbacks, Qt threading, and its settings dialog.
`gui/chat_window.py` only selects the mode, submits a turn, and displays the
final result. Mini Gemma continues through `memory/`.

Build the Java runner from the companion Gemma adapter branch (PR #159) with
JDK 21 and its repository dependencies. In Chat Loco, choose **Memory → Full
Gemma Settings...** and enter the Java command, for example:

```text
java -cp /absolute/gemma/gemma-cli/target/classes:/absolute/gemma/gemma-cli/target/lib/* io.github.stviemr7823.gemma.cli.GemmaCli chat-loco --root /absolute/test-world --topic chatloco
```

This value is split as arguments, not run through a shell. Keep the classpath
wildcard as part of its single argument. The Java runner must keep stdout
exclusively for protocol 2 JSON lines; diagnostics go to stderr. The settings
dialog also accepts a working directory and response timeout.

Gemma may request several model calls per turn. Chat Loco uses the selected
local or API model and buffers intermediate model text. Only Gemma's
`turn_result` is shown as a reply. The process returns a report path for the
Log window. The Stop button stays disabled during a Gemma turn until Java and
Chat Loco have a defined cancellation contract. A model failure may be
handled by Java as a fallback reply; the report is the record of that turn.

The Log window and session log record each Full Gemma model request with the
same JSON payload handed to the HTTP client, including the Java system prompt
and memory evidence, and record each model result or error. Requests and
results have matching call numbers. Authorization headers are never logged.
The log may contain private user and memory text; share it selectively.

Protocol tests run without Qt:

```text
python -m unittest discover -s tests -p 'test_gemma*.py' -v
```
