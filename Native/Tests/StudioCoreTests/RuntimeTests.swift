import Foundation
import XCTest
@testable import StudioCore

final class RuntimeTests: XCTestCase {
    func testCheckoutDiscoveryAndLocalPython() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root.appendingPathComponent("tools"), withIntermediateDirectories: true)
        try FileManager.default.createDirectory(at: root.appendingPathComponent(".venv/bin"), withIntermediateDirectories: true)
        try Data().write(to: root.appendingPathComponent("tools/native_bridge.py"))
        let python = root.appendingPathComponent(".venv/bin/python")
        try Data().write(to: python)
        try FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: python.path)
        let c = RuntimeDiscovery.configuration(environment: [:], executable: root.appendingPathComponent("Native/dist/App.app/Contents/MacOS/App"), workingDirectory: URL(fileURLWithPath: "/"))
        XCTAssertEqual(c.root.path, root.path)
        XCTAssertEqual(c.python.path, python.path)
    }
    func testExplicitEnvironmentOverridesSettings() {
        let c = RuntimeDiscovery.configuration(environment: ["OPENDISC_BACKEND": "/custom", "OPENDISC_PYTHON": "/python"], savedRoot: "/old", savedPython: "/old/python", executable: URL(fileURLWithPath: "/App"), workingDirectory: URL(fileURLWithPath: "/"))
        XCTAssertEqual(c.root.path, "/custom")
        XCTAssertEqual(c.python.path, "/python")
    }
    func testBundledRuntimeIsRelativeAndRejectsTraversal() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root.appendingPathComponent("tools"), withIntermediateDirectories: true)
        try Data().write(to: root.appendingPathComponent("tools/native_bridge.py"))
        try Data().write(to: root.appendingPathComponent("runtime"))
        try #"{"python":"runtime","escape":"../elsewhere","absolute":"/usr/bin/python3"}"#.write(to: root.appendingPathComponent("runtime.json"), atomically: true, encoding: .utf8)
        let paths = RuntimeDiscovery.bundledPaths(at: root)
        XCTAssertEqual(paths["python"]?.path, root.resolvingSymlinksInPath().appendingPathComponent("runtime").path)
        XCTAssertNil(paths["escape"]); XCTAssertNil(paths["absolute"])
        let c = RuntimeDiscovery.configuration(environment: [:], savedRoot: "/missing", savedPython: "/old/python", executable: root.appendingPathComponent("App"), workingDirectory: root)
        XCTAssertEqual(c.root.path, root.path); XCTAssertEqual(c.python, paths["python"])
    }
}
