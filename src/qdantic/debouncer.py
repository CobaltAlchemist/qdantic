from PySide6.QtCore import QObject, QTimer, Signal, Slot


class ValueChangeDebouncer(QObject):
    triggered = Signal()

    def __init__(
        self,
        debounce_ms: int = 0,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        if debounce_ms < 0:
            raise ValueError("debounce_ms must be greater than or equal to zero.")

        self._debounce_ms = int(debounce_ms)
        self._pending = False
        self._hold_depth = 0

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.flush)

    @property
    def debounce_ms(self) -> int:
        return self._debounce_ms

    @property
    def is_held(self) -> bool:
        return self._hold_depth > 0

    @Slot()
    def trigger(self) -> None:
        self._pending = True
        if self.is_held:
            self._timer.stop()
            return
        if self._debounce_ms > 0:
            self._timer.start(self._debounce_ms)
            return
        self.flush()

    @Slot()
    def hold(self) -> None:
        self._hold_depth += 1
        self._timer.stop()

    @Slot()
    def release(self) -> None:
        if self._hold_depth == 0:
            return
        self._hold_depth -= 1
        if not self.is_held and self._pending:
            self.trigger()

    @Slot()
    def flush(self) -> None:
        if self.is_held or not self._pending:
            return
        self._timer.stop()
        self._pending = False
        self.triggered.emit()
