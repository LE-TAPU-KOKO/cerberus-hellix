"""Send only phase names and measured work counts to the progress view."""

from time import perf_counter


class Stages:
    def __init__(self, notify=None):
        self.rows = []
        self.notify = notify or (lambda _: None)
        self.active = None

    def begin(self, key, count):
        self.active = {"key": key, "input": count}
        self.notify({"phase": key, "input": count})
        self.started = perf_counter()

    def end(self, count):
        row = {
            **self.active,
            "output": count,
            "ms": round((perf_counter() - self.started) * 1000, 3),
        }
        self.rows.append(row)
        self.notify({"stage": row})
        self.active = None
