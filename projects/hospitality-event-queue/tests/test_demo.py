import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from app import domain, storage, api, worker

PAYLOAD = {'event_type': 'reservation.created', 'reference': 'DEMO-1001', 'source': 'demo-pms'}

class DemoTests(unittest.TestCase):
    def test_validation_and_envelope(self):
        event = domain.make_event(PAYLOAD)
        self.assertEqual(domain.validate_event(event), event)
        with self.assertRaises(domain.ValidationError):
            domain.make_event({**PAYLOAD, 'guest_name': 'not accepted'})
        with self.assertRaises(domain.ValidationError):
            domain.make_event({**PAYLOAD, 'event_type': 'invalid'})
        with self.assertRaises(domain.ValidationError):
            domain.make_event({**PAYLOAD, 'reference': 'invalid space'})
    def test_submit_confirmed(self):
        publisher = Mock()
        result = api.submit(PAYLOAD, publisher)
        self.assertEqual(result['status'], 'queued')
        self.assertEqual(publisher.call_args.args[0]['event_id'], result['event_id'])
    def test_submit_failure_not_accepted(self):
        with self.assertRaises(RuntimeError):
            api.submit(PAYLOAD, Mock(side_effect=RuntimeError('broker unavailable')))
    def test_receipt_idempotency(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory)/'receipts.db')
            storage.init(path)
            event = domain.make_event(PAYLOAD)
            self.assertTrue(storage.record(event, path))
            self.assertFalse(storage.record(event, path))
            self.assertEqual(len(storage.recent(path)), 1)
            self.assertEqual(storage.get(event['event_id'], path)['reference'], PAYLOAD['reference'])
    def test_worker_ack_after_store(self):
        channel = Mock(); recorder = Mock(return_value=True)
        worker.handle_message(channel, SimpleNamespace(delivery_tag=7), None, json.dumps(domain.make_event(PAYLOAD)).encode(), recorder)
        recorder.assert_called_once()
        channel.basic_ack.assert_called_once_with(delivery_tag=7)
        channel.basic_nack.assert_not_called()
    def test_invalid_message_dead_letter(self):
        channel=Mock(); recorder=Mock()
        worker.handle_message(channel, SimpleNamespace(delivery_tag=9), None, b'{not json}', recorder)
        channel.basic_nack.assert_called_once_with(delivery_tag=9, requeue=False)
        recorder.assert_not_called();channel.basic_ack.assert_not_called()
    def test_storage_failure_no_ack(self):
        channel=Mock(); recorder=Mock(side_effect=sqlite3.OperationalError('temporary disk error'))
        with self.assertRaises(sqlite3.OperationalError):
            worker.handle_message(channel, SimpleNamespace(delivery_tag=12), None, json.dumps(domain.make_event(PAYLOAD)).encode(), recorder)
        channel.stop_consuming.assert_called_once();channel.basic_ack.assert_not_called()

if __name__ == '__main__':
    unittest.main()
