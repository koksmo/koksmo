"""RabbitMQ transport. Lazy dependency import keeps domain tests broker-free."""
import json
import os

QUEUE = 'hospitality.events'
DEAD_QUEUE = 'hospitality.events.dead'
DEAD_EXCHANGE = 'hospitality.dead'

def connection():
    import pika
    params = pika.URLParameters(os.getenv('AMQP_URL', 'amqp://demo_user:demo_password@rabbitmq:5672/%2F'))
    params.heartbeat = 30
    params.blocked_connection_timeout = 5
    params.socket_timeout = 5
    params.connection_attempts = 1
    return pika.BlockingConnection(params)

def declare(channel):
    channel.exchange_declare(exchange=DEAD_EXCHANGE, exchange_type='direct', durable=True)
    channel.queue_declare(queue=DEAD_QUEUE, durable=True)
    channel.queue_bind(queue=DEAD_QUEUE, exchange=DEAD_EXCHANGE, routing_key=DEAD_QUEUE)
    channel.queue_declare(queue=QUEUE, durable=True, arguments={
        'x-dead-letter-exchange': DEAD_EXCHANGE, 'x-dead-letter-routing-key': DEAD_QUEUE})

def publish(event):
    import pika
    conn = connection()
    try:
        channel = conn.channel()
        declare(channel)
        channel.confirm_delivery()
        channel.basic_publish(exchange='', routing_key=QUEUE,
            body=json.dumps(event, separators=(',', ':')).encode(), mandatory=True,
            properties=pika.BasicProperties(content_type='application/json', delivery_mode=2, message_id=event['event_id']))
    finally:
        if conn.is_open:
            conn.close()
