"""Request bookkeeping exposed as read-only readiness evidence to the page."""
import time


class NetworkObservation:
    def __init__(self):
        self.pending = set()
        self.changed = time.perf_counter()

    def start(self, request):
        if request.resource_type in {'document', 'stylesheet', 'font', 'image', 'script', 'fetch', 'xhr'}:
            self.pending.add(request)
            self.changed = time.perf_counter()

    def finish(self, request):
        if request in self.pending:
            self.pending.remove(request)
            self.changed = time.perf_counter()

    def state(self):
        return {'pending':len(self.pending), 'quietForMs':round((time.perf_counter() - self.changed) * 1000)}
