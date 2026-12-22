from pathlib import Path

import pytest

from wows_renderer import config, renderer


class FakeResponse:
    def __init__(self, chunks, status_code=200, body=b""):
        self.chunks = chunks
        self.status_code = status_code
        self.headers = {}
        self.body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def aiter_bytes(self):
        for chunk in self.chunks:
            yield chunk

    async def aread(self):
        return self.body


class FakeClient:
    response = None
    request = None

    def __init__(self, **_):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def stream(self, method, url, **kwargs):
        type(self).request = (method, url, kwargs)
        return type(self).response


@pytest.mark.asyncio
async def test_remote_render_streams_output(monkeypatch, tmp_path: Path):
    replay = tmp_path / "battle.wowsreplay"
    output = tmp_path / "battle.mp4"
    replay.write_bytes(b"replay")
    FakeClient.response = FakeResponse([b"video-", b"data"])

    monkeypatch.setattr(renderer.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(renderer.plugin_config, "renderer_api_token", "secret")

    result = await renderer._do_render_replay(replay, output)

    assert result[0] is True
    assert output.read_bytes() == b"video-data"
    assert not output.with_suffix(".mp4.part").exists()
    method, url, kwargs = FakeClient.request
    assert (method, url) == ("POST", "http://renderer.test/render")
    assert kwargs["headers"] == {"Authorization": "Bearer secret"}
    assert kwargs["data"] == {
        "fps": "60",
        "speed": "15",
        "resolution": "1920x1080",
        "quality": "8",
        "interpolation": "native",
        "codec": "h264",
        "encoder": "auto",
        "no_report": "true",
    }


@pytest.mark.asyncio
async def test_remote_render_removes_oversized_partial(monkeypatch, tmp_path: Path):
    replay = tmp_path / "battle.wowsreplay"
    output = tmp_path / "battle.mp4"
    replay.write_bytes(b"replay")
    FakeClient.response = FakeResponse([b"x" * (1024 * 1024 + 1)])

    monkeypatch.setattr(renderer.httpx, "AsyncClient", FakeClient)

    success, message, _ = await renderer._do_render_replay(replay, output)

    assert success is False
    assert "超过大小限制" in message
    assert not output.exists()
    assert not output.with_suffix(".mp4.part").exists()


@pytest.mark.asyncio
async def test_local_render_passes_upstream_options(
    monkeypatch, tmp_path: Path, capsys
):
    replay = tmp_path / "battle.wowsreplay"
    output = tmp_path / "result.mp4"
    replay.write_bytes(b"replay")
    captured = {}

    class Process:
        returncode = None
        pid = 42

        def __init__(self):
            self.stdout = renderer.asyncio.StreamReader()
            self.stdout.feed_data(
                b"\r 50%|#####     | 5/10 [00:01<00:01, 5.00it/s]"
            )
            self.stdout.feed_eof()

        async def wait(self):
            replay.with_suffix(".mp4").write_bytes(b"video")
            self.returncode = 0

    async def create_process(*command, **kwargs):
        captured["command"] = list(command)
        captured["kwargs"] = kwargs
        return Process()

    monkeypatch.setattr(renderer.plugin_config, "renderer_api_endpoint", None)
    monkeypatch.setattr(renderer, "PYTHON_EXECUTABLE", Path("/usr/bin/python3"))
    monkeypatch.setattr(renderer, "RENDERER_PROJECT_PATH", tmp_path)
    monkeypatch.setattr(renderer.asyncio, "create_subprocess_exec", create_process)

    success, _, _ = await renderer._do_render_replay(replay, output)

    assert success is True
    assert output.read_bytes() == b"video"
    terminal_output = capsys.readouterr().err
    assert "[render:battle]" in terminal_output
    assert "50%" in terminal_output
    assert "5.00it/s" in terminal_output
    assert captured["kwargs"]["stdout"] == renderer.asyncio.subprocess.PIPE
    assert captured["command"][-15:] == [
        "--fps",
        "60",
        "--speed",
        "15",
        "--resolution",
        "1920x1080",
        "--quality",
        "8",
        "--interpolation",
        "native",
        "--codec",
        "h264",
        "--encoder",
        "auto",
        "--no-report",
    ]


@pytest.mark.asyncio
async def test_remote_battle_report_streams_output(monkeypatch, tmp_path: Path):
    replay = tmp_path / "battle.wowsreplay"
    output = tmp_path / "battle-report.png"
    replay.write_bytes(b"replay")
    FakeClient.response = FakeResponse([b"image-", b"png"])

    monkeypatch.setattr(renderer.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(renderer.plugin_config, "renderer_api_token", "secret")

    result = await renderer._do_render_battle_report(replay, output)

    assert result[0] is True
    assert output.read_bytes() == b"image-png"
    assert not output.with_suffix(".png.part").exists()
    method, url, kwargs = FakeClient.request
    assert (method, url) == ("POST", "http://renderer.test/report")
    assert kwargs["headers"] == {"Authorization": "Bearer secret"}


@pytest.mark.asyncio
async def test_local_battle_report_passes_command(monkeypatch, tmp_path: Path):
    replay = tmp_path / "battle.wowsreplay"
    output = tmp_path / "result-report.png"
    replay.write_bytes(b"replay")
    captured = {}

    class Process:
        returncode = None
        pid = 42

        def __init__(self):
            self.stdout = renderer.asyncio.StreamReader()
            self.stdout.feed_eof()

        async def wait(self):
            output.write_bytes(b"image")
            self.returncode = 0

    async def create_process(*command, **kwargs):
        captured["command"] = list(command)
        captured["kwargs"] = kwargs
        return Process()

    monkeypatch.setattr(renderer.plugin_config, "renderer_api_endpoint", None)
    monkeypatch.setattr(renderer, "PYTHON_EXECUTABLE", Path("/usr/bin/python3"))
    monkeypatch.setattr(renderer, "RENDERER_PROJECT_PATH", tmp_path)
    monkeypatch.setattr(renderer.asyncio, "create_subprocess_exec", create_process)

    success, _, _ = await renderer._do_render_battle_report(replay, output)

    assert success is True
    assert output.read_bytes() == b"image"
    assert captured["command"][-3:] == [
        "--report-only",
        "--report-path",
        str(output.resolve()),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("returncode", [0, 1])
async def test_local_render_cleans_builds_json(
    monkeypatch, tmp_path: Path, returncode: int
):
    replay = tmp_path / "battle.wowsreplay"
    output = tmp_path / "result.mp4"
    builds_path = replay.with_name(f"{replay.stem}-builds.json")
    replay.write_bytes(b"replay")

    class Process:
        pid = 42

        def __init__(self):
            self.returncode = None
            self.stdout = renderer.asyncio.StreamReader()
            self.stdout.feed_eof()

        async def wait(self):
            builds_path.write_text("{}", encoding="utf-8")
            if returncode == 0:
                replay.with_suffix(".mp4").write_bytes(b"video")
            self.returncode = returncode

    async def create_process(*_command, **_kwargs):
        return Process()

    monkeypatch.setattr(renderer.plugin_config, "renderer_api_endpoint", None)
    monkeypatch.setattr(renderer, "PYTHON_EXECUTABLE", Path("/usr/bin/python3"))
    monkeypatch.setattr(renderer, "RENDERER_PROJECT_PATH", tmp_path)
    monkeypatch.setattr(renderer.asyncio, "create_subprocess_exec", create_process)

    success, _, _ = await renderer._do_render_replay(replay, output)

    assert success is (returncode == 0)
    assert not builds_path.exists()
    assert not output.with_suffix(".render.log").exists()
    if returncode == 0:
        assert output.read_bytes() == b"video"
    else:
        assert not output.exists()


def test_config_resolution_validation(tmp_path: Path):
    base = {
        "renderer_api_endpoint": "http://renderer.test",
        "wows_render_temp_path": tmp_path / "temp",
        "wows_render_output_path": tmp_path / "output",
    }
    assert config.Config(**base).render_resolution == "1920x1080"
    assert (
        config.Config(**base, render_resolution="1920x1200").render_resolution
        == "1920x1200"
    )
    for invalid in ("1024x1024", "2560x900"):
        with pytest.raises(ValueError, match=r"1\.55.*2\.40"):
            config.Config(**base, render_resolution=invalid)


