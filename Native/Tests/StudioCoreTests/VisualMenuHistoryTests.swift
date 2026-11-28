import XCTest
import Foundation
@testable import StudioCore
final class VisualMenuHistoryTests: XCTestCase {
    private func document() throws -> VisualMenuDocument {
        try JSONDecoder().decode(VisualMenuDocument.self,from:Data(#"{"format":"opendisc-script-design","version":1,"engine":"hdmv","preset":"cinema","main":"main","end_mode":"chain","order":["film"],"pages":[]}"#.utf8))
    }
    func testContinuousDragIsOneUndoAction() throws {
        let original = try document(); var moved = original; var history = VisualMenuHistory()
        history.beginDrag(original)
        moved.end_mode = "single"; history.record(from: original,to: moved)
        var final = moved; final.end_mode = "repeat"; history.record(from: moved,to: final)
        XCTAssertFalse(history.canUndo)
        history.endDrag(final); history.record(from: moved,to: final)
        XCTAssertTrue(history.canUndo)
        XCTAssertEqual(history.restore(current: final,redo: false),original)
        history.record(from: final,to: original)
        XCTAssertFalse(history.canUndo); XCTAssertTrue(history.canRedo)
        XCTAssertEqual(history.restore(current: original,redo: true),final)
    }
    func testNewEditClearsRedoAndZeroMovementAddsNoHistory() throws {
        let original = try document(); var changed = original; changed.end_mode = "single"
        var history = VisualMenuHistory()
        history.beginDrag(original); history.endDrag(original); XCTAssertFalse(history.canUndo)
        history.record(from: original,to: changed)
        _ = history.restore(current: changed,redo: false); history.record(from: changed,to: original)
        var next = original; next.end_mode = "repeat"; history.record(from: original,to: next)
        XCTAssertFalse(history.canRedo)
        XCTAssertEqual(history.restore(current: next,redo: false),original)
    }
}
