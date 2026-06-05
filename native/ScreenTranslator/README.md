# 屏译开关 macOS 原生版

这是可运行的 macOS MVP。打开应用后，菜单栏会出现“屏译”，默认长按 `Cmd + Shift + E` 触发屏幕翻译浮层。

## 使用方式

1. 打开 `build/ScreenTranslator.app`。
2. 在设置窗口填入 OpenAI 兼容接口的 API Key。
3. 确认 API URL、模型和目标语言。
4. 在系统设置里允许屏幕录制和辅助功能权限。
5. 到任意网页、PDF、应用页面，长按 `Cmd + Shift + E`。
6. 松开快捷键后，翻译浮层消失。

## 当前能力

- 菜单栏常驻。
- ScreenCaptureKit 主屏幕截图。
- Vision OCR 识别英文文本块。
- OpenAI compatible Chat Completions 翻译接口。
- 透明置顶浮层显示翻译。
- 全局 `Cmd + Shift + E` 长按触发。
- 设置窗口保存 API Key、API URL、模型和目标语言。

## 当前边界

- 首版只按主屏幕坐标绘制，多屏幕还需要下一版增强。
- 默认快捷键暂时固定为 `Cmd + Shift + E`。
- 未填写 API Key 时，只会提示“未配置 API Key”。
- 当前是本地 ad-hoc 签名，未做 Apple notarization。

## 安全说明

- 不要把 API Key、`.env`、证书、签名私钥提交到 Git。
- API Key 存在本机 `UserDefaults`，不会写入项目文件。
- 仓库默认忽略 `native/ScreenTranslator/build/`，避免把本地构建产物和压缩包提交上去。

## 构建

```bash
./build.sh
```

构建产物：

```text
build/ScreenTranslator.app
build/ScreenTranslator-macOS.zip
```
