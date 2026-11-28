import XCTest
import Foundation
@testable import StudioCore
final class EngineTests: XCTestCase {
    let p = URL(fileURLWithPath: "/tmp/my project;test.bdproj")
    func testArguments() {
        XCTAssertEqual(EngineCommand.visualTargets(p).arguments,["tools/native_bridge.py","visual-targets",p.path])
        XCTAssertEqual(EngineCommand.buildMenu(p,p,p).arguments,["tools/script_menu.py","build",p.path,p.path,p.path,"--simulate"])
        XCTAssertEqual(EngineCommand.master(p,p,"Disc; name","iso","BD-50").arguments.last,"BD-50")
        XCTAssertFalse(EngineCommand.exportCD(p,p,"both").arguments.contains("--accept-warnings"))
        XCTAssertTrue(EngineCommand.dataMaster(p,p,"DISC","iso","CD-700").arguments.contains("iso9660"))
    }
    func testJSON() throws {
        let data = Data(#"{"name":"Concert","profile":"bd-hd","films":[{"id":"f1","name":"Song","video":null,"audio":2,"subtitles":1,"chapters":3}],"menus":[]}"#.utf8)
        let s = try JSONDecoder().decode(DiscSummary.self,from:data); XCTAssertEqual(s.films[0].audio,2); XCTAssertNil(s.films[0].video)
    }
    func testVisualDesignUsesTemporaryPayloadFile() async throws {
        let python = URL(fileURLWithPath: "/usr/bin/python3")
        guard FileManager.default.isExecutableFile(atPath: python.path) else { throw XCTSkip("No system Python") }
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root.appendingPathComponent("tools"), withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let script = "import sys,json,pathlib\np=pathlib.Path(sys.argv[-1][1:])\nprint(json.loads(p.read_text())['value'])\nprint(p)\n"
        try script.write(to: root.appendingPathComponent("tools/native_bridge.py"), atomically: true, encoding: .utf8)
        let value = String(repeating: "a", count: 300000)
        let data = try JSONSerialization.data(withJSONObject: ["value": value])
        let result = try await Engine(.init(root: root, python: python)).run(.saveVisualMenu(p,p,String(decoding:data,as:UTF8.self)))
        let lines = result.output.split(separator: "\n")
        XCTAssertEqual(String(lines[0]), value)
        XCTAssertFalse(FileManager.default.fileExists(atPath: String(lines[1])), "Payload file must be removed after the job")
    }

    func testMissingPython() async throws {
        do { _ = try await Engine(.init(root:p,python:p)).run(.diagnostics); XCTFail("Expected missing Python") } catch { XCTAssertTrue(error.localizedDescription.contains("Python")) }
    }
    func testProcessArgumentsAndFailure() async throws {
        #if os(macOS)
        let python = URL(fileURLWithPath:"/usr/bin/python3")
        #else
        let python = URL(fileURLWithPath:"/usr/bin/python3")
        #endif
        guard FileManager.default.isExecutableFile(atPath:python.path) else {throw XCTSkip("No system Python")}
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString); defer {try? FileManager.default.removeItem(at:root)}
        try FileManager.default.createDirectory(at:root.appendingPathComponent("tools"),withIntermediateDirectories:true)
        let script=root.appendingPathComponent("tools/native_bridge.py")
        try "import sys\nprint(sys.argv[2])\nprint('x'*100000)\n".write(to:script,atomically:true,encoding:.utf8)
        let engine=Engine(.init(root:root,python:python)); let result=try await engine.run(.inspectProject(p)); XCTAssertTrue(result.output.hasPrefix(p.path)); XCTAssertGreaterThan(result.output.count,100000)
        try "import sys\nprint('failure',file=sys.stderr)\nsys.exit(9)\n".write(to:script,atomically:true,encoding:.utf8)
        do {_ = try await engine.run(.inspectProject(p));XCTFail("Expected failure")} catch {XCTAssertTrue(error.localizedDescription.contains("failure"));XCTAssertTrue(error.localizedDescription.contains("9"))}
    }
}
