"""Lets a click go before the work in the background. Plain Python, without QGIS.

Python runs one thread at a time. While a background task computes, each small step of a click, such as a row that is
read from a file, waits until the task lets go. On Windows that made a click of 5 ms take more than a second. So:

    @goes_first                   # on what a click calls, in the main thread
    def show_site(self, ...):

    give_way()                    # in the background, every few milliseconds of work
    for row in in_turns(rows):    # the same, for a long list
"""
import functools
import threading
import time

EVERY = 0.004     # seconds of work after which a task lets the window have a turn
MOST = 1.0        # seconds to wait for one click. A question to the user inside it must not stop the task

_who = threading.main_thread().ident     # the thread of the clicks
_busy = 0         # how deep the main thread is inside work that goes first
_click = 0        # counts such work
_last = 0.0       # when the task gave its last turn
_waited = 0       # the work that took too long to wait for


def goes_first(call):
    @functools.wraps(call)
    def inner(*args, **kwargs):
        global _busy, _click, _who
        if not _busy:
            _click += 1
            _who = threading.get_ident()
        _busy += 1
        try:
            return call(*args, **kwargs)
        finally:
            _busy -= 1
    return inner


def give_way():
    """Wait here while the main thread is busy with a click. In the main thread itself this does nothing."""
    global _waited, _last
    if threading.get_ident() == _who:
        return
    if not _busy or _waited == _click:
        if time.monotonic() - _last > EVERY:
            time.sleep(0.0002)
            _last = time.monotonic()
        return
    click, end = _click, time.monotonic() + MOST
    while _busy and _click == click:
        if time.monotonic() > end:
            _waited = click
            return
        time.sleep(0.002)


def in_turns(rows, every=100):
    for n, row in enumerate(rows):
        if not n % every:
            give_way()
        yield row


def empty(values):
    """Empty a big dictionary from a background task. Python drops one in one go, and nothing else runs meanwhile."""
    while values:
        give_way()
        for _ in range(min(500, len(values))):
            values.popitem()
