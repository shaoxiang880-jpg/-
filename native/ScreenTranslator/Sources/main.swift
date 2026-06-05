import AppKit
import ApplicationServices
import Carbon
import CoreGraphics
import Foundation
import ScreenCaptureKit
import Vision

struct TranslationBlock {
  let source: String
  let translated: String
  let rect: CGRect
  let confidence: Float
}

struct OCRBlock {
  let source: String
  let rect: CGRect
  let confidence: Float
}

enum AppSettings {
  static var apiKey: String {
    get { UserDefaults.standard.string(forKey: "apiKey") ?? "" }
    set { UserDefaults.standard.set(newValue, forKey: "apiKey") }
  }

  static var apiBaseURL: String {
    get {
      UserDefaults.standard.string(forKey: "apiBaseURL")
        ?? "https://api.openai.com/v1/chat/completions"
    }
    set { UserDefaults.standard.set(newValue, forKey: "apiBaseURL") }
  }

  static var model: String {
    get { UserDefaults.standard.string(forKey: "model") ?? "gpt-4o-mini" }
    set { UserDefaults.standard.set(newValue, forKey: "model") }
  }

  static var targetLanguage: String {
    get { UserDefaults.standard.string(forKey: "targetLanguage") ?? "简体中文" }
    set { UserDefaults.standard.set(newValue, forKey: "targetLanguage") }
  }
}

final class FlippedOverlayView: NSView {
  var blocks: [TranslationBlock] = [] {
    didSet { needsDisplay = true }
  }

  var status: String = "" {
    didSet { needsDisplay = true }
  }

  override var isFlipped: Bool { true }

  override func draw(_ dirtyRect: NSRect) {
    super.draw(dirtyRect)

    if !status.isEmpty {
      drawStatusPill(status)
    }

    for block in blocks {
      draw(block)
    }
  }

  private func drawStatusPill(_ text: String) {
    let attributes: [NSAttributedString.Key: Any] = [
      .font: NSFont.systemFont(ofSize: 16, weight: .semibold),
      .foregroundColor: NSColor.white,
    ]
    let size = text.size(withAttributes: attributes)
    let rect = CGRect(x: 28, y: 28, width: size.width + 30, height: 42)
    let path = NSBezierPath(roundedRect: rect, xRadius: 10, yRadius: 10)
    NSColor(calibratedWhite: 0.05, alpha: 0.92).setFill()
    path.fill()
    text.draw(at: CGPoint(x: rect.minX + 15, y: rect.minY + 11), withAttributes: attributes)
  }

  private func draw(_ block: TranslationBlock) {
    let paddedRect = block.rect.insetBy(dx: -8, dy: -6)
    let path = NSBezierPath(roundedRect: paddedRect, xRadius: 8, yRadius: 8)
    NSColor(calibratedWhite: 0.04, alpha: 0.94).setFill()
    path.fill()

    let shadowRect = paddedRect.offsetBy(dx: 6, dy: 6)
    let shadowPath = NSBezierPath(roundedRect: shadowRect, xRadius: 8, yRadius: 8)
    NSColor(calibratedRed: 1, green: 0.81, blue: 0.24, alpha: 0.86).setFill()
    shadowPath.fill()

    NSColor(calibratedWhite: 0.04, alpha: 0.96).setFill()
    path.fill()

    let paragraph = NSMutableParagraphStyle()
    paragraph.lineBreakMode = .byWordWrapping
    paragraph.alignment = .left

    let attributes: [NSAttributedString.Key: Any] = [
      .font: NSFont.systemFont(ofSize: max(15, min(22, block.rect.height * 0.42)), weight: .semibold),
      .foregroundColor: NSColor.white,
      .paragraphStyle: paragraph,
    ]

    let textRect = paddedRect.insetBy(dx: 12, dy: 9)
    block.translated.draw(in: textRect, withAttributes: attributes)
  }
}

@MainActor
final class OverlayController {
  private var window: NSWindow?
  private var overlayView: FlippedOverlayView?

  func showStatus(_ status: String) {
    ensureWindow()
    overlayView?.blocks = []
    overlayView?.status = status
    window?.orderFrontRegardless()
  }

  func show(blocks: [TranslationBlock], status: String = "") {
    ensureWindow()
    overlayView?.status = status
    overlayView?.blocks = blocks
    window?.orderFrontRegardless()
  }

  func hide() {
    overlayView?.blocks = []
    overlayView?.status = ""
    window?.orderOut(nil)
  }

  private func ensureWindow() {
    guard window == nil else { return }

    let screenFrame = NSScreen.main?.frame ?? .zero
    let view = FlippedOverlayView(frame: CGRect(origin: .zero, size: screenFrame.size))
    view.wantsLayer = true
    view.layer?.backgroundColor = NSColor.clear.cgColor

    let newWindow = NSWindow(
      contentRect: screenFrame,
      styleMask: [.borderless],
      backing: .buffered,
      defer: false
    )
    newWindow.contentView = view
    newWindow.backgroundColor = .clear
    newWindow.isOpaque = false
    newWindow.ignoresMouseEvents = true
    newWindow.level = .screenSaver
    newWindow.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]

    overlayView = view
    window = newWindow
  }
}

final class ScreenOCR {
  func recognizeEnglishText() async throws -> [OCRBlock] {
    let cgImage = try await captureScreenshot()
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["en-US"]
    request.usesLanguageCorrection = true

    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    try handler.perform([request])

    let screenSize = NSScreen.main?.frame.size ?? CGSize(width: cgImage.width, height: cgImage.height)
    let observations = request.results ?? []

    return observations.compactMap { observation in
      guard let candidate = observation.topCandidates(1).first else { return nil }
      let text = candidate.string.trimmingCharacters(in: .whitespacesAndNewlines)
      guard text.range(of: #"[A-Za-z]"#, options: .regularExpression) != nil else {
        return nil
      }

      let box = observation.boundingBox
      let rect = CGRect(
        x: box.minX * screenSize.width,
        y: (1 - box.maxY) * screenSize.height,
        width: max(90, box.width * screenSize.width),
        height: max(34, box.height * screenSize.height)
      )

      return OCRBlock(source: text, rect: rect, confidence: candidate.confidence)
    }
    .filter { $0.source.count >= 2 }
    .prefix(18)
    .map { $0 }
  }

  private func captureScreenshot() async throws -> CGImage {
    let content = try await SCShareableContent.current
    guard
      let display =
        content.displays.first(where: { $0.displayID == CGMainDisplayID() }) ?? content.displays.first
    else {
      throw NSError(
        domain: "ScreenTranslator",
        code: 1,
        userInfo: [NSLocalizedDescriptionKey: "没有找到可截图的显示器。"]
      )
    }

    let filter = SCContentFilter(display: display, excludingWindows: [])
    filter.includeMenuBar = true

    let configuration = SCStreamConfiguration()
    configuration.width = display.width
    configuration.height = display.height

    return try await withCheckedThrowingContinuation { continuation in
      SCScreenshotManager.captureImage(contentFilter: filter, configuration: configuration) { image, error in
        if let error {
          continuation.resume(throwing: error)
          return
        }

        guard let image else {
          continuation.resume(
            throwing: NSError(
              domain: "ScreenTranslator",
              code: 1,
              userInfo: [NSLocalizedDescriptionKey: "无法读取屏幕。请在系统设置里允许屏幕录制权限。"]
            )
          )
          return
        }

        continuation.resume(returning: image)
      }
    }
  }
}

final class OpenAICompatibleTranslator {
  func translate(_ blocks: [OCRBlock], targetLanguage: String) async throws -> [TranslationBlock] {
    let texts = blocks.map(\.source)
    guard !texts.isEmpty else { return [] }

    let key = AppSettings.apiKey.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !key.isEmpty else {
      return blocks.map {
        TranslationBlock(
          source: $0.source,
          translated: "未配置 API Key",
          rect: $0.rect,
          confidence: $0.confidence
        )
      }
    }

    guard let url = URL(string: AppSettings.apiBaseURL) else {
      throw NSError(
        domain: "ScreenTranslator",
        code: 2,
        userInfo: [NSLocalizedDescriptionKey: "API Base URL 无效。"]
      )
    }

    let userPayload = try String(
      data: JSONSerialization.data(withJSONObject: texts, options: []),
      encoding: .utf8
    ) ?? "[]"

    let body: [String: Any] = [
      "model": AppSettings.model,
      "temperature": 0.1,
      "messages": [
        [
          "role": "system",
          "content": "Translate every item into \(targetLanguage). Return only a JSON array of translated strings. Keep the array length and order unchanged.",
        ],
        [
          "role": "user",
          "content": userPayload,
        ],
      ],
    ]

    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.addValue("application/json", forHTTPHeaderField: "Content-Type")
    request.addValue("Bearer \(key)", forHTTPHeaderField: "Authorization")
    request.httpBody = try JSONSerialization.data(withJSONObject: body, options: [])

    let (data, response) = try await URLSession.shared.data(for: request)
    if let http = response as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
      let raw = String(data: data, encoding: .utf8) ?? "HTTP \(http.statusCode)"
      throw NSError(
        domain: "ScreenTranslator",
        code: http.statusCode,
        userInfo: [NSLocalizedDescriptionKey: raw]
      )
    }

    let content = try extractMessageContent(from: data)
    let translated = parseJSONList(content) ?? content
      .split(separator: "\n")
      .map { String($0).trimmingCharacters(in: .whitespacesAndNewlines) }
      .filter { !$0.isEmpty }

    return blocks.enumerated().map { index, block in
      TranslationBlock(
        source: block.source,
        translated: index < translated.count ? translated[index] : block.source,
        rect: block.rect,
        confidence: block.confidence
      )
    }
  }

  private func extractMessageContent(from data: Data) throws -> String {
    guard
      let root = try JSONSerialization.jsonObject(with: data) as? [String: Any],
      let choices = root["choices"] as? [[String: Any]],
      let first = choices.first,
      let message = first["message"] as? [String: Any],
      let content = message["content"] as? String
    else {
      throw NSError(
        domain: "ScreenTranslator",
        code: 3,
        userInfo: [NSLocalizedDescriptionKey: "翻译响应格式无法解析。"]
      )
    }

    return content.trimmingCharacters(in: .whitespacesAndNewlines)
  }

  private func parseJSONList(_ text: String) -> [String]? {
    var trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
    if let start = trimmed.firstIndex(of: "["), let end = trimmed.lastIndex(of: "]") {
      trimmed = String(trimmed[start...end])
    }

    guard
      let data = trimmed.data(using: .utf8),
      let array = try? JSONSerialization.jsonObject(with: data) as? [String]
    else {
      return nil
    }

    return array
  }
}

final class HotkeyMonitor {
  private var eventTap: CFMachPort?
  private var runLoopSource: CFRunLoopSource?
  private var isHotkeyDown = false
  private var onDown: (() -> Void)?
  private var onUp: (() -> Void)?

  func start(onDown: @escaping () -> Void, onUp: @escaping () -> Void) -> Bool {
    self.onDown = onDown
    self.onUp = onUp

    let mask = (1 << CGEventType.keyDown.rawValue) | (1 << CGEventType.keyUp.rawValue)
    let callback: CGEventTapCallBack = { _, type, event, refcon in
      guard let refcon else { return Unmanaged.passUnretained(event) }
      let monitor = Unmanaged<HotkeyMonitor>.fromOpaque(refcon).takeUnretainedValue()
      monitor.handle(type: type, event: event)
      return Unmanaged.passUnretained(event)
    }

    eventTap = CGEvent.tapCreate(
      tap: .cgSessionEventTap,
      place: .headInsertEventTap,
      options: .listenOnly,
      eventsOfInterest: CGEventMask(mask),
      callback: callback,
      userInfo: UnsafeMutableRawPointer(Unmanaged.passUnretained(self).toOpaque())
    )

    guard let eventTap else { return false }

    runLoopSource = CFMachPortCreateRunLoopSource(kCFAllocatorDefault, eventTap, 0)
    if let runLoopSource {
      CFRunLoopAddSource(CFRunLoopGetMain(), runLoopSource, .commonModes)
      CGEvent.tapEnable(tap: eventTap, enable: true)
    }

    return true
  }

  private func handle(type: CGEventType, event: CGEvent) {
    let keyCode = event.getIntegerValueField(.keyboardEventKeycode)
    let flags = event.flags
    let isCmdShiftE =
      keyCode == Int64(kVK_ANSI_E) &&
      flags.contains(.maskCommand) &&
      flags.contains(.maskShift)

    if type == .keyDown, isCmdShiftE, !isHotkeyDown {
      isHotkeyDown = true
      DispatchQueue.main.async { self.onDown?() }
    }

    if type == .keyUp, isHotkeyDown {
      let releasedTrigger = keyCode == Int64(kVK_ANSI_E)
      let releasedModifier = !flags.contains(.maskCommand) || !flags.contains(.maskShift)
      if releasedTrigger || releasedModifier {
        isHotkeyDown = false
        DispatchQueue.main.async { self.onUp?() }
      }
    }
  }
}

@MainActor
final class SettingsWindowController: NSWindowController {
  private let apiKeyField = NSSecureTextField()
  private let apiBaseURLField = NSTextField()
  private let modelField = NSTextField()
  private let targetLanguageField = NSTextField()
  private let onTranslateNow: () -> Void

  init(onTranslateNow: @escaping () -> Void) {
    self.onTranslateNow = onTranslateNow

    let window = NSWindow(
      contentRect: CGRect(x: 0, y: 0, width: 520, height: 390),
      styleMask: [.titled, .closable, .miniaturizable],
      backing: .buffered,
      defer: false
    )
    window.title = "屏译开关设置"
    window.center()

    super.init(window: window)
    buildContent()
    loadSettings()
  }

  required init?(coder: NSCoder) {
    fatalError("init(coder:) has not been implemented")
  }

  private func buildContent() {
    guard let window else { return }

    let title = NSTextField(labelWithString: "屏译开关")
    title.font = NSFont.systemFont(ofSize: 28, weight: .bold)

    let subtitle = NSTextField(labelWithString: "默认长按 Cmd + Shift + E，在任意页面显示屏幕翻译浮层。")
    subtitle.textColor = .secondaryLabelColor

    apiKeyField.placeholderString = "OpenAI compatible API Key"
    apiBaseURLField.placeholderString = "https://api.openai.com/v1/chat/completions"
    modelField.placeholderString = "gpt-4o-mini"
    targetLanguageField.placeholderString = "简体中文"

    let saveButton = NSButton(title: "保存设置", target: self, action: #selector(saveSettings))
    saveButton.bezelStyle = .rounded

    let translateButton = NSButton(title: "立即翻译一次", target: self, action: #selector(translateNow))
    translateButton.bezelStyle = .rounded

    let permissionsButton = NSButton(title: "打开权限设置", target: self, action: #selector(openPrivacySettings))
    permissionsButton.bezelStyle = .rounded

    let stack = NSStackView(views: [
      title,
      subtitle,
      labeledField("API Key", apiKeyField),
      labeledField("API URL", apiBaseURLField),
      labeledField("模型", modelField),
      labeledField("目标语言", targetLanguageField),
      buttonRow([saveButton, translateButton, permissionsButton]),
      helpText(),
    ])

    stack.orientation = .vertical
    stack.spacing = 14
    stack.alignment = .leading
    stack.translatesAutoresizingMaskIntoConstraints = false

    let container = NSView()
    container.addSubview(stack)
    window.contentView = container

    NSLayoutConstraint.activate([
      stack.leadingAnchor.constraint(equalTo: container.leadingAnchor, constant: 26),
      stack.trailingAnchor.constraint(equalTo: container.trailingAnchor, constant: -26),
      stack.topAnchor.constraint(equalTo: container.topAnchor, constant: 24),
    ])
  }

  private func labeledField(_ label: String, _ field: NSTextField) -> NSView {
    let labelView = NSTextField(labelWithString: label)
    labelView.font = NSFont.systemFont(ofSize: 13, weight: .semibold)
    field.translatesAutoresizingMaskIntoConstraints = false
    field.widthAnchor.constraint(equalToConstant: 360).isActive = true

    let row = NSStackView(views: [labelView, field])
    row.orientation = .horizontal
    row.spacing = 14
    row.alignment = .centerY
    labelView.widthAnchor.constraint(equalToConstant: 70).isActive = true
    return row
  }

  private func buttonRow(_ buttons: [NSButton]) -> NSView {
    let row = NSStackView(views: buttons)
    row.orientation = .horizontal
    row.spacing = 10
    row.alignment = .centerY
    return row
  }

  private func helpText() -> NSView {
    let text = NSTextField(
      labelWithString:
        "第一次使用需要在系统设置里允许屏幕录制和辅助功能权限。未填写 API Key 时，浮层会提示未配置 API Key。"
    )
    text.textColor = .secondaryLabelColor
    text.maximumNumberOfLines = 0
    text.preferredMaxLayoutWidth = 455
    return text
  }

  private func loadSettings() {
    apiKeyField.stringValue = AppSettings.apiKey
    apiBaseURLField.stringValue = AppSettings.apiBaseURL
    modelField.stringValue = AppSettings.model
    targetLanguageField.stringValue = AppSettings.targetLanguage
  }

  @objc private func saveSettings() {
    AppSettings.apiKey = apiKeyField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
    AppSettings.apiBaseURL = apiBaseURLField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
    AppSettings.model = modelField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
    AppSettings.targetLanguage = targetLanguageField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
  }

  @objc private func translateNow() {
    saveSettings()
    onTranslateNow()
  }

  @objc private func openPrivacySettings() {
    if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility") {
      NSWorkspace.shared.open(url)
    }
  }
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate {
  private let overlay = OverlayController()
  private let ocr = ScreenOCR()
  private let translator = OpenAICompatibleTranslator()
  private let hotkeyMonitor = HotkeyMonitor()
  private var settingsWindow: SettingsWindowController?
  private var statusItem: NSStatusItem?
  private var hotkeyHeld = false

  func applicationDidFinishLaunching(_ notification: Notification) {
    NSApp.setActivationPolicy(.accessory)
    setupStatusMenu()
    requestAccessibilityTrust()

    let started = hotkeyMonitor.start(
      onDown: { [weak self] in self?.startHotkeyTranslation() },
      onUp: { [weak self] in self?.endHotkeyTranslation() }
    )

    if !started {
      showSettings()
      showAlert(
        title: "快捷键监听未启动",
        message: "请在系统设置里允许辅助功能权限，然后重新打开应用。"
      )
    } else {
      showSettings()
    }
  }

  private func setupStatusMenu() {
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    item.button?.title = "屏译"

    let menu = NSMenu()
    menu.addItem(NSMenuItem(title: "设置", action: #selector(showSettings), keyEquivalent: ","))
    menu.addItem(NSMenuItem(title: "立即翻译一次", action: #selector(translateOnce), keyEquivalent: "t"))
    menu.addItem(.separator())
    menu.addItem(NSMenuItem(title: "退出", action: #selector(quit), keyEquivalent: "q"))
    item.menu = menu
    statusItem = item
  }

  private func requestAccessibilityTrust() {
    let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
    _ = AXIsProcessTrustedWithOptions(options)
  }

  @objc private func showSettings() {
    if settingsWindow == nil {
      settingsWindow = SettingsWindowController(onTranslateNow: { [weak self] in
        self?.translateOnce()
      })
    }

    NSApp.activate(ignoringOtherApps: true)
    settingsWindow?.showWindow(nil)
  }

  @objc private func translateOnce() {
    hotkeyHeld = true
    runTranslation(autoHide: true)
  }

  private func startHotkeyTranslation() {
    hotkeyHeld = true
    runTranslation(autoHide: false)
  }

  private func endHotkeyTranslation() {
    hotkeyHeld = false
    overlay.hide()
  }

  private func runTranslation(autoHide: Bool) {
    overlay.showStatus("正在识别屏幕")

    Task {
      do {
        let blocks = try await ocr.recognizeEnglishText()
        guard hotkeyHeld else { return }

        if blocks.isEmpty {
          overlay.showStatus("没有识别到英文")
          if autoHide { hideAfterDelay() }
          return
        }

        overlay.showStatus("正在翻译 \(blocks.count) 个文本块")
        let translated = try await translator.translate(blocks, targetLanguage: AppSettings.targetLanguage)
        guard hotkeyHeld else { return }

        overlay.show(blocks: translated)
        if autoHide { hideAfterDelay() }
      } catch {
        overlay.showStatus(error.localizedDescription)
        if autoHide { hideAfterDelay() }
      }
    }
  }

  private func hideAfterDelay() {
    Task {
      try? await Task.sleep(nanoseconds: 6_000_000_000)
      hotkeyHeld = false
      overlay.hide()
    }
  }

  private func showAlert(title: String, message: String) {
    let alert = NSAlert()
    alert.messageText = title
    alert.informativeText = message
    alert.alertStyle = .warning
    alert.runModal()
  }

  @objc private func quit() {
    NSApp.terminate(nil)
  }
}

@main
struct ScreenTranslatorApp {
  @MainActor
  static func main() {
    let app = NSApplication.shared
    let delegate = AppDelegate()
    app.delegate = delegate
    app.run()
  }
}
