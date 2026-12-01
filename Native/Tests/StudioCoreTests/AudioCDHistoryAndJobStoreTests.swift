// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import Foundation
import XCTest
@testable import StudioCore

final class AudioCDHistoryAndJobStoreTests: XCTestCase {
    func testAudioCDHistoryUndoAndRedo() {
        var history = AudioCDHistory()
        var p1 = AudioCDProject()
        p1.title = "Album 1"
        p1.tracks = [AudioCDTrack(source: "/tmp/a.wav", title: "Track 1")]

        var p2 = p1
        p2.title = "Album 2"
        history.record(from: p1, to: p2)

        var p3 = p2
        p3.tracks.append(AudioCDTrack(source: "/tmp/b.wav", title: "Track 2"))
        history.record(from: p2, to: p3)

        XCTAssertTrue(history.canUndo)
        let u1 = history.restore(current: p3, redo: false)
        XCTAssertEqual(u1?.tracks.count, 1)
        XCTAssertEqual(u1?.title, "Album 2")
        history.record(from: p3, to: u1) // simulate SwiftUI onChange during restore

        let u2 = history.restore(current: u1!, redo: false)
        XCTAssertEqual(u2?.title, "Album 1")
        history.record(from: u1, to: u2)

        XCTAssertFalse(history.canUndo)
        XCTAssertTrue(history.canRedo)
        let r1 = history.restore(current: u2!, redo: true)
        XCTAssertEqual(r1?.title, "Album 2")
    }

    func testJobHistoryStorePersistsAndMarksRunningAsInterrupted() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }

        let store = JobHistoryStore(fileURL: root.appendingPathComponent("jobs.json"))
        store.save([
            StudioJobRecord(name: "Compile HDMV", state: "Completed"),
            StudioJobRecord(name: "Master export", state: "Running"),
            StudioJobRecord(name: "Verify assets", state: "Queued")
        ])

        let loaded = store.load()
        XCTAssertEqual(loaded.count, 3)
        XCTAssertEqual(loaded[0].state, "Completed")
        XCTAssertEqual(loaded[1].state, "Interrupted")
        XCTAssertEqual(loaded[2].state, "Interrupted")
    }
}
#endif
