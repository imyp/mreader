from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest

from mreader.links import _is_external_url, dispatch_link


# ---------------------------------------------------------------------------
# _is_external_url
# ---------------------------------------------------------------------------

class TestIsExternalUrl:
    @pytest.mark.parametrize("url", [
        "http://example.com",
        "https://absalon.ku.dk/courses/123",
        "ftp://files.example.com/data.zip",
        "mailto:teacher@ku.dk",
    ])
    def test_external_urls(self, url):
        assert _is_external_url(url) is True

    @pytest.mark.parametrize("href", [
        "lecture1.pdf",
        "notes/week1.md",
        "./slides.pdf",
        "../other.md",
        "/absolute/path.md",
    ])
    def test_local_paths(self, href):
        assert _is_external_url(href) is False


# ---------------------------------------------------------------------------
# dispatch_link
# ---------------------------------------------------------------------------

@pytest.fixture
def app():
    return MagicMock()


class TestDispatchLinkExternal:
    def test_external_url_opens_browser(self, app):
        with patch("webbrowser.open") as mock_open:
            dispatch_link(app, Path("/some/dir"), "https://example.com/page", MagicMock())
        mock_open.assert_called_once_with("https://example.com/page")

    def test_external_url_does_not_push_screen(self, app):
        with patch("webbrowser.open"):
            dispatch_link(app, Path("/some/dir"), "https://example.com", MagicMock())
        app.push_screen.assert_not_called()

    def test_mailto_opens_browser(self, app):
        with patch("webbrowser.open") as mock_open:
            dispatch_link(app, Path("/some/dir"), "mailto:a@b.com", MagicMock())
        mock_open.assert_called_once_with("mailto:a@b.com")


class TestDispatchLinkMissingFile:
    def test_missing_file_calls_error_notify(self, app, tmp_path):
        dispatch_link(app, tmp_path, "nonexistent.pdf", MagicMock())
        app.notify.assert_called_once()
        assert app.notify.call_args.kwargs.get("severity") == "error"

    def test_missing_file_does_not_push_screen(self, app, tmp_path):
        dispatch_link(app, tmp_path, "ghost.md", MagicMock())
        app.push_screen.assert_not_called()


class TestDispatchLinkMarkdown:
    def test_md_link_pushes_screen(self, app, tmp_path):
        md_file = tmp_path / "other.md"
        md_file.write_text("# Other")
        MockScreen = MagicMock()

        dispatch_link(app, tmp_path, "other.md", MockScreen)

        MockScreen.assert_called_once_with(md_file.resolve(), width=None)
        app.push_screen.assert_called_once_with(MockScreen(md_file.resolve(), width=None))

    def test_md_link_resolves_relative_path(self, app, tmp_path):
        subdir = tmp_path / "notes"
        subdir.mkdir()
        (subdir / "week2.md").write_text("# Week 2")
        MockScreen = MagicMock()

        dispatch_link(app, tmp_path, "notes/week2.md", MockScreen)

        app.push_screen.assert_called_once()

    def test_md_link_does_not_call_startfile(self, app, tmp_path):
        (tmp_path / "page.md").write_text("# Page")
        MockScreen = MagicMock()

        with patch("os.startfile") as mock_startfile:
            dispatch_link(app, tmp_path, "page.md", MockScreen)

        mock_startfile.assert_not_called()


class TestDispatchLinkLocalFile:
    def test_non_md_file_calls_startfile_on_windows(self, app, tmp_path):
        pdf = tmp_path / "lecture.pdf"
        pdf.write_bytes(b"%PDF")

        with patch("os.startfile") as mock_startfile:
            dispatch_link(app, tmp_path, "lecture.pdf", MagicMock())

        mock_startfile.assert_called_once_with(str(pdf.resolve()))

    def test_non_md_file_does_not_push_screen(self, app, tmp_path):
        pdf = tmp_path / "slides.pdf"
        pdf.write_bytes(b"%PDF")

        with patch("os.startfile"):
            dispatch_link(app, tmp_path, "slides.pdf", MagicMock())

        app.push_screen.assert_not_called()

    def test_non_md_missing_startfile_falls_back_to_xdg_open(self, app, tmp_path):
        pdf = tmp_path / "doc.pdf"
        pdf.write_bytes(b"%PDF")

        with patch("os.startfile", side_effect=AttributeError), \
             patch("subprocess.Popen") as mock_popen:
            dispatch_link(app, tmp_path, "doc.pdf", MagicMock())

        mock_popen.assert_called_once()
        assert "xdg-open" in mock_popen.call_args[0][0]


class TestDispatchLinkTildePath:
    def test_tilde_md_link_pushes_screen(self, app, tmp_path):
        notes = tmp_path / "notes.md"
        notes.write_text("# Notes")
        MockScreen = MagicMock()

        with patch("os.path.expanduser", return_value=str(tmp_path / "notes.md")):
            dispatch_link(app, Path("/irrelevant"), "~/notes.md", MockScreen)

        app.push_screen.assert_called_once()

    def test_tilde_missing_file_shows_error(self, app, tmp_path):
        with patch("os.path.expanduser", return_value=str(tmp_path / "ghost.md")):
            dispatch_link(app, Path("/irrelevant"), "~/ghost.md", MagicMock())

        app.notify.assert_called_once()
        assert app.notify.call_args.kwargs.get("severity") == "error"

    def test_tilde_ignores_base_dir(self, app, tmp_path):
        notes = tmp_path / "notes.md"
        notes.write_text("# Notes")
        other_dir = tmp_path / "other"
        other_dir.mkdir()
        MockScreen = MagicMock()

        with patch("os.path.expanduser", return_value=str(notes)):
            dispatch_link(app, other_dir, "~/notes.md", MockScreen)

        app.push_screen.assert_called_once()
