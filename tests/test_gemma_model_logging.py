import json
import unittest
from unittest.mock import patch

from config import ChatConfig
from gemma.model_host import ModelHost


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def __iter__(self):
        return iter([b'data: {"choices":[{"delta":{"content":"Correct"}}]}\n',
                     b'data: [DONE]\n'])


class ModelLoggingTests(unittest.TestCase):
    def test_logs_exact_request_payload_and_reply(self):
        trace = []
        messages = [{"role": "system", "content": "Memory: Wednesday missed"},
                    {"role": "user", "content": "Did her schedule change?"}]
        sent = []

        def open_request(request, timeout):
            sent.append(json.loads(request.data))
            return FakeResponse()

        host = ModelHost("http://127.0.0.1:9931", ChatConfig(), "SmolLM", None,
                         lambda kind, value: trace.append((kind, value)))
        with patch("client.urllib.request.urlopen", side_effect=open_request):
            self.assertEqual(host(messages), "Correct")

        logged = json.loads(trace[0][1])
        self.assertEqual(logged["payload"], sent[0])
        self.assertEqual(logged["payload"]["messages"], messages)
        self.assertEqual(trace[0][0], "request #1")
        self.assertEqual(trace[1], ("result #1", "Correct"))


if __name__ == "__main__":
    unittest.main()
