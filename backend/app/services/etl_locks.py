from collections.abc import Iterator
from contextlib import contextmanager
import threading

MINSA_SYNC_LOCK = threading.Lock()
WEATHER_SYNC_LOCK = threading.Lock()


@contextmanager
def try_acquire_lock(lock: threading.Lock) -> Iterator[bool]:
    """
    Intenta adquirir un bloqueo de ejecución de forma no bloqueante para evitar
    sincronizaciones ETL concurrentes. Libera el bloqueo únicamente si fue adquirido.
    """
    acquired = lock.acquire(blocking=False)
    try:
        yield acquired
    finally:
        if acquired:
            lock.release()
