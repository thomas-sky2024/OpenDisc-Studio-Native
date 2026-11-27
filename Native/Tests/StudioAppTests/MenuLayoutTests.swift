// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import XCTest
import AppKit
import SwiftUI
import StudioCore
@testable import OpenDiscNative

final class MenuLayoutTests: XCTestCase {
    /// An off-screen hosting window tests actual scroll geometry without driving
    /// the user's application, opening dialogs, or changing their project.
    @MainActor func testBuiltMenuCanScrollInShortWorkspace() throws {
        _ = NSApplication.shared
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let page = folder.appendingPathComponent("menus/main")
        try FileManager.default.createDirectory(at: page, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        let image = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1920, pixelsHigh: 1080,
                                     bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                                     colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        let preview = page.appendingPathComponent("preview.png")
        try image.representation(using: .png, properties: [:])!.write(to: preview)
        let studio = Studio()
        studio.build = folder; studio.previews = [preview]; studio.preview = preview
        studio.compiledModel = try JSONDecoder().decode(CompiledMenuModel.self, from: Data(#"{"pages":[{"id":"main","default":"play","buttons":[{"id":"play","label":"Play","action":"title:film","box":[96,54,200,80],"nav":{}}]}],"popups":{}}"#.utf8))
        let host = NSHostingView(rootView: MenuView(s: studio))
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 740, height: 350),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = host
        defer { window.close() }
        window.setContentSize(NSSize(width: 740, height: 350))
        host.layoutSubtreeIfNeeded()
        RunLoop.current.run(until: Date().addingTimeInterval(0.15))
        host.layoutSubtreeIfNeeded()
        let overflow = descendants(host).compactMap { $0 as? NSScrollView }.filter { scroll in
            guard let doc = scroll.documentView else { return false }
            return doc.bounds.height > scroll.contentView.bounds.height + 20 && scroll.contentView.bounds.height > 0
        }
        XCTAssertFalse(overflow.isEmpty, "Built-menu controls must overflow into a real scrollable document instead of clipping")
        guard let scroll = overflow.first, let doc = scroll.documentView else { return }
        let bottom = max(0, doc.bounds.height - scroll.contentView.bounds.height)
        scroll.contentView.scroll(to: NSPoint(x: 0, y: bottom))
        scroll.reflectScrolledClipView(scroll.contentView)
        XCTAssertGreaterThan(scroll.contentView.bounds.minY, 0, "The preview inspector must reach its lower controls")
    }

    @MainActor func testSourceFileListAndLongCodeReachTheirEnds() throws {
        _ = NSApplication.shared
        let studio = Studio()
        let root = URL(fileURLWithPath: "/tmp/MenuScrollFixture")
        studio.source = root
        studio.files = (0..<100).map { root.appendingPathComponent("page-\($0).html") }
        studio.selectedFile = studio.files[0]
        studio.code = (1...400).map { "<p>Source line \($0)</p>" }.joined(separator: "\n")
        let host = NSHostingView(rootView: MenuView(s: studio))
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 740, height: 500),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false; window.contentView = host
        defer { window.close() }
        window.setContentSize(NSSize(width: 740, height: 500))
        host.layoutSubtreeIfNeeded()
        RunLoop.current.run(until: Date().addingTimeInterval(0.2))
        host.layoutSubtreeIfNeeded()
        let scrolls = descendants(host).compactMap { $0 as? NSScrollView }
        let editor = try XCTUnwrap(scrolls.first { $0.documentView is NSTextView })
        let text = try XCTUnwrap(editor.documentView as? NSTextView)
        XCTAssertEqual(text.string, studio.code)
        text.layoutManager?.ensureLayout(for: text.textContainer!)
        XCTAssertGreaterThan(text.bounds.height, editor.contentSize.height, "Long source code must grow beyond its viewport")
        text.scrollRangeToVisible(NSRange(location: (text.string as NSString).length, length: 0))
        XCTAssertGreaterThan(editor.contentView.bounds.minY, 0, "The last source line must be reachable")
        let files = scrolls.filter { scroll in
            guard let doc = scroll.documentView, !(doc is NSTextView) else { return false }
            return scroll.convert(.zero, to: host).x < 350 && doc.bounds.height > scroll.contentSize.height + 100
        }
        XCTAssertFalse(files.isEmpty, "One hundred source files must fit in a scrollable list")
        if let list = files.first, let doc = list.documentView {
            list.contentView.scroll(to: NSPoint(x: 0, y: doc.bounds.height - list.contentSize.height))
            list.reflectScrolledClipView(list.contentView)
            XCTAssertGreaterThan(list.contentView.bounds.minY, 0, "The last source file must be reachable")
        }
        XCTAssertEqual(studio.code.split(separator: "\n").count, 400)
        XCTAssertFalse(studio.dirty, "Scrolling must not edit the source")
    }

    @MainActor private func descendants(_ view: NSView) -> [NSView] {
        [view] + view.subviews.flatMap { descendants($0) }
    }
}
#endif
