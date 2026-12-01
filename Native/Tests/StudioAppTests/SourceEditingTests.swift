#if os(macOS)
import Foundation
import SwiftUI
import AppKit
import XCTest
import StudioCore
@testable import OpenDiscNative

final class SourceEditingTests: XCTestCase {
    @MainActor func testExternalSourceChangeIsPreserved() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("main.html")
        try "original".write(to: file, atomically: true, encoding: .utf8)
        let studio = Studio(); studio.loadSource(root); studio.code = "my edit"; studio.dirty = true
        try "external change".write(to: file, atomically: true, encoding: .utf8)
        studio.saveCode()
        XCTAssertEqual(try String(contentsOf: file, encoding: .utf8), "external change")
        XCTAssertEqual(studio.code, "my edit"); XCTAssertTrue(studio.dirty)
        XCTAssertTrue(studio.status.contains("Source changed"))
    }
    @MainActor func testGeometryOnlyEditsSourceBufferUntilSaved() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("main.html"), original = "<button id=\"play\">{{ title }}</button>"
        try original.write(to: file, atomically: true, encoding: .utf8)
        let studio = Studio(); studio.loadSource(root)
        let model = try JSONDecoder().decode(CompiledMenuModel.self, from: Data(#"{"pages":[{"id":"main","source_file":"main.html","buttons":[]}],"popups":{}}"#.utf8))
        studio.applyGeometry(model.pages[0], button: "play", box: [96, 54, 200, 80])
        XCTAssertTrue(studio.dirty); XCTAssertTrue(studio.code.contains("{{ title }}")); XCTAssertTrue(studio.code.contains("left: 96px"))
        XCTAssertEqual(try String(contentsOf: file, encoding: .utf8), original)
        studio.saveCode(); XCTAssertFalse(studio.dirty); XCTAssertEqual(try String(contentsOf: file, encoding: .utf8), studio.code)
    }
    @MainActor func testSourceEditorHasLineNumbersAndConvertsTabToSpaces() throws {
        _ = NSApplication.shared
        var code = "line1\nline2\nline3"
        let binding = Binding(get: { code }, set: { code = $0 })
        let editor = SourceEditor(text: binding, file: URL(fileURLWithPath: "/tmp/disc.yaml"), editable: true, jumpRequest: (line: 2, token: 1))
        let host = NSHostingView(rootView: editor)
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 500, height: 300), styleMask: [.borderless], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false; window.contentView = host
        defer { window.close() }
        host.layoutSubtreeIfNeeded()
        RunLoop.current.run(until: Date().addingTimeInterval(0.1))
        let scroll = try XCTUnwrap(descendants(host).compactMap { $0 as? NSScrollView }.first { $0.documentView is NSTextView })
        XCTAssertTrue(scroll.verticalRulerView is LineNumberRulerView)
        XCTAssertTrue(scroll.rulersVisible)
        let textView = try XCTUnwrap(scroll.documentView as? NSTextView)
        XCTAssertEqual(textView.selectedRange(), NSRange(location: 6, length: 5))
        _ = textView.delegate?.textView?(textView, doCommandBy: #selector(NSResponder.insertTab(_:)))
        XCTAssertTrue(textView.string.contains("\n  \n"))
    }
    @MainActor private func descendants(_ view: NSView) -> [NSView] {
        [view] + view.subviews.flatMap { descendants($0) }
    }
}
#endif
