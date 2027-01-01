"""Runs inside QGIS: crashes it in a chosen way, to see that the debugger of run_windows.ps1 catches it. For nothing else.

T_CRASH = heap (memory written past its end), late (the same, and QGIS goes on), nowhere (memory that isn't there), empty (no crash)."""
import ctypes
import os
import time

from qgis.PyQt.QtWidgets import QApplication

OUT, how = os.environ["T_OUT"], os.environ.get("T_CRASH", "")
end = time.time() + 15
while time.time() < end:                      # the debugger needs a moment to come
    QApplication.processEvents()
    time.sleep(.01)
if how in ("heap", "late"):
    heap = ctypes.windll.kernel32
    heap.GetProcessHeap.restype = heap.HeapAlloc.restype = ctypes.c_void_p
    heap.HeapAlloc.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_size_t]
    heap.HeapFree.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    home = heap.GetProcessHeap()
    spots = [heap.HeapAlloc(home, 0, 4000) for _ in range(20)]
    ctypes.memset(spots[5], 0x41, 4000 + 64)
    for spot in spots if how == "heap" else []:
        heap.HeapFree(home, 0, spot)
elif how == "nowhere":
    ctypes.windll.kernel32.CreateThread(None, 0, ctypes.c_void_p(16), None, 0, None)      # Python catches it in its own thread
end = time.time() + 10
while time.time() < end:
    QApplication.processEvents()
    time.sleep(.01)
with open(OUT + "/log.txt", "a", encoding="utf-8") as f:
    f.write("PASS still here\nEND\n")
QApplication.instance().quit()
