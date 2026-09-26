"""
Minimal pager: runs a display function, redraws on terminal resize (SIGWINCH),
exits on any keypress. Unix/macOS only.
"""
import os
import signal
import sys
import termios
import tty


def run(display_fn, *args):
    """
    Call display_fn(*args), hold the terminal open, and redraw on resize.
    Any keypress exits cleanly.
    """

    def render():
        # Move cursor to top-left and clear from there rather than erasing
        # scroll-back history — keeps prior output accessible on scroll-up.
        sys.stdout.write("\033[H\033[J")
        sys.stdout.flush()
        display_fn(*args)

    render()

    # Only hold open when stdin is an interactive terminal.
    if not sys.stdin.isatty():
        return

    # Redraw whenever the terminal is resized.
    def _on_resize(signum, frame):
        render()

    old_sigwinch = signal.signal(signal.SIGWINCH, _on_resize)

    # Raw mode: read a single keypress without waiting for Enter.
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        sys.stdin.read(1)
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        signal.signal(signal.SIGWINCH, old_sigwinch)
        sys.stdout.write("\n")
        sys.stdout.flush()
