"""`comfy_file_path` refuses a filename or subfolder that names a place outside ComfyUI's folders by its text, before
any filesystem call: on Windows a UNC path makes the call open an SMB connection to the host it names."""
import pathlib
import sys
import types

import pytest

from comfyui_pano_suite.core import stickers


@pytest.fixture
def input_dir(tmp_path, monkeypatch):
    directory = tmp_path / "input"
    (directory / "sub").mkdir(parents=True)
    (directory / "sub" / "file.png").write_bytes(b"png")
    monkeypatch.setattr(stickers, "folder_paths", types.SimpleNamespace(
        get_input_directory=lambda: str(directory),
        get_output_directory=lambda: str(tmp_path / "output"),
        get_temp_directory=lambda: str(tmp_path / "temp"),
    ))
    return directory


class NoFilesystemPath(type(pathlib.Path())):
    def _refuse(self, *_args, **_kwargs):
        raise AssertionError(f"{self} reached the filesystem")

    resolve = exists = is_file = stat = _refuse


@pytest.fixture
def no_filesystem(monkeypatch):
    monkeypatch.setattr(stickers, "Path", NoFilesystemPath)


@pytest.mark.parametrize("filename, subfolder", [
    ("\\\\host\\share\\x.glb", ""),
    ("//host/share/x.glb", ""),
    ("C:\\x", ""),
    ("C:x", ""),
    ("/etc/passwd", ""),
    ("\\x.png", ""),
    ("../x", ""),
    ("sub/../../x", ""),
    ("..\\x", ""),
    ("  \\\\host\\share\\x.glb", ""),
    ("\\\\?\\UNC\\host\\share\\x", ""),
    ("\\/host/share/x", ""),
    ("x\0.png", ""),
    ("x.png", "C:\\x"),
    ("x.png", "../x"),
    ("x.png", "sub\\..\\.."),
    ("x.png", "/C:/x"),
])
def test_refuses_outside_paths_by_text(input_dir, no_filesystem, filename, subfolder):
    assert stickers.comfy_file_path(filename, subfolder, "input") is None


@pytest.mark.skipif(sys.platform == "win32", reason="on Windows the file would be written to C:\\x")
def test_refuses_a_file_named_like_a_drive_path(input_dir):
    # On POSIX `C:\x` is a plain file name, but on Windows the same text is a drive path.
    (input_dir / "C:\\x").write_bytes(b"png")
    assert stickers.comfy_file_path("C:\\x", "", "input") is None


@pytest.mark.parametrize("filename, subfolder", [
    ("sub/file.png", ""),
    ("file.png", "sub"),
    ("file.png", "/sub/"),
])
def test_finds_a_file_in_the_folder(input_dir, filename, subfolder):
    assert stickers.comfy_file_path(filename, subfolder, "input") == (input_dir / "sub" / "file.png").resolve()


def test_a_separator_subfolder_stays_in_the_folder(input_dir):
    # The subfolder loses its leading and trailing separators as the state does (`normalize_source`), so `//host/share`
    # is `host/share` under the input folder.
    (input_dir / "host" / "share").mkdir(parents=True)
    (input_dir / "host" / "share" / "x.glb").write_bytes(b"glb")
    assert stickers.comfy_file_path("x.glb", "//host/share", "input") == (input_dir / "host" / "share" / "x.glb").resolve()


@pytest.mark.skipif(sys.platform == "win32", reason="making a symlink needs a privilege on Windows")
def test_a_symlink_loop_is_not_a_file(input_dir):
    (input_dir / "a.png").symlink_to(input_dir / "b.png")
    (input_dir / "b.png").symlink_to(input_dir / "a.png")
    assert stickers.comfy_file_path("a.png", "", "input") is None
