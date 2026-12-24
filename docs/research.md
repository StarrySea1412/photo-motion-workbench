# 从参考动作到批量试片

## 分开检查商品和动作

三条戒指试片均来自此前的智谱 CogVideoX-Flash。两次举杯虽然看起来都喝到了咖啡，第一段主要是低头，第二段才有明显的手部上移。按橙色花饰重心估算，两条 1280 像素高的原片从首帧到 3.38 秒分别上移约 10 和 324 像素。第三段从嘴边开始续拍，用来收尾。色彩阈值是为此例选择的，位移无法替代看手指和杯子的接触是否自然。

瓶身试验按原照片的三行文字区域处理，头两行用于定位，容量行单独评估。逐帧对齐后取容量字样的高频亮笔画，与原照片做相关性比对。189 帧的中位数从 0.502 提升至 0.996。同一张照片既用于回贴又用于比对，该值只描述这款瓶子的原图字形复现程度。实拍产品、遮挡或大幅转腕需要另测。

## 公开资料与实际进度

下表提供查阅入口。工作流和输入已检查，不代表跑过相应的生成模型。

| 方案 | 本项目中的用途 | 验证边界 |
| --- | --- | --- |
| [Wan-Animate-2](https://github.com/Wan-Video/Wan-Animate-2) 与 [ComfyUI 模板](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/video_wan_animate2_distilled.json) | 用彩色举杯动作驱动佩戴图 | 对应 05，先验证手臂动作。首饰一致性待实测 |
| [VACE](https://github.com/ali-vilab/VACE) | 用动作轮廓约束手和杯沿 | 对应 06，样例轮廓能显示杯子和袖口，细小花饰的线条不足 |
| [Wan-Move](https://github.com/ali-vilab/Wan-Move) | 以坐标控制瓶身运动 | 准备了 6 点、81 帧坐标。六点来自同一个瓶面变换，没有单独追踪手指 |
| [Wan2.2](https://github.com/Wan-Video/Wan2.2) | 单图加提示词的对照路线 | 04 仅为工作流，对照样片使用此前智谱片 |
| [Openfield](https://github.com/AIPowerGrid/openfield) | 将产品加入已有动作片 | 仅核对公开文档中的 Add an object 测试功能，复杂遮挡需另验 |
| [ClipForge MCP](https://github.com/xixihhhh/clipforge/tree/main/mcp) | 批次和审片工具设计参考 | 仅作调研。[商品替换示例](https://github.com/xixihhhh/clipforge/blob/main/workflows/comfyui/product-swap-vace-i2v.json) 在调研时把 control_video 接到了 LoadImage。工坊增加了对真实视频连线的检查 |

## 下一轮对照

采用同一张佩戴图、相近视角、同一段授权示范和统一评审标准，比较单图、彩色动作与轮廓三条路线。先逐条检查动作节奏、商品形状、遮挡、手指接触和裁切，剔除商品变化或明显穿模的片段。再更换款式、重复多次，记录通过率、耗时、返工和成本。将全部生成、失败重试、修复与复核成本除以合格片数。没有合格片时报告零通过。

开源代码、模型权重和托管服务的使用条件各自独立。尚未得出哪个模型最优或托管成本最低的结论。
