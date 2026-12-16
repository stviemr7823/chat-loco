# gemma_stub.py
import json, sys

for line in sys.stdin:
    req = json.loads(line)
    op = req.get("op")
    if op == "hello":
        out = {"protocol": 1, "name": "Stub"}
    elif op == "prepare":
        out = {"messages": [{"role": "user", "content": req["text"]}],
               "evidence": "stub evidence"}
    elif op in ("record_reply", "new_session"):
        out = {"ok": True}
    elif op == "close":
        print(json.dumps({"ok": True}), flush=True)
        break
    else:
        out = {"error": f"unknown op {op!r}"}
    print(json.dumps(out), flush=True)