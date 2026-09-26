import os
import shutil
from rich.console import Console


def make_console() -> Console:
    """Return a Console sized to the current terminal width."""
    width = shutil.get_terminal_size().columns
    return Console(width=width)
