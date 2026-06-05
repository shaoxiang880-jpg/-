import { useCallback, useEffect, useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import {
  Activity,
  CheckCircle2,
  Cpu,
  Eye,
  Keyboard,
  Languages,
  MousePointer2,
  Power,
  Radio,
  ScanLine,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  TimerReset,
  Zap,
} from 'lucide-react'
import './App.css'

type Mode = 'hold' | 'always'
type LanguageCode = 'zh-CN' | 'ja-JP' | 'ko-KR'
type TranslationEngine = 'fast' | 'balanced' | 'private'

type Shortcut = {
  label: string
  code: string
  altKey: boolean
  ctrlKey: boolean
  metaKey: boolean
  shiftKey: boolean
}

type TextBlock = {
  id: number
  source: string
  confidence: number
  x: string
  y: string
  width: string
  translations: Record<LanguageCode, string>
}

const languages: Array<{
  code: LanguageCode
  label: string
  detail: string
}> = [
  { code: 'zh-CN', label: '中文', detail: '简体中文' },
  { code: 'ja-JP', label: '日本語', detail: '日语' },
  { code: 'ko-KR', label: '한국어', detail: '韩语' },
]

const shortcutPresets: Shortcut[] = [
  {
    label: 'Space',
    code: 'Space',
    altKey: false,
    ctrlKey: false,
    metaKey: false,
    shiftKey: false,
  },
  {
    label: 'Option + Space',
    code: 'Space',
    altKey: true,
    ctrlKey: false,
    metaKey: false,
    shiftKey: false,
  },
  {
    label: 'Cmd + Shift + E',
    code: 'KeyE',
    altKey: false,
    ctrlKey: false,
    metaKey: true,
    shiftKey: true,
  },
]

const translationEngines: Array<{
  id: TranslationEngine
  label: string
  detail: string
}> = [
  { id: 'fast', label: '极速', detail: '低延迟优先' },
  { id: 'balanced', label: '均衡', detail: '质量和速度平衡' },
  { id: 'private', label: '隐私', detail: '本地优先' },
]

function isSameShortcut(first: Shortcut, second: Shortcut) {
  return (
    first.code === second.code &&
    first.altKey === second.altKey &&
    first.ctrlKey === second.ctrlKey &&
    first.metaKey === second.metaKey &&
    first.shiftKey === second.shiftKey
  )
}

function isShortcutPressed(event: KeyboardEvent, shortcut: Shortcut) {
  return (
    event.code === shortcut.code &&
    event.altKey === shortcut.altKey &&
    event.ctrlKey === shortcut.ctrlKey &&
    event.metaKey === shortcut.metaKey &&
    event.shiftKey === shortcut.shiftKey
  )
}

function isShortcutReleased(event: KeyboardEvent, shortcut: Shortcut) {
  return (
    event.code === shortcut.code ||
    (shortcut.altKey && event.code.startsWith('Alt')) ||
    (shortcut.ctrlKey && event.code.startsWith('Control')) ||
    (shortcut.metaKey && event.code.startsWith('Meta')) ||
    (shortcut.shiftKey && event.code.startsWith('Shift'))
  )
}

function formatShortcutKey(event: KeyboardEvent) {
  if (event.code === 'Space') return 'Space'
  if (event.code.startsWith('Key')) return event.code.replace('Key', '')
  if (event.code.startsWith('Digit')) return event.code.replace('Digit', '')
  if (event.key.length === 1) return event.key.toUpperCase()
  return event.key
}

function isModifierOnly(event: KeyboardEvent) {
  return ['Alt', 'Control', 'Meta', 'Shift'].includes(event.key)
}

function shortcutFromEvent(event: KeyboardEvent): Shortcut | null {
  if (isModifierOnly(event)) return null

  const key = formatShortcutKey(event)
  const parts = [
    event.metaKey ? 'Cmd' : '',
    event.ctrlKey ? 'Ctrl' : '',
    event.altKey ? 'Option' : '',
    event.shiftKey ? 'Shift' : '',
    key,
  ].filter(Boolean)

  return {
    label: parts.join(' + '),
    code: event.code,
    altKey: event.altKey,
    ctrlKey: event.ctrlKey,
    metaKey: event.metaKey,
    shiftKey: event.shiftKey,
  }
}

function makeLogEntry(message: string) {
  const time = new Intl.DateTimeFormat('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(new Date())

  return `${time} ${message}`
}

const blocks: TextBlock[] = [
  {
    id: 1,
    source: 'Draft a launch plan for the support team',
    confidence: 0.96,
    x: '9%',
    y: '20%',
    width: '36%',
    translations: {
      'zh-CN': '为客服团队起草上线计划',
      'ja-JP': 'サポートチーム向けの公開計画を作成',
      'ko-KR': '지원팀을 위한 출시 계획 작성',
    },
  },
  {
    id: 2,
    source: 'Translate without copying text',
    confidence: 0.98,
    x: '54%',
    y: '21%',
    width: '32%',
    translations: {
      'zh-CN': '不复制文本也能翻译',
      'ja-JP': 'テキストをコピーせずに翻訳',
      'ko-KR': '텍스트 복사 없이 번역',
    },
  },
  {
    id: 3,
    source: 'Keep the original screen untouched',
    confidence: 0.94,
    x: '14%',
    y: '45%',
    width: '32%',
    translations: {
      'zh-CN': '保持原始屏幕不被改动',
      'ja-JP': '元の画面を変更しない',
      'ko-KR': '원본 화면을 변경하지 않음',
    },
  },
  {
    id: 4,
    source: 'Review OCR confidence before sending',
    confidence: 0.91,
    x: '52%',
    y: '48%',
    width: '36%',
    translations: {
      'zh-CN': '发送前检查 OCR 置信度',
      'ja-JP': '送信前に OCR 信頼度を確認',
      'ko-KR': '전송 전 OCR 신뢰도 확인',
    },
  },
  {
    id: 5,
    source: 'Hold the hotkey to show overlay',
    confidence: 0.97,
    x: '12%',
    y: '70%',
    width: '34%',
    translations: {
      'zh-CN': '按住热键显示浮层',
      'ja-JP': 'ホットキー長押しで表示',
      'ko-KR': '단축키를 길게 눌러 표시',
    },
  },
  {
    id: 6,
    source: 'Cache repeated lines to reduce cost',
    confidence: 0.93,
    x: '55%',
    y: '70%',
    width: '34%',
    translations: {
      'zh-CN': '缓存重复文本以降低成本',
      'ja-JP': '重複行をキャッシュしてコスト削減',
      'ko-KR': '반복 문장을 캐시해 비용 절감',
    },
  },
]

const nativeChecks = [
  {
    icon: ShieldCheck,
    title: '系统权限',
    body: '屏幕录制、辅助功能、输入监听',
  },
  {
    icon: ScanLine,
    title: '识别链路',
    body: '截图采集、文本检测、块级定位',
  },
  {
    icon: Zap,
    title: '翻译链路',
    body: '缓存、批量请求、失败降级',
  },
]

const workflow = [
  'ScreenCaptureKit 采集当前屏幕帧',
  'Vision OCR 定位英文文本块',
  '翻译服务批量返回目标语言',
  'NSPanel 透明浮层覆盖原文区域',
]

function App() {
  const [connectionOpen, setConnectionOpen] = useState(true)
  const [mode, setMode] = useState<Mode>('hold')
  const [language, setLanguage] = useState<LanguageCode>('zh-CN')
  const [shortcut, setShortcut] = useState<Shortcut>(shortcutPresets[0])
  const [recordingShortcut, setRecordingShortcut] = useState(false)
  const [translationEngine, setTranslationEngine] =
    useState<TranslationEngine>('balanced')
  const [overlayOpacity, setOverlayOpacity] = useState(92)
  const [eventLog, setEventLog] = useState<string[]>([
    '就绪：等待连接或快捷键触发',
  ])
  const [keyboardHold, setKeyboardHold] = useState(false)
  const [pointerHold, setPointerHold] = useState(false)

  const selectedLanguage = useMemo(
    () => languages.find((item) => item.code === language) ?? languages[0],
    [language],
  )
  const selectedEngine = useMemo(
    () =>
      translationEngines.find((item) => item.id === translationEngine) ??
      translationEngines[0],
    [translationEngine],
  )

  const addEvent = useCallback((message: string) => {
    setEventLog((items) => [makeLogEntry(message), ...items].slice(0, 5))
  }, [])

  const overlayVisible =
    connectionOpen && (mode === 'always' || keyboardHold || pointerHold)
  const blocksDetected = connectionOpen ? blocks.length : 0
  const cachedCount = overlayVisible
    ? translationEngine === 'private'
      ? 6
      : 4
    : 0
  const latency = overlayVisible
    ? translationEngine === 'fast'
      ? '0.5s'
      : translationEngine === 'private'
        ? '1.4s'
        : '0.8s'
    : '--'
  const activationLabel = overlayVisible
    ? mode === 'always'
      ? '常驻翻译'
      : keyboardHold
        ? '键盘触发'
        : '指针触发'
    : '原屏幕状态'
  const screenStyle = {
    '--bubble-opacity': overlayOpacity / 100,
  } as CSSProperties

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      const isFormControl =
        target?.tagName === 'SELECT' ||
        target?.tagName === 'INPUT' ||
        target?.tagName === 'TEXTAREA' ||
        target?.isContentEditable

      if (recordingShortcut) {
        event.preventDefault()

        if (event.key === 'Escape') {
          setRecordingShortcut(false)
          addEvent('已取消快捷键录制')
          return
        }

        const nextShortcut = shortcutFromEvent(event)
        if (!nextShortcut) return

        setShortcut(nextShortcut)
        setRecordingShortcut(false)
        addEvent(`快捷键改为 ${nextShortcut.label}`)
        return
      }

      if (isFormControl || mode !== 'hold' || !connectionOpen) return

      if (isShortcutPressed(event, shortcut)) {
        event.preventDefault()
        setKeyboardHold(true)
        addEvent(`已触发 ${shortcut.label}`)
      }
    }

    const handleKeyUp = (event: KeyboardEvent) => {
      if (isShortcutReleased(event, shortcut)) {
        setKeyboardHold(false)
      }
    }

    const handleBlur = () => {
      setKeyboardHold(false)
      setPointerHold(false)
    }

    window.addEventListener('keydown', handleKeyDown)
    window.addEventListener('keyup', handleKeyUp)
    window.addEventListener('blur', handleBlur)

    return () => {
      window.removeEventListener('keydown', handleKeyDown)
      window.removeEventListener('keyup', handleKeyUp)
      window.removeEventListener('blur', handleBlur)
    }
  }, [addEvent, connectionOpen, mode, recordingShortcut, shortcut])

  return (
    <main className="app-shell">
      <aside className="control-rail" aria-label="屏幕翻译控制台">
        <div className="brand-lockup">
          <span className="brand-mark">
            <Languages size={21} />
          </span>
          <div>
            <p className="eyebrow">Vibe Screen Translate</p>
            <h1>屏译开关</h1>
          </div>
        </div>

        <button
          className={`connection-button ${connectionOpen ? 'is-on' : ''}`}
          type="button"
          onClick={() => {
            setConnectionOpen((value) => {
              addEvent(value ? '连接已关闭' : '连接已打开')
              return !value
            })
          }}
          aria-pressed={connectionOpen}
        >
          <Power size={18} />
          <span>{connectionOpen ? '连接已打开' : '连接已关闭'}</span>
        </button>

        <section className="control-group">
          <div className="control-label">
            <Languages size={17} />
            <span>目标语言</span>
          </div>
          <select
            value={language}
            onChange={(event) =>
              setLanguage(event.target.value as LanguageCode)
            }
          >
            {languages.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label} · {item.detail}
              </option>
            ))}
          </select>
        </section>

        <section className="control-group">
          <div className="control-label">
            <Cpu size={17} />
            <span>翻译引擎</span>
          </div>
          <div className="engine-options" role="group" aria-label="翻译引擎">
            {translationEngines.map((item) => (
              <button
                key={item.id}
                type="button"
                className={translationEngine === item.id ? 'active' : ''}
                onClick={() => {
                  setTranslationEngine(item.id)
                  addEvent(`引擎切换为 ${item.label}`)
                }}
              >
                <span>{item.label}</span>
                <small>{item.detail}</small>
              </button>
            ))}
          </div>
        </section>

        <section className="control-group">
          <div className="control-label">
            <Radio size={17} />
            <span>翻译模式</span>
          </div>
          <div className="segmented" role="group" aria-label="翻译模式">
            <button
              type="button"
              className={mode === 'hold' ? 'active' : ''}
              onClick={() => {
                setMode('hold')
                addEvent('切换到长按模式')
              }}
            >
              长按
            </button>
            <button
              type="button"
              className={mode === 'always' ? 'active' : ''}
              onClick={() => {
                setMode('always')
                addEvent('切换到常驻模式')
              }}
            >
              常驻
            </button>
          </div>
        </section>

        <section className="control-group">
          <div className="control-label">
            <Keyboard size={17} />
            <span>快捷键</span>
          </div>
          <div className="shortcut-grid">
            {shortcutPresets.map((item) => (
              <button
                key={item.label}
                type="button"
                className={isSameShortcut(shortcut, item) ? 'active' : ''}
                onClick={() => {
                  setShortcut(item)
                  addEvent(`快捷键改为 ${item.label}`)
                }}
              >
                {item.label}
              </button>
            ))}
          </div>
          <button
            className={`record-button ${recordingShortcut ? 'listening' : ''}`}
            type="button"
            onClick={() => {
              setRecordingShortcut((value) => {
                addEvent(value ? '已停止快捷键录制' : '开始录制快捷键')
                return !value
              })
            }}
          >
            <Keyboard size={16} />
            <span>{recordingShortcut ? '正在录制' : `当前 ${shortcut.label}`}</span>
          </button>
          <p className="shortcut-note">
            Web 原型需要页面聚焦；录制时按 Esc 取消。
          </p>
        </section>

        <section className="control-group">
          <div className="control-label">
            <SlidersHorizontal size={17} />
            <span>浮层强度</span>
          </div>
          <div className="slider-row">
            <input
              type="range"
              min="72"
              max="100"
              value={overlayOpacity}
              onChange={(event) => setOverlayOpacity(Number(event.target.value))}
            />
            <span>{overlayOpacity}%</span>
          </div>
        </section>

        <button
          className="hold-button"
          type="button"
          disabled={!connectionOpen || mode !== 'hold'}
          onMouseDown={() => {
            setPointerHold(true)
            addEvent('指针按住预览')
          }}
          onMouseUp={() => {
            setPointerHold(false)
            addEvent('指针松开恢复')
          }}
          onMouseLeave={() => setPointerHold(false)}
          onTouchStart={() => {
            setPointerHold(true)
            addEvent('触摸按住预览')
          }}
          onTouchEnd={() => setPointerHold(false)}
        >
          <MousePointer2 size={18} />
          <span>{overlayVisible ? '正在显示浮层' : '按住预览浮层'}</span>
        </button>

        <div className="metric-stack" aria-label="运行指标">
          <div>
            <span>{blocksDetected}</span>
            <small>文本块</small>
          </div>
          <div>
            <span>{cachedCount}</span>
            <small>缓存命中</small>
          </div>
          <div>
            <span>{latency}</span>
            <small>模拟延迟</small>
          </div>
        </div>

        <section className="activity-feed" aria-label="运行日志">
          <div className="control-label">
            <Activity size={17} />
            <span>运行日志</span>
          </div>
          <ol>
            {eventLog.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ol>
        </section>
      </aside>

      <section className="workspace" aria-label="屏幕翻译预览">
        <header className="workspace-header">
          <div>
            <p className="eyebrow">Prototype / macOS first</p>
            <h2>按住出现，松开恢复</h2>
          </div>
          <div className="status-strip">
            <span className={connectionOpen ? 'live' : ''}>
              {connectionOpen ? '采集在线' : '未采集'}
            </span>
            <span>{selectedLanguage.label}</span>
            <span>{selectedEngine.label}</span>
            <span>{mode === 'hold' ? shortcut.label : '自动常驻'}</span>
          </div>
        </header>

        <div
          className={`screen-frame ${overlayVisible ? 'translated' : ''} ${
            recordingShortcut ? 'recording' : ''
          }`}
          aria-live="polite"
          style={screenStyle}
        >
          <div className="window-chrome">
            <div className="traffic-lights" aria-hidden="true">
              <i></i>
              <i></i>
              <i></i>
            </div>
            <span>assistant-workspace.local</span>
            <Settings size={15} />
          </div>

          <div className="screen-canvas">
            <div className="screen-sidebar">
              <span className="sidebar-dot active"></span>
              <span className="sidebar-dot"></span>
              <span className="sidebar-dot"></span>
              <span className="sidebar-dot"></span>
            </div>

            <div className="mock-document">
              <div className="heads-up">
                <span>{activationLabel}</span>
                <small>
                  {recordingShortcut
                    ? '等待新的组合键'
                    : `${shortcut.label} / ${selectedEngine.detail}`}
                </small>
              </div>

              <div className="mock-toolbar">
                <span>Current screen</span>
                <span>OCR confidence</span>
              </div>

              {blocks.map((block) => (
                <div
                  className="source-block"
                  key={block.id}
                  style={{ left: block.x, top: block.y, width: block.width }}
                >
                  <p>{block.source}</p>
                  <small>{Math.round(block.confidence * 100)}%</small>
                </div>
              ))}

              <div className="scan-band"></div>

              <div className="translation-layer" aria-hidden={!overlayVisible}>
                {blocks.map((block, index) => (
                  <div
                    className="translation-bubble"
                    key={block.id}
                    style={{
                      left: block.x,
                      top: block.y,
                      width: block.width,
                      transitionDelay: `${index * 35}ms`,
                    }}
                  >
                    <span>{block.translations[language]}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        <footer className="tracebar" aria-label="运行状态">
          <div>
            <Eye size={16} />
            <span>{activationLabel}</span>
          </div>
          <div>
            <TimerReset size={16} />
            <span>{mode === 'hold' ? '松开即恢复' : '持续刷新'}</span>
          </div>
          <div>
            <CheckCircle2 size={16} />
            <span>不写入剪贴板</span>
          </div>
          <div>
            <Cpu size={16} />
            <span>{selectedEngine.detail}</span>
          </div>
        </footer>
      </section>

      <aside className="build-panel" aria-label="原生版实现检查">
        <div>
          <p className="eyebrow">Native checklist</p>
          <h2>桌面端落地路径</h2>
        </div>

        <div className="check-list">
          {nativeChecks.map((item) => {
            const Icon = item.icon
            return (
              <article key={item.title}>
                <Icon size={18} />
                <div>
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                </div>
              </article>
            )
          })}
        </div>

        <ol className="workflow-list">
          {workflow.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ol>

        <div className="risk-box">
          <strong>首版边界</strong>
          <p>
            当前 Web 原型只验证交互和界面；真实全屏读取、系统热键、透明覆盖层需要
            macOS 原生实现。
          </p>
        </div>
      </aside>
    </main>
  )
}

export default App
