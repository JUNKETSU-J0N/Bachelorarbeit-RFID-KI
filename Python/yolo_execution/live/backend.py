import json
from urllib.request import Request, urlopen

def context(state):
    return (state['instanceId'], state['measurementSession'], state['mode'], state['configuration']['rows'], state['configuration']['columns'])

def changed(current, desired):
    if current is None or desired is None:
        return current != desired
    return (current.get('colourId') != desired.get('colourId') or current.get('source') != 'ki'
            or current.get('confidence') is None or abs(current['confidence']-desired['confidence']) >= .05)

class Backend:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')

    def request(self, path, body=None):
        data = None if body is None else json.dumps(body).encode('utf-8')
        request = Request(self.base_url+path, data=data, method='GET' if body is None else 'PUT', headers={'Content-Type':'application/json'})
        with urlopen(request, timeout=2) as response:
            return json.load(response)

    def state(self):
        return self.request('/api/shelf')

    def publish(self, captured_context, items, stopped=lambda:False):
        state = self.state()
        if context(state) != captured_context or state['mode'] != 'ki':
            return False
        for slot,item in items.items():
            if stopped():
                return False
            state = self.state()
            if context(state) != captured_context:
                return False
            if slot in state['manualSlots']:
                continue
            if changed(state['items'].get(str(slot)), item):
                self.request(f'/api/shelf/slots/{slot}', {'mode':'ki', 'measurementSession':captured_context[1], 'item':item})
        return True
