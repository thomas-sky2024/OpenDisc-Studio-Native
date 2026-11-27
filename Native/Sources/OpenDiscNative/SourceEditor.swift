// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit

/// Native text editing, find/replace and undo. Highlighting never changes source text.
struct SourceEditor: NSViewRepresentable {
    @Binding var text: String
    let file: URL?
    let editable: Bool
    @MainActor final class Coordinator: NSObject, NSTextViewDelegate {
        var owner: SourceEditor
        var highlighting: DispatchWorkItem?
        var file: URL?
        init(_ owner: SourceEditor) { self.owner = owner }
        func textDidChange(_ notification: Notification) {
            guard let view = notification.object as? NSTextView else { return }
            owner.text = view.string
            schedule(view)
        }
        func schedule(_ view: NSTextView) {
            highlighting?.cancel()
            let work = DispatchWorkItem { [weak self, weak view] in
                guard let self, let view else { return }; self.highlight(view)
            }
            highlighting = work; DispatchQueue.main.asyncAfter(deadline: .now() + 0.15, execute: work)
        }
        func highlight(_ view: NSTextView) {
            guard let storage = view.textStorage else { return }
            let full = NSRange(location: 0, length: storage.length)
            storage.beginEditing()
            storage.addAttribute(.foregroundColor, value: NSColor.textColor, range: full)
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
            storage.endEditing()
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
        return scroll
    }
    func updateNSView(_ scroll: NSScrollView, context: Context) {
        let view = scroll.documentView as! NSTextView
        context.coordinator.owner = self; view.isEditable = editable
        if view.string != text {
            view.string = text
            if context.coordinator.file != file { view.undoManager?.removeAllActions(); context.coordinator.file = file }
            context.coordinator.schedule(view)
        }
    }
}
#endif
