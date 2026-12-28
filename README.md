# 微动工坊 · Photo Motion Workbench

把商品照片整理成竖版短片。单张图可以做轻推循环，三张图可以按穿搭、手部近景和单品剪成一条。已有举杯、转腕等动作视频时，也可以用它做第一镜。

[26 秒项目演示](docs/demo.mp4) · [一页项目简报](docs/project.pdf) · [镜头表](scripts/片单.md) · [开源方案实测](docs/research.md)

| 窗边的橙花 · 10 秒 | 树影里的身体油 · 6 秒 |
| :---: | :---: |
| [<img src="展厅/ring-poster.jpg" width="295" alt="佩戴橙花串珠戒指的手部特写">](展厅/ring.mp4) | [<img src="展厅/oil-poster.jpg" width="295" alt="手持琥珀色身体油瓶">](展厅/oil.mp4) |
| [查看四镜头成片](展厅/ring.mp4) · [三段动作对照](展厅/takes.mp4) | [查看手持成片](展厅/oil.mp4) · [瓶身小字修复前后](展厅/print.mp4) |

## 先看效果

克隆或完整解压项目，双击根目录的 **先看效果.html** 即可看原图和视频。要演示镜头跳转、同帧对照和批量流程，运行以下命令生成一份内嵌媒体的独立网页。此步骤只用 Python 标准库。

```powershell
python -B -X utf8 scripts/offline.py
```

用浏览器打开 `本机复核/02_项目汇报/02_微动工坊_离线演示.html`。这份文件可以单独复制到其他电脑。

## 启动制作端

在 Windows 和 Python 3.13 下验证。用独立环境安装四个运行依赖后，双击 **启动微动工坊.cmd**，或在项目根目录执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -X utf8 app/server.py --offline --showcase
```

浏览器会打开本机随机端口。可在页面底部选择「进入工坊」或「交给 Codex 剪辑」。按 Ctrl+C 结束服务。离线入口仅监听 `127.0.0.1`，禁用画境提交与本机深度推理。

## 让其他人使用你的 GLM 图生视频额度

项目提供了一个本地网关。它把真实 `GLM_API_KEY` 留在你的电脑上，其他人只拿到单独的网关令牌。配置和局域网、Tailscale 私网使用方式见 [docs/本地共享GLM网关.md](docs/本地共享GLM网关.md)。

```text
复制 .env.relay.example 为 .env.relay → 填写本机 Key 和网关令牌 → 双击 启动本地GLM网关.cmd
```

网关默认只监听 `127.0.0.1`，不会自动暴露到公网。电脑关机或网关停止后，其他人无法继续调用，这是本地方案的预期行为。

| 想做什么 | 操作 |
| --- | --- |
| 一张照片试做 | 进入「快速制作」，放入照片，生成 3 秒循环 MP4 和 GIF |
| 批量处理单图 | 将照片放入 `待处理/`，运行 **一键批量导出.cmd**。成片和结果清单写入 `导出/` |
| 按款剪辑 | 同一款使用相同前缀，如 `A_穿搭.jpg`、`A_近景.jpg`、`A_单品.jpg`。也可以用 `A_动作.mp4` 替换第一镜 |
| 一段动作配多张图 | 在「动作参考」导入佩戴图和授权视频，导出两套 ComfyUI 工作流与 `motion_inputs.json`，可逐项核对图、视频、帧率与文件校验值 |
| 看图、分镜和返工 | 进入「交给 Codex」，准备任务单后由操作者选择是否发送。具体步骤见 [操作说明](交给Codex.md) |

## 结果与限制

示例商品和人物均为虚构。举杯、放杯和转腕的动作来自此前的 CogVideoX-Flash 试片。工坊在本机做剪辑、包装文字校正、局部跟踪、配乐和导出。单张照片的轻推保留原有姿势。示例修复参数针对这两款商品，换商品时应重新检查遮挡、印字与手指接触。

仓库不含模型权重、密钥、运行环境或私人任务。彩色动作和轮廓控制两条路线已验证输入及工作流连接，尚未运行 Wan 推理。需要外部生成时，先阅读 [接入与复核说明](docs/verification.md)。使用他人素材前请确认授权，保留必要的 AI 标识。

## 验证

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -v
```

测试使用临时目录，覆盖批量配对、动作连线、媒体播放、离线剪辑与任务返工。无须连接外部生成服务。源码位于 [app](app)，工作流模板位于 [开源工作流](开源工作流)，剪辑与复核脚本位于 [scripts](scripts)。

原创工坊代码采用 [MIT 许可](LICENSE)。模板保留[上游许可](许可/Comfy-Workflow-Templates-MIT.txt)。样片、示例数据、第三方组件和模型权重不在代码许可范围内。
