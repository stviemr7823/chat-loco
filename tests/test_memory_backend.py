import sys
import unittest

from memory.memory_backend import ProcessBackend


STUB = """
import json, sys
for line in sys.stdin:
    request = json.loads(line)
    operation = request['op']
    if operation == 'hello':
        result = {'protocol': 1, 'name': 'Stub'}
    elif operation == 'prepare':
        result = {'messages': [{'role': 'user', 'content': request['text']}],
                  'evidence': 'found'}
    else:
        result = {'ok': True}
    print(json.dumps(result), flush=True)
    if operation == 'close':
        break
"""


class ProcessBackendTests(unittest.TestCase):
    def test_round_trip_and_idempotent_close(self):
        backend = ProcessBackend([sys.executable, '-u', '-c', STUB], response_timeout=2)
        self.assertEqual(backend.prepare('hello'),
                         ([{'role': 'user', 'content': 'hello'}], 'found'))
        backend.record_reply('hi')
        backend.new_session()
        backend.close()
        backend.close()
        self.assertIsNotNone(backend.proc.poll())

    def test_partial_line_does_not_block_forever(self):
        code = 'import sys, time; sys.stdout.write("{"); sys.stdout.flush(); time.sleep(10)'
        with self.assertRaisesRegex(RuntimeError, 'timeout'):
            ProcessBackend([sys.executable, '-u', '-c', code], response_timeout=.2)


if __name__ == '__main__':
    unittest.main()
