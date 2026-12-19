import sys
import unittest

from memory.gemma_backend import GemmaBackend


FAKE = """
import json, sys
for line in sys.stdin:
    request = json.loads(line)
    op = request['op']
    if op == 'hello':
        answer = {'op': 'hello', 'protocol': 2, 'name': 'Gemma'}
    elif op == 'turn':
        for i in (1, 2):
            print(json.dumps({'op': 'model_call', 'call_id': i,
                              'messages': [{'role': 'user', 'content': request['text']}]}),
                  flush=True)
            result = json.loads(sys.stdin.readline())
            assert result['op'] == 'model_result' and result['call_id'] == i
        answer = {'op': 'turn_result', 'event_id': request['event_id'],
                  'reply': 'done', 'report': '/tmp/report'}
    else:
        answer = {'op': 'ok'}
    print(json.dumps(answer), flush=True)
    if op == 'close':
        break
"""


class GemmaBackendTests(unittest.TestCase):
    def test_multiple_model_calls_and_session(self):
        backend = GemmaBackend([sys.executable, "-u", "-c", FAKE], timeout=2)
        try:
            seen = []
            def model(messages):
                seen.append(messages)
                return "answer"
            result = backend.turn("hello", model, event_id="turn_test")
            self.assertEqual((result["event_id"], result["reply"]), ("turn_test", "done"))
            self.assertEqual(len(seen), 2)
            backend.new_session(model)
        finally:
            backend.close()
        self.assertIsNotNone(backend.proc.poll())

    def test_old_protocol_fails_with_actionable_message(self):
        old = 'import sys; print("{\\"protocol\\": 1, \\"name\\": \\"Stub\\"}", flush=True); sys.stdin.readline()'
        with self.assertRaisesRegex(RuntimeError, "protocol 1.*protocol 2"):
            GemmaBackend([sys.executable, "-u", "-c", old], timeout=2)


if __name__ == "__main__":
    unittest.main()
