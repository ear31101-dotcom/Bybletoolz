from rich.console import Console


def make_console() -> Console:
    """Return a Console that reads terminal width fresh on every render.

    force_terminal=True tells Rich to treat stdout as a real TTY so it
    calls os.get_terminal_size() on its own rather than falling back to
    the stale COLUMNS env var. No explicit width is passed so Rich's
    width property re-queries the fd on each access.
    """
    return Console(force_terminal=True)
