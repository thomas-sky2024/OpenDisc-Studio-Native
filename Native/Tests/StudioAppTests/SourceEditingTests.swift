#if os(macOS)
import Foundation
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
}
#endif
