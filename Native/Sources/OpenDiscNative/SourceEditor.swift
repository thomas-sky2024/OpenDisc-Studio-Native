// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

/// Native text editing, find/replace, line numbers, diagnostics and undo.
/// Highlighting and diagnostics never modify source text.
struct SourceEditor: NSViewRepresentable {
    @Binding var text: String
    let file: URL?
    let editable: Bool
    var diagnostics: [SourceDiagnostic] = []
    var jumpRequest: (line: Int, token: Int)? = nil
    var onCursorChange: ((Int, Int) -> Void)? = nil

    @MainActor final class Coordinator: NSObject, NSTextViewDelegate {
        var owner: SourceEditor
        var highlighting: DispatchWorkItem?
        var file: URL?
        var lastJumpToken: Int?
        weak var ruler: LineNumberRulerView?
        init(_ owner: SourceEditor) { self.owner = owner }

        func textDidChange(_ notification: Notification) {
            guard let view = notification.object as? NSTextView else { return }
            owner.text = view.string
            schedule(view)
            ruler?.needsDisplay = true
            notifyCursor(view)
        }

        func textViewDidChangeSelection(_ notification: Notification) {
            guard let view = notification.object as? NSTextView else { return }
            notifyCursor(view)
            ruler?.needsDisplay = true
        }

        func textView(_ textView: NSTextView, doCommandBy commandSelector: Selector) -> Bool {
            if commandSelector == #selector(NSResponder.insertTab(_:)) {
                textView.insertText("  ", replacementRange: textView.selectedRange())
                return true
            }
            if commandSelector == #selector(NSResponder.insertNewline(_:)) {
                let ns = textView.string as NSString
                let loc = min(textView.selectedRange().location, ns.length)
                let lineRange = ns.lineRange(for: NSRange(location: loc, length: 0))
                let line = ns.substring(with: lineRange)
                let indent = String(line.prefix { $0 == " " })
                textView.insertText("\n" + indent, replacementRange: textView.selectedRange())
                return true
            }
            return false
        }

        private func notifyCursor(_ view: NSTextView) {
            guard let onCursorChange = owner.onCursorChange else { return }
            let ns = view.string as NSString
            let loc = min(view.selectedRange().location, ns.length)
            let prefix = ns.substring(to: loc)
            let lines = prefix.components(separatedBy: "\n")
            onCursorChange(max(1, lines.count), (lines.last?.count ?? 0) + 1)
        }

        func schedule(_ view: NSTextView) {
            highlighting?.cancel()
            let work = DispatchWorkItem { [weak self, weak view] in
                guard let self, let view else { return }; self.highlight(view)
            }
            highlighting = work; DispatchQueue.main.asyncAfter(deadline: .now() + 0.12, execute: work)
        }

        func highlight(_ view: NSTextView) {
            guard let storage = view.textStorage else { return }
            let full = NSRange(location: 0, length: storage.length)
            storage.beginEditing()
            storage.addAttribute(.foregroundColor, value: NSColor.textColor, range: full)
            storage.removeAttribute(.backgroundColor, range: full)
            let ext = owner.file?.pathExtension.lowercased() ?? ""
            var rules: [(String, NSColor)] = [ (#"\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}"#, .systemOrange) ]
            if ext == "html" {
                rules += [(#"</?[A-Za-z][^>]*>"#, .systemBlue), (#"\b[a-zA-Z-]+(?=\s*=)"#, .systemTeal), (#"\"[^\"\n]*\"|'[^'\n]*'"#, .systemGreen), (#"<!--[\s\S]*?-->"#, .secondaryLabelColor)]
            } else if ext == "css" {
                rules += [(#"[.#][A-Za-z_][A-Za-z0-9_-]*|:[a-z-]+"#, .systemBlue), (#"\b[a-z-]+(?=\s*:)"#, .systemTeal), (#"#[0-9a-fA-F]{3,8}\b|\b\d+(?:px|%|em|rem)?\b"#, .systemOrange), (#"/\*[\s\S]*?\*/"#, .secondaryLabelColor)]
            } else {
                rules += [(#"(?m)^\s*-?\s*[A-Za-z_][A-Za-z0-9_-]*(?=:)"#, .systemBlue), (#"\"[^\"\n]*\"|'[^'\n]*'"#, .systemGreen), (#"\b(true|false|null|\d+)\b"#, .systemOrange), (#"(?m)#.*$"#, .secondaryLabelColor)]
            }
            for (pattern, color) in rules {
                guard let regex = try? NSRegularExpression(pattern: pattern) else { continue }
                for match in regex.matches(in: view.string, range: full) { storage.addAttribute(.foregroundColor, value: color, range: match.range) }
            }
            if !owner.diagnostics.isEmpty {
                let ns = view.string as NSString
                var lineStart = 0
                var currentLine = 1
                let byLine = Dictionary(grouping: owner.diagnostics, by: \.line)
                while lineStart <= ns.length {
                    let r = ns.lineRange(for: NSRange(location: lineStart, length: 0))
                    if let items = byLine[currentLine] {
                        let hasError = items.contains { $0.severity == .error }
                        let bg = (hasError ? NSColor.systemRed : NSColor.systemOrange).withAlphaComponent(0.10)
                        storage.addAttribute(.backgroundColor, value: bg, range: r)
                    }
                    if NSMaxRange(r) >= ns.length { break }
                    lineStart = NSMaxRange(r)
                    currentLine += 1
                }
            }
            storage.endEditing()
            ruler?.needsDisplay = true
        }

        func jump(to line: Int, in view: NSTextView) {
            let ns = view.string as NSString
            let target = max(1, line)
            var current = 1
            var pos = 0
            while pos < ns.length && current < target {
                let r = ns.lineRange(for: NSRange(location: pos, length: 0))
                pos = NSMaxRange(r)
                current += 1
            }
            let clamped = min(pos, ns.length)
            let range = ns.lineRange(for: NSRange(location: clamped, length: 0))
            let contentRange = NSRange(location: range.location, length: max(0, range.length - (ns.substring(with: range).hasSuffix("\n") ? 1 : 0)))
            view.setSelectedRange(contentRange)
            view.scrollRangeToVisible(contentRange)
            view.window?.makeFirstResponder(view)
            notifyCursor(view)
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeNSView(context: Context) -> NSScrollView {
        let scroll = NSTextView.scrollableTextView()
        scroll.hasVerticalScroller = true
        scroll.autohidesScrollers = false
        let view = scroll.documentView as! NSTextView
        view.minSize = .zero
        view.maxSize = NSSize(width: CGFloat.greatestFiniteMagnitude, height: CGFloat.greatestFiniteMagnitude)
        view.isVerticallyResizable = true
        view.isHorizontallyResizable = false
        view.autoresizingMask = [.width]
        view.textContainer?.containerSize = NSSize(width: scroll.contentSize.width, height: CGFloat.greatestFiniteMagnitude)
        view.textContainer?.widthTracksTextView = true
        view.delegate = context.coordinator; view.isRichText = false; view.allowsUndo = true
        view.usesFindBar = true; view.isAutomaticQuoteSubstitutionEnabled = false
        view.isAutomaticDashSubstitutionEnabled = false; view.isAutomaticTextReplacementEnabled = false
        view.isAutomaticSpellingCorrectionEnabled = false; view.isContinuousSpellCheckingEnabled = false
        view.font = .monospacedSystemFont(ofSize: 12, weight: .regular)
        view.textContainerInset = NSSize(width: 12, height: 12)
        view.setAccessibilityLabel("Menu source editor")
        let ruler = LineNumberRulerView(textView: view)
        scroll.verticalRulerView = ruler
        scroll.hasVerticalRuler = true
        scroll.rulersVisible = true
        context.coordinator.ruler = ruler
        return scroll
    }

    func updateNSView(_ scroll: NSScrollView, context: Context) {
        let view = scroll.documentView as! NSTextView
        context.coordinator.owner = self; view.isEditable = editable
        context.coordinator.ruler?.diagnostics = diagnostics
        var needsHighlight = false
        if view.string != text {
            view.string = text
            if context.coordinator.file != file { view.undoManager?.removeAllActions(); context.coordinator.file = file }
            needsHighlight = true
        }
        if context.coordinator.ruler?.lastDiagnosticCount != diagnostics.count {
            context.coordinator.ruler?.lastDiagnosticCount = diagnostics.count
            needsHighlight = true
        }
        if needsHighlight {
            context.coordinator.schedule(view)
        }
        if let jump = jumpRequest, context.coordinator.lastJumpToken != jump.token {
            context.coordinator.lastJumpToken = jump.token
            context.coordinator.jump(to: jump.line, in: view)
        }
    }
}

final class LineNumberRulerView: NSRulerView {
    weak var textView: NSTextView?
    var diagnostics: [SourceDiagnostic] = []
    var lastDiagnosticCount = 0

    init(textView: NSTextView) {
        self.textView = textView
        super.init(scrollView: textView.enclosingScrollView, orientation: .verticalRuler)
        self.clientView = textView
        self.ruleThickness = 42
    }
    required init(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func drawHashMarksAndLabels(in rect: NSRect) {
        guard let textView, let lm = textView.layoutManager, let tc = textView.textContainer else { return }
        NSColor.controlBackgroundColor.withAlphaComponent(0.6).setFill()
        rect.fill()
        NSColor.separatorColor.withAlphaComponent(0.5).setFill()
        NSRect(x: bounds.maxX - 1, y: rect.minY, width: 1, height: rect.height).fill()

        let visible = textView.visibleRect
        let glyphRange = lm.glyphRange(forBoundingRect: visible, in: tc)
        let charRange = lm.characterRange(forGlyphRange: glyphRange, actualGlyphRange: nil)
        let ns = textView.string as NSString
        let byLine = Dictionary(grouping: diagnostics, by: \.line)

        var lineNumber = 1
        var idx = 0
        while idx < charRange.location && idx < ns.length {
            let r = ns.lineRange(for: NSRange(location: idx, length: 0))
            idx = NSMaxRange(r)
            lineNumber += 1
        }

        let font = NSFont.monospacedDigitSystemFont(ofSize: 10, weight: .regular)
        let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: NSColor.secondaryLabelColor]
        let originY = textView.textContainerInset.height - visible.origin.y

        var pos = charRange.location
        if pos == ns.length && ns.length == 0 {
            drawLineLabel(1, y: originY, attrs: attrs, items: byLine[1])
            return
        }
        while pos <= NSMaxRange(charRange) && pos < ns.length {
            let lineRange = ns.lineRange(for: NSRange(location: pos, length: 0))
            let lineGlyphs = lm.glyphRange(forCharacterRange: lineRange, actualCharacterRange: nil)
            let lineRect = lm.boundingRect(forGlyphRange: lineGlyphs, in: tc)
            drawLineLabel(lineNumber, y: lineRect.minY + originY, attrs: attrs, items: byLine[lineNumber])
            pos = NSMaxRange(lineRange)
            lineNumber += 1
            if lineRange.length == 0 { break }
        }
    }

    private func drawLineLabel(_ number: Int, y: CGFloat, attrs: [NSAttributedString.Key: Any], items: [SourceDiagnostic]?) {
        if let items, !items.isEmpty {
            let hasError = items.contains { $0.severity == .error }
            (hasError ? NSColor.systemRed : NSColor.systemOrange).setFill()
            NSBezierPath(ovalIn: NSRect(x: 4, y: y + 4, width: 6, height: 6)).fill()
        }
        let label = "\(number)" as NSString
        let size = label.size(withAttributes: attrs)
        label.draw(at: NSPoint(x: bounds.width - size.width - 6, y: y + 1), withAttributes: attrs)
    }
}
#endif
