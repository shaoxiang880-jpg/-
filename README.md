# 屏译开关 Prototype

一个屏幕翻译桌面应用项目。当前包含两部分：Web 交互原型，以及可运行的 macOS 原生 MVP。

macOS 原生版已经可以打开应用后，在任意页面长按 `Cmd + Shift + E` 触发屏幕 OCR 和翻译浮层。首次使用需要授权屏幕录制和辅助功能权限，并填写 OpenAI 兼容接口的 API Key。

## macOS App

```bash
native/ScreenTranslator/build/ScreenTranslator.app
native/ScreenTranslator/build/ScreenTranslator-macOS.zip
```

使用说明见 `native/ScreenTranslator/README.md`。

## Web 原型

```bash
npm install
npm run dev
```

Web 原型只用于验证交互，不读取真实桌面屏幕。

## 当前交付

- React/Vite/TypeScript 可运行原型
- 长按模式：按住空格键或界面按钮显示翻译浮层
- 常驻模式：持续显示翻译浮层
- 目标语言：中文、日文、韩文
- 连接开关、快捷键选择、模拟 OCR 指标
- macOS 原生菜单栏 app
- 主屏截图、Vision OCR、OpenAI 兼容翻译接口、透明浮层
- 产品文档：`docs/PRD.md`、`docs/competitors.md`、`docs/roadmap.md`

## 验收标准

- 页面打开后第一屏就是可操作工作台
- 连接开启时，长按空格键出现翻译浮层，松开后消失
- 常驻模式下浮层持续显示
- 切换目标语言后，浮层文案同步切换
- `npm run build` 可以通过
