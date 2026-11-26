#if os(macOS)
import AppKit
import XCTest
@testable import OpenDiscNative

final class WindowPolicyTests: XCTestCase {
    @MainActor final class OriginalDelegate: NSObject, NSWindowDelegate {
        var becameKey = 0
        func windowDidBecomeKey(_ notification: Notification) { becameKey += 1 }
    }
    @MainActor func testSwiftUILifecycleDelegateReceivesForwardedCallback() {
        let original = OriginalDelegate(), proxy = WindowPolicy.Coordinator(Studio())
        proxy.previous = original
        let selector = #selector(NSWindowDelegate.windowDidBecomeKey(_:))
        XCTAssertTrue(proxy.responds(to: selector))
        _ = proxy.perform(selector, with: Notification(name: NSWindow.didBecomeKeyNotification))
        XCTAssertEqual(original.becameKey, 1)
    }
}
#endif
