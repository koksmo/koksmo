"""Consume events with manual acknowledgments and dead-letter invalid messages."""
import json
import logging
import sqlite3
import time
from app import broker, storage
from app.domain import ValidationError, validate_event

log = logging.getLogger('event-worker')

def handle_message(channel, method, properties, body, recorder=storage.record):
    try:
        event = validate_event(json.loads(body))
    except (ValidationError, ValueError, UnicodeError):
        log.warning('Invalid event rejected to dead-letter queue')
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        return
    try:
        created = recorder(event)
    except sqlite3.Error:
        log.exception('Storage temporarily unavailable; reconnecting for redelivery')
        # Closing the channel/connection returns the unacknowledged delivery to the queue.
        channel.stop_consuming()
        raise
    channel.basic_ack(delivery_tag=method.delivery_tag)
    log.info('%s %s', 'Processed' if created else 'Duplicate ignored', event['event_id'])

def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    while True:
        conn = None
        try:
            storage.init()
            conn = broker.connection()
            channel = conn.channel()
            broker.declare(channel)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=broker.QUEUE, on_message_callback=handle_message, auto_ack=False)
            log.info('Waiting for synthetic events')
            channel.start_consuming()
        except KeyboardInterrupt:
            break
        except Exception:
            log.exception('Worker stopped; retry in 3 seconds')
        finally:
            if conn and conn.is_open:
                conn.close()
        time.sleep(3)

if __name__ == '__main__':
    main()
