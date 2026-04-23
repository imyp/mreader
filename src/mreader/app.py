from pathlib import Path

from textual.app import App

from mreader.viewer import ReaderScreen


class MReaderApp(App):
    def __init__(self, path: Path, content: str | None = None) -> None:
        super().__init__()
        self._path = path
        self._content = content

    def on_mount(self) -> None:
        self.push_screen(ReaderScreen(self._path, self._content))
