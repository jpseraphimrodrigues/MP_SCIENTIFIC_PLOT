class History:
    """Undo/redo over serialized snapshots of the declarative project (never the data)."""

    def __init__(self, state: str, limit: int = 200):
        self._past = [state]
        self._future: list[str] = []
        self._limit = limit

    @property
    def current(self) -> str:
        return self._past[-1]

    def push(self, state: str) -> None:
        if state != self.current:
            self._past.append(state)
            del self._past[: -self._limit]
            self._future.clear()

    def undo(self) -> str | None:
        if len(self._past) < 2:
            return None
        self._future.append(self._past.pop())
        return self.current

    def redo(self) -> str | None:
        if not self._future:
            return None
        self._past.append(self._future.pop())
        return self.current
