"""Shared, transport-independent validation for synthetic hotel events."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

EVENT_TYPES = {'reservation.created', 'reservation.updated', 'guest.checked_in', 'guest.checked_out'}

class ValidationError(ValueError):
    pass

def validate_payload(data):
    if not isinstance(data, dict):
        raise ValidationError('Expected a JSON object.')
    if set(data) - {'event_type', 'reference', 'source'}:
        raise ValidationError('Only event_type, reference and source are accepted.')
    kind, reference, source = data.get('event_type'), data.get('reference'), data.get('source', 'demo-pms')
    if not isinstance(kind, str) or kind not in EVENT_TYPES:
        raise ValidationError('Unsupported event_type.')
    for field, value in [('reference', reference), ('source', source)]:
        if not isinstance(value, str) or not 1 <= len(value) <= 80 or not all(c.isascii() and (c.isalnum() or c in '-_') for c in value):
            raise ValidationError(f'{field} must be an identifier of 1–80 ASCII letters, numbers, hyphens or underscores.')
    return {'event_type': kind, 'reference': reference, 'source': source}

def make_event(data):
    return {**validate_payload(data), 'event_id': str(uuid4()), 'received_at': datetime.now(timezone.utc).isoformat()}

def validate_event(event):
    if not isinstance(event, dict) or set(event) != {'event_type', 'reference', 'source', 'event_id', 'received_at'}:
        raise ValidationError('Invalid event envelope.')
    payload = validate_payload({k: event[k] for k in ('event_type','reference','source')})
    try:
        event_id = str(UUID(event['event_id']))
        received = datetime.fromisoformat(event['received_at'])
        if received.tzinfo is None:
            raise ValueError('missing timezone')
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValidationError('Invalid event metadata.') from exc
    return {**payload, 'event_id': event_id, 'received_at': received.astimezone(timezone.utc).isoformat()}
