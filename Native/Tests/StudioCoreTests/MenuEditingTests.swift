import Foundation
import XCTest
@testable import StudioCore
final class MenuEditingTests: XCTestCase {
    func testSourcePatchPreservesTemplateAndIsReplaceable() throws {
        let source = "<button id=\"play\" data-action=\"title:{{ titles[0].id }}\">Play</button>"
        let once = try MenuSourcePatch.applying(to: source, buttonID: "play", box: [96, 54, 200, 80])
        let twice = try MenuSourcePatch.applying(to: once, buttonID: "play", box: [104, 62, 208, 88])
        XCTAssertTrue(twice.hasPrefix(source)); XCTAssertTrue(twice.contains("left: 104px"))
        XCTAssertEqual(twice.components(separatedBy: "<!-- OpenDisc geometry play -->").count, 2)
        XCTAssertThrowsError(try MenuSourcePatch.applying(to: source, buttonID: "x</style>", box: [0, 0, 8, 8]))
        XCTAssertThrowsError(try MenuSourcePatch.applying(to: source, buttonID: "play", box: [1900, 0, 100, 80]))
    }
    func testSpatialWrapAndExplicitLink() throws {
        let json = #"{"pages":[{"id":"main","buttons":[{"id":"a","label":"A","action":"close","box":[100,100,100,40],"nav":{}},{"id":"b","label":"B","action":"close","box":[300,100,100,40],"nav":{"up":"a"}}]}],"popups":{}}"#
        let page = try JSONDecoder().decode(CompiledMenuModel.self, from: Data(json.utf8)).pages[0]
        let links = NativeMenuNavigation.links(for: page.buttons)
        XCTAssertEqual(links["a"]?["right"], "b"); XCTAssertEqual(links["b"]?["right"], "a")
        XCTAssertEqual(links["b"]?["up"], "a"); XCTAssertEqual(links["a"]?["up"], "a")
    }
}
