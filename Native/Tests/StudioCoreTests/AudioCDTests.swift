#if os(macOS)
import Foundation
import XCTest
@testable import StudioCore

final class AudioCDTests: XCTestCase {
    func testCancellationRemovesUnpublishedStage() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("source.wav")
        let size = 2352*3000
        var data = Data()
        func tag(_ value: String) { data.append(contentsOf: value.utf8) }
        func n(_ value: Int, _ count: Int) { for i in 0..<count { data.append(UInt8(truncatingIfNeeded: value >> (i*8))) } }
        tag("RIFF"); n(size+36, 4); tag("WAVEfmt "); n(16, 4); n(1, 2); n(2, 2); n(44100, 4); n(176400, 4); n(4, 2); n(16, 2); tag("data"); n(size, 4); data.append(Data(repeating: 123, count: size)); try data.write(to: file)
        var project = AudioCDProject(); project.tracks = [AudioCDTrack(source: file.path)]
        let snapshot = project, parent = root.appendingPathComponent("output")
        let started = expectation(description: "Started writing PCM")
        let task = Task.detached {
            try NativeAudioCD.export(snapshot, parent: parent, mode: "both") { progress in
                if progress > 0 && progress < 0.1 { started.fulfill(); Thread.sleep(forTimeInterval: 0.05) }
            }
        }
        await fulfillment(of: [started], timeout: 8)
        task.cancel()
        do { _ = try await task.value; XCTFail("Expected cancellation") } catch is CancellationError {} catch { XCTFail("\(error)") }
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: parent.path), [])
        XCTAssertEqual(try Data(contentsOf: file), data)
    }
}
#endif
