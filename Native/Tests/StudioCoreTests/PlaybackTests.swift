#if os(macOS)
import Foundation
import AVFoundation
import XCTest
@testable import StudioCore
final class PlaybackTests: XCTestCase {
    @MainActor func testPlayableSeekingAndUnsupportedFallback() async throws {
        let fm = FileManager.default
        let ffmpeg = "/opt/homebrew/bin/ffmpeg"
        guard fm.isExecutableFile(atPath: ffmpeg) else { throw XCTSkip("FFmpeg fixture generator unavailable") }
        let root = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try fm.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: root) }
        let source = root.appendingPathComponent("preview.mp4")
        let process = Process(); process.executableURL = URL(fileURLWithPath: ffmpeg)
        process.arguments = ["-v", "error", "-f", "lavfi", "-i", "color=s=320x240:r=24:d=2", "-c:v", "libx264", "-threads", "2", "-pix_fmt", "yuv420p", source.path]
        process.standardError = FileHandle.nullDevice; try process.run(); process.waitUntilExit()
        XCTAssertEqual(process.terminationStatus, 0)
        let before = try Data(contentsOf: source)
        let preview = SourcePlayback()
        let loaded = await preview.load(source); XCTAssertTrue(loaded, preview.message)
        XCTAssertEqual(preview.duration, 2, accuracy: 0.05)
        let seek = await preview.seek(seconds: 1); XCTAssertTrue(seek)
        XCTAssertEqual(preview.player?.currentTime().seconds ?? -1, 1, accuracy: 0.05)
        preview.stop(); XCTAssertNil(preview.player)
        let bad = root.appendingPathComponent("unsupported.264"); try Data("invalid AVC".utf8).write(to: bad)
        let rejected = await preview.load(bad); XCTAssertFalse(rejected); XCTAssertNil(preview.player)
        XCTAssertTrue(preview.message.contains("AVFoundation") || preview.message.contains("could not"))
        XCTAssertEqual(try Data(contentsOf: source), before)
    }
}
#endif
