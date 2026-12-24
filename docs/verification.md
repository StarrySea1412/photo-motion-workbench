# 接入与复核

## 无模型复核

默认入口为 `python -B -X utf8 app/server.py --offline --showcase`。运行前先按根目录 README 准备 Python 环境。没有深度权重时使用整图轻推，已有视频可直接参与剪辑。网页的历史样片中也有分层版本，查看这些文件不需要加载模型。

1. 在「成片」切换两款商品，点任意缩略图跳转到对应画面。点「查看原图」检查商品细节。
2. 在「同帧对照」检查戒指的手部运动与瓶底字样。画面中的数据仅用于这两款虚构样片。
3. 在「批量流程」保存动作包，或从 [展厅示例](../展厅/example.zip) 解压到独立目录。在该目录执行下方命令。校验程序只用标准库，默认不连接 ComfyUI。

```powershell
python -B -X utf8 queue_comfy.py 05
python -B -X utf8 queue_comfy.py 06
```

05 使用彩色示范片，06 使用轮廓片。清单记录参考图、动作片、工作流、帧率与 SHA-256。校验会检查输入端口是否真正连接。替换素材后需要重新导出。指定 `--check` 会查询本机 ComfyUI 节点，指定 `--run` 才会入队。模型及其使用条件需单独确认。

## 可选画境接入

仅在已有 Node.js、画境项目及获授权的渠道时使用。设置当前进程的 `AIS_ROOT` 指向画境项目目录。需要生图时，将 `AIS_IMAGE_BASE_URL` 设为与画境中唯一启用的 `image-2.6` 渠道一致的 HTTPS 服务地址，不要在地址中放用户名、密钥、查询或片段。密钥由画境保存。

使用 `python -B -X utf8 app/server.py` 启动制作端。检查渠道后，先预览本机计划并核对目标主机、费用和授权，再决定是否提交。图生视频对应智谱 CogVideoX-Flash 单图加提示词入口。画境接口与双输入动作参考包各自独立。接入其他模型需要另做适配与验证。

## 复现演示短片

请在独立克隆内操作。除运行依赖外，需要 FFmpeg、FFprobe 和 Windows 字体。可用 `FFMPEG`、`FFPROBE` 指定程序路径。以下顺序从已修复的虚构样片和配乐源码导出两条商品片及横版演示。

```powershell
python -B -X utf8 scripts/score.py
python -B -X utf8 scripts/film.py
python -B -X utf8 scripts/qc.py
python -B -X utf8 scripts/pitch.py
python -B -X utf8 scripts/qc.py demo
```

结果位于 `本机复核/`，质检抽帧和音频临时文件位于 `scripts/`。要更新展厅素材，可再运行 `scripts/media.py` 和 `scripts/offline.py`。前者会改写仓库内的展厅文件。不同编码器版本可能产生不同字节。单页 PDF 另需 ReportLab、pypdf 和脚本列出的字体。

本机缓存、导出、提交记录、待处理照片和私有配置默认被 Git 忽略。新素材请放在「待处理」或工作目录之外，避免覆盖已跟踪的示例文件。
