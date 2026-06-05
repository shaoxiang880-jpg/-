# 竞品拆解

日期：2026-06-05

## 直接相关

| 产品 | 平台 | 能力 | 对本项目的启发 |
| --- | --- | --- | --- |
| Translay | macOS | 屏幕覆盖翻译、实时翻译模式 | 说明“overlay 翻译”已有需求和市场 |
| Translo | macOS | 区域监控、悬停翻译、半透明浮层、全局快捷键 | 说明 macOS 侧可以做更强的实时屏幕翻译 |
| Bob | macOS | 划词、截图 OCR、翻译 | 稳定工具型体验，但不是长按全屏浮层 |
| Easydict | macOS | 开源翻译、OCR、快捷键 | 可参考本地翻译工具的信息架构 |
| Thaluna | Windows | 游戏/视频 OCR 翻译浮层 | 说明动态画面和低打扰浮层是明确场景 |

## 差异化方向

本项目不把重点放在“截图翻译”，而是放在热键触发的瞬时覆盖体验：

- 长按即翻译，松开即恢复。
- 不复制粘贴，不改动原屏幕。
- 自动识别英文文本块，而不是要求用户框选区域。
- 面向 AI 工具、英文软件、网页、PDF 的日常阅读场景。
- 首版优先做轻、快、低打扰。

## 可参考链接

- Translay：https://translay.com/
- Translo App Store：https://apps.apple.com/us/app/translo-screen-translate/id6761548322?mt=12
- Bob：https://bobtranslate.com/
- Easydict：https://github.com/tisfeng/Easydict
- Thaluna：https://thaluna.app/
- Apple ScreenCaptureKit：https://developer.apple.com/documentation/screencapturekit
- Apple Vision OCR：https://developer.apple.com/documentation/vision/recognizing-text-in-images
- Apple Translation framework：https://developer.apple.com/documentation/translation

## 产品判断

这不是一个“没人做过”的方向。可做的原因在于交互颗粒度更细：把翻译从一次性截图结果变成可随时开关的阅读辅助层。真正难点不是翻译本身，而是系统级权限、OCR 定位、浮层性能和延迟控制。
