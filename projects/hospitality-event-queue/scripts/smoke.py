"""Run after docker compose up -d --build; exercises real broker and worker."""
import json, time, urllib.request, urllib.error
base = 'http://127.0.0.1:8080'
for _ in range(40):
    try:
        urllib.request.urlopen(base+'/health', timeout=2).close(); break
    except (OSError, urllib.error.URLError): time.sleep(2)
else: raise SystemExit('API did not start')
req = urllib.request.Request(base+'/events', data=json.dumps({'event_type':'reservation.created','reference':'DEMO-SMOKE','source':'ci'}).encode(),headers={'Content-Type':'application/json'},method='POST')
with urllib.request.urlopen(req,timeout=10) as response:
    assert response.status == 202
    result = json.load(response)
for _ in range(30):
    try:
        with urllib.request.urlopen(base+result['status_url'], timeout=3) as response:
            receipt = json.load(response)
            assert receipt['reference'] == 'DEMO-SMOKE'
            assert receipt['event_id'] == result['event_id']
            print('PASS: publisher → RabbitMQ → worker → SQLite receipt'); break
    except urllib.error.HTTPError as error:
        if error.code != 404: raise
        time.sleep(1)
else: raise SystemExit('Event was not processed')
