import asyncio
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, UploadFile
from fastapi.testclient import TestClient

from docker import server


def test_body_limit_runs_before_endpoint():
    app = FastAPI()
    app.add_middleware(server.MaxBodySizeMiddleware, max_bytes=5)

    @app.post("/render")
    async def endpoint(request: Request):
        await request.body()
        return {"status": "unexpected"}

    response = TestClient(app).post(
        "/render", content=(chunk for chunk in (b"too-", b"large"))
    )

    assert response.status_code == 413


def test_verify_token(monkeypatch):
    monkeypatch.setattr(server, "API_TOKEN", "expected-token")

    with pytest.raises(HTTPException) as exc_info:
        server.verify_token("Bearer wrong-token")

    assert exc_info.value.status_code == 401
    server.verify_token("Bearer expected-token")


def test_legacy_http_request_uses_encoder_defaults(monkeypatch, tmp_path: Path):
    request_id = "86ad491c-c840-45d4-8788-4d77bbdc745f"
    monkeypatch.setattr(server, "TEMP_DIR", tmp_path)
    monkeypatch.setattr(server.uuid, "uuid4", lambda: request_id)
    monkeypatch.setattr(server, "API_TOKEN", None)
    captured = {}

    class Process:
        returncode = None
        pid = 42

        def __init__(self):
            self.stdout = server.asyncio.StreamReader()
            self.stdout.feed_eof()

        async def wait(self):
            Path(captured["command"][4]).with_suffix(".mp4").write_bytes(b"video")
            self.returncode = 0

    async def create_process(*command, **_kwargs):
        captured["command"] = command
        return Process()

    monkeypatch.setattr(server.asyncio, "create_subprocess_exec", create_process)

    response = TestClient(server.app).post(
        "/render",
        files={"replay": ("battle.wowsreplay", b"replay-data")},
    )

    assert response.status_code == 200
    assert response.content == b"video"
    assert captured["command"][5:] == (
        "--fps",
        "60",
        "--speed",
        "15.0",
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
        "--no-builds",
        "--no-report",
    )
    assert not (tmp_path / request_id).exists()


@pytest.mark.asyncio
async def test_render_uses_private_request_directory(
    monkeypatch, tmp_path: Path, capsys
):
    request_id = "6b050938-d99c-4a85-86c7-6238a1278b91"
    monkeypatch.setattr(server, "TEMP_DIR", tmp_path)
    monkeypatch.setattr(server.uuid, "uuid4", lambda: request_id)
    monkeypatch.setattr(server, "API_TOKEN", None)

    captured = {}

    class Process:
        returncode = None
        pid = 42

        def __init__(self):
            self.stdout = server.asyncio.StreamReader()
            self.stdout.feed_data(
                b"\r 50%|#####     | 5/10 [00:01<00:01, 5.00it/s]"
            )
            self.stdout.feed_eof()

        async def wait(self):
            Path(captured["command"][4]).with_suffix(".mp4").write_bytes(b"video")
            self.returncode = 0

    async def create_process(*command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        return Process()

    monkeypatch.setattr(server.asyncio, "create_subprocess_exec", create_process)
    replay = UploadFile(
        file=BytesIO(b"replay-data"), filename="client-id_battle.wowsreplay"
    )
    background_tasks = BackgroundTasks()

    response = await server.render_replay(
        background_tasks,
        replay,
        fps=30,
        speed=15,
        resolution="1360x850",
        quality=7,
        interpolation="duplicate",
        codec="h265",
        encoder="vaapi",
        authorization=None,
        content_length=None,
    )

    request_dir = tmp_path / request_id
    assert Path(response.path) == request_dir / "input.mp4"
    terminal_output = capsys.readouterr().err
    assert "[render:6b050938]" in terminal_output
    assert "50%" in terminal_output
    assert "5.00it/s" in terminal_output
    assert captured["kwargs"]["stdout"] == server.asyncio.subprocess.PIPE
    assert captured["command"][4] == str(request_dir / "input.wowsreplay")
    assert captured["command"][5:] == (
        "--fps",
        "30",
        "--speed",
        "15",
        "--resolution",
        "1360x850",
        "--quality",
        "7",
        "--interpolation",
        "duplicate",
        "--codec",
        "h265",
        "--encoder",
        "vaapi",
        "--no-builds",
        "--no-report",
    )
    assert (request_dir / "input.wowsreplay").read_bytes() == b"replay-data"

    await background_tasks()
    assert not request_dir.exists()


@pytest.mark.asyncio
async def test_cancelled_render_terminates_and_cleans(monkeypatch, tmp_path: Path):
    request_id = "2f3285fb-feb8-458a-a998-fd4fe51e041c"
    monkeypatch.setattr(server, "TEMP_DIR", tmp_path)
    monkeypatch.setattr(server.uuid, "uuid4", lambda: request_id)
    monkeypatch.setattr(server, "API_TOKEN", None)

    class Process:
        returncode = None
        pid = 42

        def __init__(self):
            self.stdout = server.asyncio.StreamReader()
            self.stdout.feed_eof()

        async def wait(self):
            raise asyncio.CancelledError

    async def create_process(*_args, **_kwargs):
        return Process()

    terminated = []

    async def terminate(process):
        terminated.append(process.pid)
        process.returncode = -9

    monkeypatch.setattr(server.asyncio, "create_subprocess_exec", create_process)
    monkeypatch.setattr(server, "terminate_process_tree", terminate)
    replay = UploadFile(file=BytesIO(b"replay-data"), filename="battle.wowsreplay")

    with pytest.raises(asyncio.CancelledError):
        await server.render_replay(
            BackgroundTasks(),
            replay,
            fps=60,
            speed=15,
            resolution="1920x1080",
            quality=8,
            interpolation="native",
            codec="h264",
            encoder="auto",
            authorization=None,
            content_length=None,
        )

    assert terminated == [42]
    assert not (tmp_path / request_id).exists()


@pytest.mark.parametrize(
    ("options", "detail"),
    [
        (
            (15, 30, "1920x1080", 8, "native", "h264", "auto"),
            "at least speed",
        ),
        (
            (60, 15, "1024x1024", 8, "native", "h264", "auto"),
            "between 1.55 and 2.40",
        ),
        (
            (60, 15, "2560x900", 8, "native", "h264", "auto"),
            "between 1.55 and 2.40",
        ),
        (
            (60, 15, "1920x1080", 11, "native", "h264", "auto"),
            "between 1 and 10",
        ),
        ((60, 15, "1920x1080", 8, "native", "vp9", "auto"), "codec"),
        (
            (60, 15, "1920x1080", 8, "native", "h264", "videotoolbox"),
            "encoder",
        ),
    ],
)
def test_render_option_validation(options, detail):
    with pytest.raises(HTTPException) as exc_info:
        server.build_render_options(*options)

    assert exc_info.value.status_code == 422
    assert detail in exc_info.value.detail


@pytest.mark.parametrize("resolution", ["1920x1080", "1920x1200", "1360x850"])
def test_build_render_options_accepts_supported_aspect_ratios(resolution: str):
    options = server.build_render_options(
        60, 15, resolution, 8, "native", "h264", "auto"
    )
    assert options[options.index("--resolution") + 1] == resolution
    assert "--no-builds" in options


def test_report_endpoint_success(monkeypatch, tmp_path: Path):
    request_id = "550e8400-e29b-41d4-a716-446655440000"
    monkeypatch.setattr(server, "TEMP_DIR", tmp_path)
    monkeypatch.setattr(server.uuid, "uuid4", lambda: request_id)
    monkeypatch.setattr(server, "API_TOKEN", None)
    captured = {}

    class Process:
        returncode = None
        pid = 42

        def __init__(self):
            self.stdout = server.asyncio.StreamReader()
            self.stdout.feed_eof()

        async def wait(self):
            # 模拟生成 input-report.png
            (tmp_path / request_id / "input-report.png").write_bytes(b"report-png-data")
            self.returncode = 0

    async def create_process(*command, **_kwargs):
        captured["command"] = command
        return Process()

    monkeypatch.setattr(server.asyncio, "create_subprocess_exec", create_process)

    response = TestClient(server.app).post(
        "/report",
        files={"replay": ("battle.wowsreplay", b"replay-data")},
    )

    assert response.status_code == 200
    assert response.content == b"report-png-data"
    assert response.headers["content-type"] == "image/png"
    assert captured["command"][-3:] == (
        "--report-only",
        "--report-path",
        str(tmp_path / request_id / "input-report.png"),
    )
    assert not (tmp_path / request_id).exists()


def test_report_endpoint_rejects_non_replay():
    response = TestClient(server.app).post(
        "/report",
        files={"replay": ("battle.txt", b"not-a-replay")},
    )
    assert response.status_code == 400
    assert "Invalid file extension" in response.json()["detail"]


def test_build_render_options_toggles_no_report_flag():
    opts_skip = server.build_render_options(
        60, 15, "1920x1080", 8, "native", "h264", "auto", no_report=True
    )
    opts_with_report = server.build_render_options(
        60, 15, "1920x1080", 8, "native", "h264", "auto", no_report=False
    )
    assert "--no-builds" in opts_skip
    assert "--no-builds" in opts_with_report
    assert "--no-report" in opts_skip
    assert "--no-report" not in opts_with_report


