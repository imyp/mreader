import sys
from pathlib import Path

import click

from mreader.app import MReaderApp


@click.command()
@click.argument("file", type=click.Path(exists=True, path_type=Path), required=False)
@click.option(
    "--width", "-w",
    type=int,
    default=80,
    show_default=True,
    help="Maximum content width in columns. 0 = fill terminal.",
)
def main(file: Path | None, width: int) -> None:
    """Minimal terminal Markdown reader.

    Pass a FILE path, or pipe Markdown via stdin.
    Keybindings: ctrl+q=quit  b/backspace=back  f=link-hints  w=cycle-width
    """
    effective_width: int | None = None if width == 0 else width

    if file is None:
        if sys.stdin.isatty():
            raise click.UsageError("Provide a FILE argument or pipe Markdown via stdin.")
        content = sys.stdin.read()
        # Use cwd as the base directory so relative links in piped content resolve correctly
        path = Path.cwd() / "stdin.md"
    else:
        content = None
        path = file.resolve()

    MReaderApp(path=path, content=content, width=effective_width).run()
