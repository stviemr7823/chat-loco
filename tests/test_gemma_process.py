import sys
import unittest

from gemma.process import GemmaProcess


FAKE = """
import json, sys
for line in sys.stdin:
    request = json.loads(line)
    if request['op'] == 'hello':
        response = {'op': 'hello', 'protocol': 2, 'name': 'Gemma'}
    elif request['op'] == 'turn':
        for i in (1, 2):
            print(json.dumps({'op': 'model_call', 'call_id': i,
                              'messages': [{'role': 'user', 'content': request['text']}]}),
                  flush=True)
            result = json.loads(sys.stdin.readline())
            assert result['op'] == 'model_result' and result['call_id'] == i
        response = {'op': 'turn_result', 'event_id': request['event_id'],
                    'reply': 'done', 'report': '/tmp/test-report'}
    else:
        response = {'op': 'ok'}
    print(json.dumps(response), flush=True)
    if request['op'] == 'close':
        break
"""


class GemmaProcessTests(unittest.TestCase):
    def test_two_model_calls_and_session_reset(self):
        bridge = GemmaProcess([sys.executable, "-u", "-c", FAKE], timeout=2)
        calls = []
        try:
            def model(messages):
                calls.append(messages)
                return "model answer"
            result = bridge.turn("cedar", model)
            self.assertEqual(result["reply"], "done")
            self.assertTrue(result["event_id"].startswith("turn_"))
            self.assertEqual(len(calls), 2)
            bridge.new_session(model)
        finally:
            bridge.close()
        self.assertIsNotNone(bridge.proc.poll())

    def test_v1_runner_explains_mismatch_and_exits(self):
        script = 'import sys; print("{\\"protocol\\": 1, \\"name\\": \\"Old\\"}", flush=True); sys.stdin.readline()'
        with self.assertRaisesRegex(RuntimeError, "protocol 1.*protocol 2"):
            GemmaProcess([sys.executable, "-u", "-c", script], timeout=2)


if __name__ == "__main__":
    unittest.main()
