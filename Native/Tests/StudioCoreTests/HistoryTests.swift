import Foundation
import XCTest
@testable import StudioCore
final class HistoryTests: XCTestCase {
    func testUndoBranchAndSave() {
        let a = URL(fileURLWithPath: "/a"), b = URL(fileURLWithPath: "/b"), c = URL(fileURLWithPath: "/c")
        var h = ProjectHistory()
        XCTAssertNil(h.current); h.undo(); h.redo()
        h.reset(a); XCTAssertFalse(h.isDirty); XCTAssertNil(h.undoURL)
        h.append(b); XCTAssertTrue(h.isDirty); XCTAssertEqual(h.undoURL, a)
        h.undo(); XCTAssertFalse(h.isDirty); XCTAssertEqual(h.redoURL, b)
        h.append(c); XCTAssertNil(h.redoURL); XCTAssertEqual(h.revisions, [a, c])
        h.markSaved(b); XCTAssertFalse(h.isDirty)
        h.undo(); XCTAssertTrue(h.isDirty); h.redo(); XCTAssertFalse(h.isDirty)
        XCTAssertEqual(h.current, b)
    }
}
