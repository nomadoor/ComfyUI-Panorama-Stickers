"""The editor's route for the editor file of a 3D file `file` Source (docs/studio-node.md, "3D ファイルの `file` の
Source のエディタ用ファイル")."""
import asyncio
import base64
import json
import struct
import sys
import threading
import types

import numpy as np
import pytest
import torch

pytest.importorskip("comfy_extras.nodes_gaussian_splat", reason="ComfyUI core is required to read 3D files")

import folder_paths
from aiohttp import web
from comfy_api.latest import Types
from comfy_extras.nodes_gaussian_splat import SplatToFile3D
from comfy_extras.nodes_save_3d import save_glb

from comfyui_pano_suite import nodes, routes
from comfyui_pano_suite.core import stickers
from comfyui_pano_suite.core.temp_files import TEMP_FILES
from scene_test_helpers import blob, blobs, temp_entry_path, triangle_glb
from test_comfy_file_path import NoFilesystemPath
from comfyui_pano_suite.file_3d import _read_scene_file
from comfyui_pano_suite.media_ui import _scene_ui
from comfyui_pano_suite.scene_files import write_editor_files
from comfyui_pano_suite.scene_mesh import read_mesh_file

SQUARE = [[-0.5, 0.5, 0.0], [0.5, 0.5, 0.0], [0.5, -0.5, 0.0], [-0.5, -0.5, 0.0]]
SQUARE_FACES = [[0, 3, 2], [0, 2, 1]]


class _Request:
    def __init__(self, text: str):
        self.text = text

    async def json(self):
        return json.loads(self.text)


def _post(body) -> tuple[int, dict]:
    response = asyncio.run(routes.file_3d_editor_file(_Request(body if isinstance(body, str) else json.dumps(body))))
    return response.status, json.loads(response.text)


@pytest.fixture
def input_dir(tmp_path, monkeypatch):
    directory = tmp_path / "input"
    (directory / "3d").mkdir(parents=True)
    output = tmp_path / "output"
    (output / "3d").mkdir(parents=True)
    monkeypatch.setattr(folder_paths, "get_input_directory", lambda: str(directory))
    monkeypatch.setattr(folder_paths, "get_output_directory", lambda: str(output))
    return directory


def _glb(path, unlit=False):
    colors = torch.tensor([[0.2, 0.6, 0.9]] * 4)
    path.write_bytes(save_glb(torch.tensor(SQUARE), torch.tensor(SQUARE_FACES), vertex_colors=colors, unlit=unlit))
    return path


def test_a_mesh_file_gets_its_editor_glb_and_its_unlit_mark(input_dir):
    _glb(input_dir / "3d" / "lit.glb")
    _glb(input_dir / "3d" / "flat.glb", unlit=True)

    status, lit = _post({"filename": "lit.glb", "subfolder": "3d", "storage": "input"})
    _status, flat = _post({"filename": " flat.glb ", "subfolder": "/3d/"})

    assert status == 200 and lit["kind"] == "mesh" and lit["unlit"] is False and flat["unlit"] is True
    # The content's box in its own glTF frame (`content_box`), for the editor to fit the new Sticker with.
    assert lit["box"] == {"min": [-0.5, -0.5, 0.0], "max": [0.5, 0.5, 0.0]}
    entry = lit["file"]
    assert entry["type"] == "temp" and entry["format"] == "model/gltf-binary" and entry["pano_evictable"] is True
    path = temp_entry_path(entry)
    assert path.exists() and path.read_bytes()[:4] == b"glTF"
    # Written outside a run: registered without one, so it is not kept past the temp limit.
    assert TEMP_FILES._files[path][1] is None


def test_a_splat_file_gets_its_editor_ply(input_dir):
    SplatToFile3D.execute(blobs(blob((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))), "ply").result[0].save_to(str(input_dir / "3d" / "blob.ply"))

    status, payload = _post({"filename": "blob.ply", "subfolder": "3d"})

    assert status == 200 and payload["kind"] == "splat" and "unlit" not in payload
    assert payload["box"] == {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0]}
    assert payload["file"]["format"] == "application/ply" and temp_entry_path(payload["file"]).exists()


def test_the_route_and_the_node_read_a_file_once_and_share_its_editor_file(input_dir, monkeypatch):
    path = _glb(input_dir / "3d" / "model.glb")
    reads, writes = [], []
    read, write = read_mesh_file, write_editor_files
    monkeypatch.setattr("comfyui_pano_suite.file_3d.read_mesh_file", lambda file: reads.append(file) or read(file))
    monkeypatch.setattr("comfyui_pano_suite.media_ui.write_editor_files", lambda value, progress=None: writes.append(progress) or write(value, progress))

    _status, payload = _post({"filename": "model.glb", "subfolder": "3d"})
    again = _post({"filename": "model.glb", "subfolder": "3d"})[1]
    on_input = _scene_ui(_read_scene_file(Types.File3D(str(path)), "scene"))

    assert len(reads) == 1 and len(writes) == 1
    # Outside a run the writer checks no Cancel and reports no progress.
    assert writes == [None]
    assert again["file"] == payload["file"] and on_input["pano_scene_files"][0]["filename"] == payload["file"]["filename"]


def test_concurrent_requests_for_one_file_read_and_write_it_once(input_dir, monkeypatch):
    _glb(input_dir / "3d" / "model.glb")
    reads, writes = [], []
    read, write = read_mesh_file, write_editor_files
    started = threading.Barrier(4, timeout=10)

    def slow_read(file):
        reads.append(threading.current_thread().name)
        return read(file)

    monkeypatch.setattr("comfyui_pano_suite.file_3d.read_mesh_file", slow_read)
    monkeypatch.setattr("comfyui_pano_suite.media_ui.write_editor_files", lambda value, progress=None: writes.append(1) or write(value, progress))
    results = []

    def request():
        started.wait()
        results.append(routes._file_3d_response({"filename": "model.glb", "subfolder": "3d"}))

    threads = [threading.Thread(target=request) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)

    assert len(reads) == 1 and len(writes) == 1
    assert len({payload["file"]["filename"] for _status, payload in results}) == 1


def test_the_file_is_read_off_the_event_loop_thread(input_dir, monkeypatch):
    _glb(input_dir / "3d" / "model.glb")
    threads = []
    respond = routes._file_3d_response
    monkeypatch.setattr(routes, "_file_3d_response", lambda body: threads.append(threading.current_thread()) or respond(body))

    status, _payload = _post({"filename": "model.glb", "subfolder": "3d"})

    assert status == 200 and threads and threads[0] is not threading.main_thread()


@pytest.mark.parametrize("body, error", [
    ("{not json", "The request body is not JSON."),
    ("[1]", "The request needs a JSON object with the filename of a 3D file."),
    ({"subfolder": "3d"}, "The request needs a JSON object with the filename of a 3D file."),
    ({"filename": "  "}, "The request needs a JSON object with the filename of a 3D file."),
    ({"filename": "photo.png", "subfolder": "3d"}, "Could not read the 3D file 3d/photo.png: it is neither a splat file (a PLY with 3DGS properties, SPLAT, SPZ, KSPLAT) nor a mesh file (GLB, GLTF, OBJ, STL)."),
    ({"filename": "model.glb", "subfolder": "3d", "storage": "output"}, "Could not read the 3D file 3d/model.glb: only files in the input folder are read."),
    ({"filename": "model.glb", "subfolder": "3d", "storage": "temp"}, "Could not read the 3D file 3d/model.glb: only files in the input folder are read."),
    ({"filename": "missing.glb", "subfolder": "3d"}, "Could not read the 3D file 3d/missing.glb: the file was not found."),
    ({"filename": "secret.glb", "subfolder": "../outside"}, "Could not read the 3D file ../outside/secret.glb: the file was not found."),
])
def test_requests_for_what_is_not_a_3d_file_in_the_input_folder_are_400(input_dir, body, error):
    _glb(input_dir / "3d" / "photo.png")
    (input_dir.parent / "output" / "3d" / "model.glb").write_bytes(b"")
    (input_dir.parent / "outside").mkdir()
    _glb(input_dir.parent / "outside" / "secret.glb")

    assert _post(body) == (400, {"error": error})


@pytest.mark.parametrize("filename", ["\\\\host\\share\\x.glb", "//host/share/x.glb", "C:\\x.glb", "x\0.glb"])
def test_paths_outside_the_input_folder_are_400_before_any_filesystem_call(input_dir, monkeypatch, filename):
    # On Windows a UNC path in a filesystem call opens a connection to the host it names.
    monkeypatch.setattr(stickers, "Path", NoFilesystemPath)

    assert _post({"filename": filename}) == (400, {"error": f"Could not read the 3D file {filename}: the file was not found."})


def _gltf(images=(), image_source=0, buffer_uri=None) -> dict:
    """A glTF of one textured triangle whose buffer is a data URI (or `buffer_uri`), with the given `images` (a list,
    or a dict the texture looks up by the key `image_source`), so that the core reads the texture's image."""
    data = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], np.float32).tobytes() + np.array([[0, 0], [1, 0], [0, 1]], np.float32).tobytes()
    return {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "material": 0}]}],
            "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
            "textures": [{"source": image_source}], "images": images,
            "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
                          {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"}],
            "bufferViews": [{"buffer": 0, "byteLength": 36}, {"buffer": 0, "byteOffset": 36, "byteLength": 24}],
            "buffers": [{"uri": buffer_uri or "data:application/octet-stream;base64," + base64.b64encode(data).decode(), "byteLength": len(data)}]}


def _glb_container(gltf: dict) -> bytes:
    text = json.dumps(gltf).encode()
    text += b" " * (-len(text) % 4)
    return struct.pack("<4sII", b"glTF", 2, 20 + len(text)) + struct.pack("<I4s", len(text), b"JSON") + text


@pytest.mark.parametrize("name, gltf, uri", [
    ("x.gltf", _gltf(buffer_uri="//host/share/b.bin"), "//host/share/b.bin"),
    ("x.gltf", _gltf(buffer_uri="%5C%5Chost%5Cshare%5Cb.bin"), "%5C%5Chost%5Cshare%5Cb.bin"),
    ("x.gltf", _gltf(buffer_uri="../outside/secret.bin"), "../outside/secret.bin"),
    ("x.gltf", _gltf([{"uri": "//host/share/t.png"}]), "//host/share/t.png"),
    ("x.gltf", _gltf({"k": {"uri": "//host/share/t.png"}}, "k"), "//host/share/t.png"),
    ("x.glb", _gltf(buffer_uri="//host/share/b.bin"), "//host/share/b.bin"),
])
def test_a_gltf_naming_a_file_outside_its_folder_is_422_before_the_core_reads_it(input_dir, monkeypatch, name, gltf, uri):
    # The core's reader resolves the path before it checks it (gltf_read._resolve_uri).
    gltf_read = pytest.importorskip("comfy_extras.mesh3d.fileio.gltf_read")
    monkeypatch.setattr(gltf_read, "_resolve_uri", lambda *_args: pytest.fail("the core read the URI"))
    (input_dir / "3d" / name).write_bytes(_glb_container(gltf) if name.endswith(".glb") else json.dumps(gltf).encode())

    assert _post({"filename": name, "subfolder": "3d"}) == (422, {"error": (
        f"Could not read the 3D file 3d/{name}: it refers to the file {uri} outside its folder.")})


@pytest.mark.parametrize("images", [None, 3])
def test_a_gltf_without_textures_reads_whatever_its_images_hold(input_dir, images):
    gltf = _gltf()
    del gltf["textures"], gltf["materials"], gltf["meshes"][0]["primitives"][0]["material"]
    gltf["images"] = images
    (input_dir / "3d" / "x.gltf").write_text(json.dumps(gltf))

    assert _post({"filename": "x.gltf", "subfolder": "3d"})[0] == 200


def test_a_file_the_reader_cannot_open_is_422_without_the_servers_path(input_dir):
    (input_dir / "3d" / "x.gltf").write_text(json.dumps(_gltf(buffer_uri="missing.bin")))

    status, body = _post({"filename": "x.gltf", "subfolder": "3d"})

    assert status == 422 and str(input_dir) not in body["error"]
    assert body["error"] == "Could not read the 3D file 3d/x.gltf: No such file or directory."


def test_files_the_readers_cannot_read_are_422(input_dir):
    (input_dir / "3d" / "model.fbx").write_bytes(b"Kaydara FBX Binary")
    (input_dir / "3d" / "points.ply").write_bytes(b"ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nend_header\n0 0 0\n")

    fbx = _post({"filename": "model.fbx", "subfolder": "3d"})
    ply = _post({"filename": "points.ply", "subfolder": "3d"})

    assert fbx[0] == 422 and fbx[1]["error"].startswith("Could not read the 3D file 3d/model.fbx: Get3DComponents: .fbx parsing is not supported")
    assert ply == (422, {"error": "Could not read the 3D file 3d/points.ply: it is neither a splat file (a PLY with 3DGS properties, SPLAT, SPZ, KSPLAT) nor a mesh file (GLB, GLTF, OBJ, STL)."})


def test_a_compressed_gltf_is_422_naming_its_extension(input_dir):
    (input_dir / "3d" / "draco.glb").write_bytes(triangle_glb(["KHR_draco_mesh_compression"]))

    assert _post({"filename": "draco.glb", "subfolder": "3d"}) == (422, {"error": (
        "Could not read the 3D file 3d/draco.glb: it uses the glTF extension KHR_draco_mesh_compression, which Panorama "
        "Studio cannot draw; export the model without this compression.")})


def test_the_route_is_registered_on_comfyuis_server_and_skipped_without_one(monkeypatch):
    table = web.RouteTableDef()
    server = types.ModuleType("server")
    server.PromptServer = type("PromptServer", (), {"instance": types.SimpleNamespace(routes=table)})
    monkeypatch.setitem(sys.modules, "server", server)

    assert routes.register_routes() is True
    assert [(route.method, route.path, route.handler) for route in table] == [("POST", "/panorama_suite/file_3d", routes.file_3d_editor_file)]

    server.PromptServer = type("PromptServer", (), {})
    assert routes.register_routes() is False
    monkeypatch.setitem(sys.modules, "server", None)
    assert routes.register_routes() is False


def test_the_package_entrypoint_registers_the_route_when_it_is_imported(monkeypatch):
    import importlib.util
    from pathlib import Path

    table = web.RouteTableDef()
    server = types.ModuleType("server")
    server.PromptServer = type("PromptServer", (), {"instance": types.SimpleNamespace(routes=table)})
    monkeypatch.setitem(sys.modules, "server", server)

    def load():
        entry = Path(__file__).resolve().parent.parent / "__init__.py"
        spec = importlib.util.spec_from_file_location("pano_suite_entrypoint_test", entry)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    module = load()
    assert [(route.method, route.path) for route in table] == [("POST", "/panorama_suite/file_3d")]
    assert module.WEB_DIRECTORY == "web"
    # Without a running server the import still loads the nodes and adds nothing.
    server.PromptServer = type("PromptServer", (), {})
    assert load().comfy_entrypoint is not None and len(list(table)) == 1
