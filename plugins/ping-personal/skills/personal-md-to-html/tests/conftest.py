"""Keep the Windows stdin handle valid while pytest captures output.

pytest's capture swaps file descriptor 0 with os.dup2, which closes the old
Win32 handle. When the process has no console, STD_INPUT_HANDLE still holds
the closed handle, so subprocess.run without stdin= fails with WinError 6.
"""
import os

import pytest


def _sync_stdin_handle():
    """Point STD_INPUT_HANDLE at the handle file descriptor 0 uses now."""
    if os.name != "nt":
        return
    import ctypes
    import msvcrt

    try:
        handle = msvcrt.get_osfhandle(0)
    except OSError:
        return  # fd 0 is closed; nothing valid to point at
    kernel32 = ctypes.windll.kernel32
    kernel32.SetStdHandle.argtypes = [ctypes.c_ulong, ctypes.c_void_p]
    kernel32.SetStdHandle(ctypes.c_ulong(-10).value, handle)  # -10 = STD_INPUT_HANDLE


_sync_stdin_handle()  # covers class-level setup, which runs before the fixture


@pytest.fixture(autouse=True)
def _valid_stdin_handle():
    _sync_stdin_handle()
    yield
