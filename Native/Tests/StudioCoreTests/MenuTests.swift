import XCTest
import Foundation
@testable import StudioCore
final class MenuTests:XCTestCase {
    func testPageLookup() throws {
        let json = #"{"pages":[{"id":"main","buttons":[{"id":"play","action":"title:one","label":"Play","box":[0,0,200,80],"nav":{}}]}],"popups":{"film":[{"id":"root","buttons":[]}]}}"#
        let model=try JSONDecoder().decode(CompiledMenuModel.self,from:Data(json.utf8))
        XCTAssertEqual(model.page(for:URL(fileURLWithPath:"/build/menus/main/hdmv-preview.png"))?.buttons.first?.action,"title:one")
        XCTAssertEqual(model.page(for:URL(fileURLWithPath:"/build/popups/film/root/preview.png"))?.id,"root")
        XCTAssertNil(model.page(for:URL(fileURLWithPath:"/build/menus/missing/preview.png")))
    }
}
