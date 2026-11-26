import Foundation
import XCTest
@testable import StudioCore

final class CancellationTests: XCTestCase {
    func testCancellationCleansUpAndStopsChildProcess() async throws {
        let fm = FileManager.default, python = URL(fileURLWithPath: "/usr/bin/python3")
        guard fm.isExecutableFile(atPath: python.path) else { throw XCTSkip("No system Python") }
        let root = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try fm.createDirectory(at: root.appendingPathComponent("tools"), withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: root) }
        let repository = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        try fm.copyItem(at: repository.appendingPathComponent("tools/native_job.py"), to: root.appendingPathComponent("tools/native_job.py"))
        let script = """
        import pathlib, subprocess, sys, time
        root = pathlib.Path(__file__).resolve().parents[1]
        staging = root / '.test-staging'
        staging.mkdir()
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
        try:
            print('READY', flush=True)
            time.sleep(30)
        finally:
            child.wait(timeout=3)
            staging.rmdir()
            (root / 'cleaned').write_text(str(child.returncode))
        """
        try script.write(to: root.appendingPathComponent("tools/runtime_diagnostics.py"), atomically: true, encoding: .utf8)
        let ready = expectation(description: "Streamed output before completion")
        let task = Task { try await Engine(.init(root: root, python: python)).run(.diagnostics) { output in if output.contains("READY") { ready.fulfill() } } }
        await fulfillment(of: [ready], timeout: 8)
        task.cancel()
        do { _ = try await task.value; XCTFail("Expected cancellation") } catch is CancellationError {} catch { XCTFail("\(error)") }
        XCTAssertFalse(fm.fileExists(atPath: root.appendingPathComponent(".test-staging").path))
        XCTAssertEqual(try String(contentsOf: root.appendingPathComponent("cleaned"), encoding: .utf8), "-15")
    }
}
