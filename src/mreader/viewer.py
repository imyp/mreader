from dataclasses import dataclass, field
from pathlib import Path

from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.geometry import Offset
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Footer, Header, Label, Markdown, MarkdownViewer
from textual.widgets._markdown import (
    MarkdownBlock,
    MarkdownOrderedListItem,
    MarkdownParagraph,
    MarkdownTableCellContents,
    MarkdownTableOfContents,
    MarkdownUnorderedListItem,
)

from mreader.links import dispatch_link


def _generate_labels(n: int) -> list[str]:
    """Generate n unique short labels: a, b, …, z, aa, ab, …"""
    labels: list[str] = []
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    i = 0
    while len(labels) < n:
        label, q = "", i
        while True:
            label = alphabet[q % 26] + label
            q = q // 26 - 1
            if q < 0:
                break
        labels.append(label)
        i += 1
    return labels


@dataclass
class _HintState:
    active: bool = False
    typed: str = ""
    labels: list[str] = field(default_factory=list)
    positions: list[tuple[int, int, str]] = field(default_factory=list)
    # positions[i] = (screen_row, screen_col, href) for labels[i]


def _scan_block_for_links(block: Widget) -> list[tuple[int, int, str]]:
    """Scan a MarkdownBlock's rendered lines for link positions.

    Returns a list of (screen_row, screen_col, href) — one entry per link,
    at the first rendered character of that link's text.  Uses render_line()
    so positions are pixel-accurate regardless of word-wrap.
    """
    results: list[tuple[int, int, str]] = []
    region = block.region  # already in screen coordinates

    for y in range(region.height):
        strip = block.render_line(y)
        col = 0
        prev_href: str | None = None
        for segment in strip:
            meta: dict = (
                segment.style.meta
                if (segment.style is not None and segment.style.meta)
                else {}
            )
            action: str = meta.get("@click", "")
            if action.startswith("link("):
                href = action[5:-1].strip("'\"")
                if href != prev_href:
                    results.append((region.y + y, region.x + col, href))
                prev_href = href
            else:
                prev_href = None
            col += len(segment.text)

    return results


class _HintableParagraph(MarkdownParagraph):
    def get_link_screen_positions(self) -> list[tuple[int, int, str]]:
        return _scan_block_for_links(self)


class _HintableOrderedListItem(MarkdownOrderedListItem):
    def get_link_screen_positions(self) -> list[tuple[int, int, str]]:
        return _scan_block_for_links(self)


class _HintableUnorderedListItem(MarkdownUnorderedListItem):
    def get_link_screen_positions(self) -> list[tuple[int, int, str]]:
        return _scan_block_for_links(self)


class _HintableMarkdown(Markdown):
    """Markdown widget that uses hintable block classes for hint mode support."""

    def get_block_class(self, block_name: str) -> type[MarkdownBlock]:
        if block_name == "paragraph_open":
            return _HintableParagraph
        if block_name == "list_item_ordered_open":
            return _HintableOrderedListItem
        if block_name == "list_item_unordered_open":
            return _HintableUnorderedListItem
        return super().get_block_class(block_name)


class _LinkedMarkdownViewer(MarkdownViewer):
    """MarkdownViewer that routes link navigation through our dispatch logic
    and uses hintable block classes to support link-hint mode.

    Textual walks the full MRO when firing _on_* handlers, so overriding
    _on_markdown_link_clicked would run our code AND the parent's go() call.
    Overriding go() instead is the correct single-entry-point: the parent's
    _on_markdown_link_clicked always calls self.go(href), so we intercept there.
    """

    def __init__(self, *args, base_dir: Path, screen_cls: type, width: int | None = 80, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._base_dir = base_dir
        self._screen_cls = screen_cls
        self._width = width

    def compose(self) -> ComposeResult:
        markdown = _HintableMarkdown(
            parser_factory=self._parser_factory,
            open_links=self._open_links,
        )
        markdown.can_focus = True
        yield markdown
        yield MarkdownTableOfContents(markdown)

    def on_mount(self) -> None:
        self.apply_width(self._width)

    def apply_width(self, width: int | None) -> None:
        """Set a fixed content width and toggle horizontal scrolling on the viewer."""
        md = self.query_one(_HintableMarkdown)
        if width is not None:
            md.styles.width = width
            self.styles.overflow_x = "auto"
        else:
            md.styles.width = "100%"
            self.styles.overflow_x = "hidden"
        self._width = width

    async def go(self, location: str) -> None:
        # Anchor-only links (e.g. "#section") — let Textual handle in-page scroll.
        if location.startswith("#"):
            await super().go(location)
            return
        dispatch_link(self.app, self._base_dir, location, self._screen_cls, width=self._width)

    def get_visible_link_positions(self) -> list[tuple[int, int, str]]:
        """Return (screen_row, screen_col, href) for every link currently on screen."""
        results: list[tuple[int, int, str]] = []
        screen_height = self.app.screen.size.height
        block_types = (_HintableParagraph, _HintableOrderedListItem, _HintableUnorderedListItem)
        for block_type in block_types:
            for block in self.query(block_type):
                region = block.region
                if region.y + region.height <= 0 or region.y >= screen_height:
                    continue
                results.extend(block.get_link_screen_positions())
        for cell in self.query(MarkdownTableCellContents):
            region = cell.region
            if region.y + region.height <= 0 or region.y >= screen_height:
                continue
            results.extend(_scan_block_for_links(cell))
        return results


_WIDTH_PRESETS: list[int | None] = [None, 60, 80, 100, 120]


class ReaderScreen(Screen):
    BINDINGS = [
        Binding("q", "quit", "Quit", priority=True),
        Binding("b", "go_back", "Back"),
        Binding("backspace", "go_back", "Back", show=False),
        Binding("j", "scroll_down", "Scroll down", show=False),
        Binding("k", "scroll_up", "Scroll up", show=False),
        Binding("escape", "close_hints", "Close", show=False),
        Binding("f", "hint_mode", "Hints", show=False),
        Binding("w", "cycle_width", "Width"),
    ]

    DEFAULT_CSS = """
    ReaderScreen {
        layers: base overlay;
    }
    .hint-badge {
        layer: overlay;
        width: auto;
        height: 1;
        background: yellow;
        color: black;
        text-style: bold;
        padding: 0;
    }
    MarkdownTable {
        overflow-x: auto;
    }
    """

    def __init__(self, path: Path, content: str | None = None, width: int | None = 80) -> None:
        super().__init__()
        self._path = path.resolve()  # always absolute so .parent is the file's directory
        self._content = content
        self._hint = _HintState()
        self._width = width

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        yield _LinkedMarkdownViewer(
            self._load_content(),
            show_table_of_contents=False,
            open_links=False,
            base_dir=self._path.parent,
            screen_cls=ReaderScreen,
            width=self._width,
        )
        yield Footer()

    def _load_content(self) -> str:
        if self._content is not None:
            return self._content
        return self._path.read_text(encoding="utf-8")

    def on_mount(self) -> None:
        self.title = self._path.name

    def action_scroll_down(self) -> None:
        self.query_one(_LinkedMarkdownViewer).scroll_down()

    def action_scroll_up(self) -> None:
        self.query_one(_LinkedMarkdownViewer).scroll_up()

    def action_go_back(self) -> None:
        stack = self.app.screen_stack
        if len(stack) > 1 and isinstance(stack[-2], ReaderScreen):
            self.app.pop_screen()
        else:
            self.notify("No previous page — press q to quit")

    def action_cycle_width(self) -> None:
        try:
            idx = _WIDTH_PRESETS.index(self._width)
        except ValueError:
            idx = -1
        self._width = _WIDTH_PRESETS[(idx + 1) % len(_WIDTH_PRESETS)]
        self.query_one(_LinkedMarkdownViewer).apply_width(self._width)
        label = "unlimited" if self._width is None else str(self._width)
        self.notify(f"Width: {label}")

    # --- Hint mode ---

    def action_hint_mode(self) -> None:
        positions = self.query_one(_LinkedMarkdownViewer).get_visible_link_positions()
        if not positions:
            self.notify("No visible links", severity="warning")
            return
        labels = _generate_labels(len(positions))
        self._hint = _HintState(active=True, labels=labels, positions=positions)
        self._mount_hint_badges(labels, positions)
        self.query_one(MarkdownViewer).focus()

    def _mount_hint_badges(
        self,
        labels: list[str],
        positions: list[tuple[int, int, str]],
    ) -> None:
        badges = []
        for label_text, (row, col, _) in zip(labels, positions):
            badge = Label(label_text, classes="hint-badge")
            badge.absolute_offset = Offset(col, row)
            badges.append(badge)
        self.mount(*badges)

    def on_key(self, event: events.Key) -> None:
        if not self._hint.active:
            return
        event.prevent_default()
        event.stop()
        if event.key == "escape":
            self.action_close_hints()
        elif event.key == "backspace" and self._hint.typed:
            self._hint.typed = self._hint.typed[:-1]
            self._refresh_hints()
        elif event.is_printable and event.character and event.character.isalpha():
            self._hint_type(event.character.lower())

    def _hint_type(self, char: str) -> None:
        self._hint.typed += char
        typed = self._hint.typed
        matches = [
            i for i, lbl in enumerate(self._hint.labels) if lbl.startswith(typed)
        ]
        if not matches:
            self.action_close_hints()
            return
        if len(matches) == 1 and self._hint.labels[matches[0]] == typed:
            _, _, href = self._hint.positions[matches[0]]
            self.action_close_hints()
            dispatch_link(self.app, self._path.parent, href, ReaderScreen, width=self._width)
            return
        self._refresh_hints()

    def _refresh_hints(self) -> None:
        typed = self._hint.typed
        for badge in self.query(".hint-badge"):
            badge.remove()
        matching_labels = [lbl for lbl in self._hint.labels if lbl.startswith(typed)]
        matching_positions = [
            pos
            for pos, lbl in zip(self._hint.positions, self._hint.labels)
            if lbl.startswith(typed)
        ]
        self._mount_hint_badges(matching_labels, matching_positions)

    def action_close_hints(self) -> None:
        self._hint = _HintState()
        for badge in self.query(".hint-badge"):
            badge.remove()
