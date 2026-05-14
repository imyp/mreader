import os
import subprocess
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote

if TYPE_CHECKING:
    from textual.screen import Screen


def _is_external_url(href: str) -> bool:
    return href.startswith(("http://", "https://", "ftp://", "mailto:"))


def dispatch_link(
    app,
    base_dir: Path,
    href: str,
    screen_cls: type,
    width: int | None = None,
) -> None:
    """Dispatch a link click to the appropriate handler.

    screen_cls is passed in by the caller (ReaderScreen) to avoid a
    circular import between links.py and viewer.py.

    - External URLs: open in the default browser
    - Local .md files: push a new screen_cls instance onto the app's screen stack
    - Other local files: open with the system default application
    - Missing files: show an error notification
    """
    if _is_external_url(href):
        webbrowser.open(href)
        return

    decoded = unquote(href)
    if decoded.startswith("~"):
        target = Path(os.path.expanduser(decoded)).resolve()
    else:
        target = (base_dir / decoded).resolve()

    if not target.exists():
        app.notify(f"File not found: {target}", title="Error", severity="error")
        return

    if target.suffix.lower() == ".md":
        app.push_screen(screen_cls(target, width=width))
        return

    # Open with system default application
    try:
        os.startfile(str(target))          # Windows
    except AttributeError:
        subprocess.Popen(["xdg-open", str(target)])  # Linux / macOS fallback
