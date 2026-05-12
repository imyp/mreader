# mreader

Minimal terminal Markdown reader built on [Textual](https://github.com/Textualize/textual).

## Install

```
uv tool install .
```

Or run without installing:

```
uv run mreader FILE
```

## Usage

```
mreader [OPTIONS] [FILE]
```

Pass a file path, or pipe Markdown via stdin:

```
mreader README.md
cat README.md | mreader
```

**Options**

| Flag | Default | Description |
|------|---------|-------------|
| `-w`, `--width` | `80` | Maximum content width in columns. `0` = fill the terminal. |

## Keybindings

| Key | Action |
|-----|--------|
| `Ctrl+Q` | Quit |
| `b` / `Backspace` | Go back to the previous document |
| `j` / `k` | Scroll down / up |
| `f` | Enter link-hint mode |
| `w` | Cycle content width (80 → 100 → 120 → unlimited → 60 → …) |
| `Escape` | Exit link-hint mode |

## Link navigation

Clicking or hint-selecting a link behaves as follows:

- **External URLs** (`http://`, `https://`, `ftp://`, `mailto:`) — opened in the default browser.
- **Local `.md` files** — pushed onto the reader's screen stack; `b` goes back.
- **Other local files** — opened with the system default application.
- **Missing files** — an error notification is shown.

## Link-hint mode

Press `f` to overlay short letter labels on every visible link (including links inside tables). Type the label to navigate to that link. Press `Backspace` to delete the last typed character, or `Escape` to cancel.
