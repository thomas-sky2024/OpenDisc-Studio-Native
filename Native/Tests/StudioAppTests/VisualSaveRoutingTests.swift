#if os(macOS)
import XCTest
@testable import OpenDiscNative

final class VisualSaveRoutingTests: XCTestCase {
    @MainActor func testCommandSaveTargetsActiveDesignerAndCloseGuardProtectsIt() {
        let studio=Studio();var called=0
        studio.visualDesignerActive=true;studio.visualDesignerSave={ called += 1 }
        studio.saveFocused();XCTAssertEqual(called,1);XCTAssertFalse(studio.dirty)
        studio.visualDesignerCanClose={ false }
        XCTAssertFalse(studio.canClose());XCTAssertTrue(studio.status.contains("Saving"))
        studio.visualDesignerCanClose={ true };XCTAssertTrue(studio.canClose())
    }
    @MainActor func testProjectSwitchCannotDestroyActiveDesigner() {
        let studio=Studio();let project=URL(fileURLWithPath:"/tmp/original.bdproj")
        studio.project=project;studio.visualDesignerActive=true
        studio.openDocument(URL(fileURLWithPath:"/tmp/other.bdproj"))
        studio.newProject(cd:false,blank:true)
        studio.saveProjectCopy()
        XCTAssertEqual(studio.project,project);XCTAssertFalse(studio.busy)
        XCTAssertTrue(studio.status.contains("Visual Designer"))
    }
}
#endif
