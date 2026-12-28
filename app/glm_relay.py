"""Small local gateway for sharing the configured GLM video quota.

The GLM API key stays on the computer running this process. Clients receive a
separate relay token and never see the upstream key. The gateway is deliberately
limited to image-to-video requests for the allowlisted CogVideoX model.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen


DEFAULT_BASE = "https://open.bigmodel.cn/api/paas/v4"
DEFAULT_MODEL = "cogvideox-flash"
ALLOWED_SIZES = {
    "720x480", "1024x1024", "1280x960", "960x1280", "1920x1080",
    "1080x1920", "2048x1080", "3840x2160",
}
DATA_IMAGE_RE = re.compile(r"^data:(image/(?:png|jpe?g|webp));base64,([A-Za-z0-9+/=\s]+)$", re.I)
MAX_BODY = 8 * 1024 * 1024
MAX_IMAGE = 5 * 1024 * 1024


def _env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key and key not in os.environ:
            values[key] = value
    return values


def _setting(name: str, loaded: dict[str, str], default: str = "") -> str:
    return os.environ.get(name, loaded.get(name, default)).strip()


def _safe_base(value: str) -> str:
    parsed = urlparse(value.rstrip("/"))
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("GLM_BASE_URL 必须是没有查询参数的 HTTPS 地址。")
    if not (parsed.hostname or "").lower().endswith("bigmodel.cn"):
        raise ValueError("GLM_BASE_URL 只允许 open.bigmodel.cn 或其子域名。")
    return value.rstrip("/")


def _json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class RelayState:
    def __init__(self, loaded: dict[str, str]):
        self.api_key = _setting("GLM_API_KEY", loaded)
        self.relay_token = _setting("GLM_RELAY_TOKEN", loaded)
        self.base_url = _safe_base(_setting("GLM_BASE_URL", loaded, DEFAULT_BASE))
        self.model = _setting("GLM_MODEL", loaded, DEFAULT_MODEL) or DEFAULT_MODEL
        self.allowed_models = {
            item.strip() for item in _setting("GLM_ALLOWED_MODELS", loaded, self.model).split(",") if item.strip()
        }
        self.allowed_models.add(self.model)
        self.max_requests = max(1, int(_setting("GLM_RELAY_MAX_REQUESTS_PER_DAY", loaded, "20")))
        self.origin = _setting("GLM_RELAY_ORIGIN", loaded)
        self.lock = threading.Lock()
        self.day = time.strftime("%Y-%m-%d")
        self.counts: dict[str, int] = {}

    def ready(self) -> bool:
        return bool(self.api_key and self.relay_token)

    def check_token(self, headers: Any) -> bool:
        value = headers.get("Authorization", "")
        return secrets.compare_digest(value, f"Bearer {self.relay_token}") if self.relay_token else False

    def consume(self, client: str) -> bool:
        today = time.strftime("%Y-%m-%d")
        with self.lock:
            if today != self.day:
                self.day, self.counts = today, {}
            used = self.counts.get(client, 0)
            if used >= self.max_requests:
                return False
            self.counts[client] = used + 1
            return True


def _decode_image(value: Any) -> tuple[str, str]:
    if not isinstance(value, str):
        raise ValueError("image_url 必须是 data:image/...;base64,... 格式。")
    match = DATA_IMAGE_RE.fullmatch(value.strip())
    if not match:
        raise ValueError("首帧只接受 PNG、JPEG 或 WebP 的 Base64 data URL。")
    try:
        raw = base64.b64decode(re.sub(r"\s+", "", match.group(2)), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("首帧 Base64 无效。") from exc
    if not raw or len(raw) > MAX_IMAGE:
        raise ValueError("首帧不能超过 5 MB。")
    return value, match.group(1).lower().replace("image/jpg", "image/jpeg")


def _upstream(state: RelayState, path: str, *, method: str = "GET", payload: Any | None = None) -> tuple[int, Any]:
    body = None if payload is None else _json_bytes(payload)
    request = Request(
        state.base_url + path,
        data=body,
        method=method,
        headers={"Authorization": f"Bearer {state.api_key}", "Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=60) as response:
            raw = response.read(4 * 1024 * 1024)
            return response.status, json.loads(raw.decode("utf-8"))
    except HTTPError as exc:
        # The upstream response may contain account details. Return only a short,
        # generic message to the caller and keep the full body out of logs.
        return exc.code, {"error": {"message": "GLM 上游请求失败。", "status": exc.code}}
    except (URLError, TimeoutError, OSError):
        return 502, {"error": {"message": "无法连接 GLM 上游。", "status": 502}}
    except (UnicodeError, json.JSONDecodeError):
        return 502, {"error": {"message": "GLM 返回了无法读取的响应。", "status": 502}}


class Handler(BaseHTTPRequestHandler):
    server_version = "PhotoMotionGLMRelay/1.0"
    state: RelayState

    def log_message(self, fmt: str, *args: Any) -> None:
        # Never print Authorization headers, prompts, images, or upstream URLs.
        print(f"[relay] {self.address_string()} {fmt % args}")

    def _headers(self, content_type: str = "application/json; charset=utf-8") -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        origin = self.state.origin
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def _send(self, code: int, payload: Any) -> None:
        body = _json_bytes(payload)
        self.send_response(code)
        self._headers()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > MAX_BODY:
            raise ValueError("请求体必须在 1 字节到 8 MB 之间。")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("请求体必须是 JSON 对象。")
        return data

    def _auth(self) -> bool:
        if self.state.check_token(self.headers):
            return True
        self._send(401, {"error": {"message": "缺少或无效的网关令牌。"}})
        return False

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._headers()
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-Request-Id")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send(200, {"ok": True, "configured": self.state.ready(), "model": self.state.model})
            return
        if not self._auth():
            return
        if self.path == "/v1/models":
            self._send(200, {"data": [{"id": model, "type": "video", "image_to_video": True} for model in sorted(self.state.allowed_models)]})
            return
        prefix = "/v1/video/status/"
        if self.path.startswith(prefix):
            task_id = self.path[len(prefix):].strip("/")
            if not task_id or len(task_id) > 160 or not re.fullmatch(r"[A-Za-z0-9._:-]+", task_id):
                self._send(400, {"error": {"message": "任务编号无效。"}})
                return
            code, payload = _upstream(self.state, "/async-result/" + quote(task_id, safe=""))
            self._send(code, {"id": task_id, "status": payload.get("task_status", "UNKNOWN"), "video_result": payload.get("video_result", [])})
            return
        self._send(404, {"error": {"message": "没有这个网关接口。"}})

    def do_POST(self) -> None:
        if not self._auth():
            return
        if self.path != "/v1/video/generate":
            self._send(404, {"error": {"message": "没有这个网关接口。"}})
            return
        try:
            data = self._read()
            model = str(data.get("model") or self.state.model).strip()
            if model not in self.state.allowed_models:
                raise ValueError("当前网关不允许这个模型。")
            prompt = str(data.get("prompt") or "").strip()
            if len(prompt) > 512:
                raise ValueError("提示词不能超过 512 个字符。")
            image_url, _mime = _decode_image(data.get("image_url"))
            size = str(data.get("size") or "960x1280").strip()
            if size not in ALLOWED_SIZES:
                raise ValueError("视频画幅不在智谱允许的列表中。")
            client = self.client_address[0]
            if not self.state.consume(client):
                self._send(429, {"error": {"message": "已达到本机今日生成上限。"}})
                return
            payload: dict[str, Any] = {"model": model, "image_url": image_url, "size": size, "watermark_enabled": False}
            if prompt:
                payload["prompt"] = prompt
            code, upstream = _upstream(self.state, "/videos/generations", method="POST", payload=payload)
            task_id = upstream.get("id") if isinstance(upstream, dict) else None
            if code >= 400 or not isinstance(task_id, str) or not task_id:
                self._send(502 if code < 400 else code, {"error": {"message": "GLM 未返回可跟踪的任务编号。"}})
                return
            self._send(202, {"id": task_id, "status": "PROCESSING", "model": model})
        except (ValueError, UnicodeError, json.JSONDecodeError) as exc:
            self._send(400, {"error": {"message": str(exc)}})


def main() -> int:
    parser = argparse.ArgumentParser(description="本地 GLM 图生视频网关")
    parser.add_argument("--env", type=Path, default=Path(".env.relay"), help="本地配置文件路径")
    parser.add_argument("--host", default=None, help="监听地址，默认读取 GLM_RELAY_HOST 或 127.0.0.1")
    parser.add_argument("--port", type=int, default=None, help="监听端口，默认读取 GLM_RELAY_PORT 或 8787")
    args = parser.parse_args()
    loaded = _env_file(args.env)
    state = RelayState(loaded)
    if not state.api_key:
        raise SystemExit("缺少 GLM_API_KEY。请复制 .env.relay.example 为 .env.relay 后填写。")
    if not state.relay_token or len(state.relay_token) < 24:
        raise SystemExit("GLM_RELAY_TOKEN 至少需要 24 个字符。")
    host = args.host or _setting("GLM_RELAY_HOST", loaded, "127.0.0.1")
    port = args.port or int(_setting("GLM_RELAY_PORT", loaded, "8787"))
    Handler.state = state
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"本地 GLM 网关已启动: http://{host}:{port}")
    print(f"模型: {state.model}，每日每个来源地址最多 {state.max_requests} 条")
    print("按 Ctrl+C 停止。不会打印 GLM Key、提示词或图片内容。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
