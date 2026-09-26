import os
from rich.console import Console


def make_console() -> Console:
    """Return a Console sized to the current terminal width.

    Tries /dev/tty first (always the controlling terminal, unaffected by
    redirection or shell-set COLUMNS), then each stdio fd, then falls back
    to Rich's own detection.
    """
    try:
        with open("/dev/tty") as tty:
            width = os.get_terminal_size(tty.fileno()).columns
        return Console(width=width)
    except OSError:
        pass
    for fd in (1, 0, 2):
        try:
            width = os.get_terminal_size(fd).columns
            return Console(width=width)
        except OSError:
            pass
    return Console()  # non-TTY fallback
