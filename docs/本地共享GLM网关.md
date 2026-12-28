# 本地共享 GLM 网关

这个网关把智谱 Key 留在你的电脑上。其他人只拿到网关令牌，不能看到 GLM Key。

## 第一次配置

1. 复制 `.env.relay.example` 为 `.env.relay`。
2. 填写 `GLM_API_KEY`。
3. 把 `GLM_RELAY_TOKEN` 改成至少 24 位的随机字符串。
4. 保持 `GLM_MODEL=cogvideox-flash`，先不要加入其他模型。
5. 双击 `启动本地GLM网关.cmd`。
6. 浏览器访问 `http://127.0.0.1:8787/health`，看到 `"ok": true` 即表示本机网关已启动。

## 给同一局域网的人使用

把 `GLM_RELAY_HOST` 改为 `0.0.0.0`，在 Windows 防火墙中只允许可信局域网访问 8787 端口。其他人使用你电脑的局域网地址访问，例如 `http://192.168.1.20:8787`。

## 给远程的少数成员使用

建议使用 Tailscale 组建私有网络。你的电脑继续运行网关，成员加入同一 tailnet 后，使用你的 Tailscale 地址访问 8787 端口。不要把端口直接暴露到公网。

如果使用 Tailscale 地址，配置可以写成：

```text
GLM_RELAY_HOST=0.0.0.0
GLM_RELAY_ORIGIN=http://你的工坊地址
```

Windows 防火墙仍应只允许 Tailscale 网卡或可信网段访问该端口。

## 客户端接口

所有接口都要带：

```text
Authorization: Bearer 你的GLM_RELAY_TOKEN
```

健康检查不需要令牌：

```text
GET /health
```

模型目录：

```text
GET /v1/models
```

提交图生视频。`image_url` 使用 PNG、JPEG 或 WebP 的 Base64 data URL，最大 5 MB：

```json
POST /v1/video/generate
{
  "model": "cogvideox-flash",
  "prompt": "手腕轻微转动，拇指自然松开，商品包装保持清晰",
  "size": "960x1280",
  "image_url": "data:image/jpeg;base64,..."
}
```

查询任务：

```text
GET /v1/video/status/{任务编号}
```

## 安全边界

- `.env.relay` 不得提交 Git。
- 不要把 GLM Key 放入前端代码、浏览器 Local Storage 或聊天消息。
- 网关默认只监听 `127.0.0.1`。
- 网关只允许 `cogvideox-flash`，并限制首帧大小、提示词长度、画幅和每日次数。
- 网关日志不会打印 Key、提示词、图片或上游响应正文。
- 电脑关机或网关停止后，其他人就不能使用，这是本地方案的正常行为。
