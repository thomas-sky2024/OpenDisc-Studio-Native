// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import XCTest
import SwiftUI
import AppKit
import StudioCore
@testable import OpenDiscNative

final class VisualDesignerTests: XCTestCase {
    @MainActor func testSessionHydratesCanvasAndEditableProperties() async throws {
        _ = NSApplication.shared
        let json = ##"{"document":{"format":"opendisc-script-design","version":1,"engine":"hdmv","preset":"cinema","main":"main","end_mode":"chain","order":["film"],"pages":[{"id":"main","name":"Main","color":"#111820","secondary":"#35485C","gradient":true,"image":"","image_opacity":65,"elements":[{"id":"play","kind":"button","label":"Play Film","action":"menu:main","box":[120,340,720,84],"font_size":32,"radius":8,"normal":{"fill":"#202A36","text":"#FFFFFF","border":"#202A36","opacity":100},"selected":{"fill":"#E6C98A","text":"#18202A","border":"#E6C98A","opacity":100},"activated":{"fill":"#FFFFFF","text":"#18202A","border":"#FFFFFF","opacity":100}}]}]},"targets":[]}"##
        let session = try JSONDecoder().decode(VisualMenuSession.self, from: Data(json.utf8))
        let studio = Studio()
        let host = NSHostingView(rootView: VisualMenuDesigner(studio: studio,project: URL(fileURLWithPath: "/tmp/fixture.bdproj"),source: nil,initialSession: session,initialWorkspace:"layout"))
        let window = NSWindow(contentRect: NSRect(x:0,y:0,width:1140,height:720),styleMask:[.borderless],backing:.buffered,defer:false)
        window.isReleasedWhenClosed = false; window.contentView = host
        defer { window.close() }
        host.layoutSubtreeIfNeeded()
        try await Task.sleep(nanoseconds: 250_000_000)
        host.layoutSubtreeIfNeeded()
        let views = descendants(host)
        XCTAssertTrue(views.contains { ($0 as? NSTextView)?.string == "Play Film" }, "Selected element must hydrate its editable text inspector")
        XCTAssertGreaterThanOrEqual(views.compactMap { $0 as? NSScrollView }.count,3,"Pages, draft and property controls must have bounded scrollable panes")
        XCTAssertLessThanOrEqual(host.fittingSize.width,1141)
        XCTAssertLessThanOrEqual(host.fittingSize.height,721)
        XCTAssertFalse(studio.dirty)
        XCTAssertNotNil(studio.visualDesignerUndo, "Keyboard undo must stay inside the active designer")
    }

    @MainActor func testDesignerUndoRoutingDoesNotOpenAnotherProject() {
        _ = NSApplication.shared
        let studio = Studio()
        var calls: [Bool] = []
        studio.visualDesignerUndo = { calls.append($0) }
        studio.undoFocused(); studio.undoFocused(true)
        XCTAssertEqual(calls,[false,true])
        XCTAssertNil(studio.project)
        XCTAssertFalse(studio.busy)
    }

    @MainActor func testOpeningSourceAfterTitleImportAutosavesCompleteOrderAndRequiresExport() async throws {
        _ = NSApplication.shared
        let repo=URL(fileURLWithPath:#filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        let python=repo.appendingPathComponent(".venv/bin/python")
        guard FileManager.default.isExecutableFile(atPath:python.path) else { throw XCTSkip("Repository Python environment required") }
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
        defer { try? FileManager.default.removeItem(at:root) }
        let project=root.appendingPathComponent("added-title.bdproj"),source=root.appendingPathComponent("Source")
        let process=Process();process.executableURL=python;process.currentDirectoryURL=repo
        process.arguments=["-c","from core.disc_model import DiscProject,FilmNode; from core.visual_designer import seed,save_design; import sys; p=DiscProject(films=[FilmNode('film','Original',fps=24)]); save_design(seed(p),p,sys.argv[2]); p.films.append(FilmNode('new-film','Added title',fps=24)); p.save_to_file(sys.argv[1])",project.path,source.path]
        try process.run();process.waitUntilExit();XCTAssertEqual(process.terminationStatus,0)
        let original=try Data(contentsOf:source.appendingPathComponent("visual-design.json"))
        let baseline=try JSONDecoder().decode(VisualMenuDocument.self,from:original)
        let store=VisualDraftStore(root:root.appendingPathComponent("Recovery")),studio=Studio()
        studio.root=repo.path;studio.python=python.path;studio.project=project
        let host=NSHostingView(rootView:VisualMenuDesigner(studio:studio,project:project,source:source,draftStore:store))
        let window=NSWindow(contentRect:NSRect(x:0,y:0,width:1140,height:720),styleMask:[.borderless],backing:.buffered,defer:false)
        window.isReleasedWhenClosed=false;window.contentView=host
        defer { window.close() }
        var draft:VisualDraft?
        for _ in 0..<30 {
            try await Task.sleep(nanoseconds:100_000_000)
            host.layoutSubtreeIfNeeded()
            draft=try await store.latest(project:project,source:source)
            if draft?.document.order==["film","new-film"] { break }
        }
        let saved=try XCTUnwrap(draft)
        XCTAssertEqual(saved.document.order,["film","new-film"])
        XCTAssertEqual(saved.document.pages,baseline.pages)
        XCTAssertTrue(saved.needsExport)
        XCTAssertTrue(studio.visualSourceNeedsExport,"The old source must not be offered for building after reconciliation")
        XCTAssertEqual(try Data(contentsOf:source.appendingPathComponent("visual-design.json")),original)
    }

    @MainActor private func descendants(_ view:NSView) -> [NSView] {
        [view] + view.subviews.flatMap { descendants($0) }
    }
}
#endif
