// SPDX-License-Identifier: GPL-3.0-or-later
import XCTest
@testable import StudioCore

final class VisualDraftStoreTests: XCTestCase {
    private func fixture() throws -> VisualMenuDocument {
        let raw=##"{"format":"opendisc-script-design","version":1,"engine":"hdmv","preset":"sidebar","main":"main","end_mode":"chain","order":["film"],"pages":[{"id":"main","name":"CCC","color":"#111820","secondary":"#35485C","gradient":true,"image":"","image_opacity":65,"elements":[{"id":"heading","kind":"text","label":"CCC","action":"","box":[800,120,980,160],"font_size":56,"radius":0,"normal":{"fill":"#202A36","text":"#FFFFFF","border":"#202A36","opacity":100},"selected":{"fill":"#E6C98A","text":"#18202A","border":"#E6C98A","opacity":100},"activated":{"fill":"#FFFFFF","text":"#18202A","border":"#FFFFFF","opacity":100}}]}]}"##
        return try JSONDecoder().decode(VisualMenuDocument.self,from:Data(raw.utf8))
    }
    private func directory() throws -> URL {
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
        addTeardownBlock { try? FileManager.default.removeItem(at:root) };return root
    }
    func testBackgroundTextStylesButtonsAndDeletedPageSurviveRestart() async throws {
        let root=try directory(),project=root.appendingPathComponent("film.bdproj"),source=root.appendingPathComponent("Source")
        try FileManager.default.createDirectory(at:source,withIntermediateDirectories:true)
        let original=source.appendingPathComponent("main.html");try Data("source unchanged".utf8).write(to:original)
        let image=root.appendingPathComponent("photo.png"),bytes=Data(base64Encoded:"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aMsoAAAAASUVORK5CYII=")!
        try bytes.write(to:image)
        var doc=try fixture();doc.pages[0].image=image.path
        var deleted=doc.pages[0];deleted.id="settings";doc.pages.append(deleted)
        var button=doc.pages[0].elements[0];button.id="play";button.kind="button";button.label="Xem phim";button.action="title:film";button.box=[120,140,560,104]
        doc.pages[0].elements.append(button);doc.pages.removeAll { $0.id=="settings" }
        doc.pages[0].elements[0].label="Tiêu đề đã sửa";doc.pages[0].elements[0].font_family="Liberation Sans";doc.pages[0].elements[0].font_weight=700
        doc.pages[0].elements[1].normal.fill="#123456";doc.node_positions=["menu:main":[128,256]]
        let store=VisualDraftStore(root:root.appendingPathComponent("Recovery"))
        _ = try await store.save(document:doc,project:project,source:source,needsExport:true)
        try FileManager.default.removeItem(at:image)
        let fresh=VisualDraftStore(root:root.appendingPathComponent("Recovery"))
        let restored=try await fresh.latest(project:project,source:source)
        let saved=try XCTUnwrap(restored)
        XCTAssertEqual(saved.document.pages.count,1);XCTAssertEqual(saved.document.pages[0].elements,doc.pages[0].elements)
        XCTAssertEqual(saved.document.node_positions,doc.node_positions);XCTAssertTrue(saved.needsExport)
        XCTAssertEqual(try Data(contentsOf:URL(fileURLWithPath:saved.document.pages[0].image)),bytes)
        XCTAssertEqual(try Data(contentsOf:original),Data("source unchanged".utf8))
    }
    func testIncompleteDesignCanBeSavedWithoutCompiling() async throws {
        let root=try directory(),project=root.appendingPathComponent("film.bdproj"),store=VisualDraftStore(root:root.appendingPathComponent("Recovery"))
        var doc=try fixture();doc.pages[0].name="";doc.pages[0].color="#";doc.pages[0].elements[0].box=[-40,80,200,100]
        _ = try await store.save(document:doc,project:project,source:nil,needsExport:true)
        let result=try await store.latest(project:project,source:nil)
        XCTAssertEqual(result?.document,doc)
    }
    func testCorruptNewestRevisionFallsBackAndFailedSaveKeepsLastGood() async throws {
        let root=try directory(),project=root.appendingPathComponent("film.bdproj"),store=VisualDraftStore(root:root.appendingPathComponent("Recovery"))
        var doc=try fixture();doc.pages[0].name="Before"
        _ = try await store.save(document:doc,project:project,source:nil,needsExport:true)
        doc.pages[0].name="After";_ = try await store.save(document:doc,project:project,source:nil,needsExport:true)
        let snapshots=store.location(project:project,source:nil).appendingPathComponent("snapshots")
        let files=try FileManager.default.contentsOfDirectory(at:snapshots,includingPropertiesForKeys:nil).sorted { $0.lastPathComponent>$1.lastPathComponent }
        try Data("interrupted JSON".utf8).write(to:files[0])
        var restored=try await store.latest(project:project,source:nil);XCTAssertEqual(restored?.document.pages[0].name,"Before")
        doc.pages[0].image=root.appendingPathComponent("missing.png").path
        do { _ = try await store.save(document:doc,project:project,source:nil,needsExport:true);XCTFail("Missing first-use asset must fail") } catch {}
        restored=try await store.latest(project:project,source:nil);XCTAssertEqual(restored?.document.pages[0].name,"Before")
    }
    func testConcurrentSnapshotsAreBoundedAndRecoveryDismissIsExplicit() async throws {
        let root=try directory(),project=root.appendingPathComponent("film.bdproj"),store=VisualDraftStore(root:root.appendingPathComponent("Recovery")),doc=try fixture()
        try await withThrowingTaskGroup(of:Void.self) { group in
            for index in 0..<25 {
                var revision=doc;revision.pages[0].name="Revision \(index)"
                group.addTask { _ = try await store.save(document:revision,project:project,source:nil,needsExport:true) }
            }
            try await group.waitForAll()
        }
        let snapshots=store.location(project:project,source:nil).appendingPathComponent("snapshots")
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(at:snapshots,includingPropertiesForKeys:nil).count,20)
        let recovered=await store.recoverable(project:project);XCTAssertEqual(recovered.count,1)
        try await store.dismissRecovery(project:project,source:nil)
        let after=await store.recoverable(project:project);XCTAssertTrue(after.isEmpty)
        let retained=try await store.latest(project:project,source:nil);XCTAssertNotNil(retained);XCTAssertFalse(retained?.needsExport ?? true)
    }
    func testProjectCopiesCanFindCompatibleRecoveryButDifferentSourcesStaySeparate() async throws {
        let root=try directory(),a=root.appendingPathComponent("A.bdproj"),b=root.appendingPathComponent("B.bdproj"),source=root.appendingPathComponent("Source"),store=VisualDraftStore(root:root.appendingPathComponent("Recovery"))
        _ = try await store.save(document:fixture(),project:a,source:source,needsExport:true)
        let none=try await store.latest(project:a,source:nil);XCTAssertNil(none)
        let matches=await store.recoverable(project:b,filmIDs:["film"]);XCTAssertEqual(matches.count,1)
        let added=await store.recoverable(project:b,filmIDs:["film","new-film"])
        XCTAssertEqual(added.count,1,"Adding a title in a project revision must not hide its saved draft")
        var updated=try XCTUnwrap(added.first).document
        XCTAssertEqual(try updated.includeNewFilms(from:[.init(id:"title:film",label:"Film"),.init(id:"title:new-film",label:"New")]),["new-film"])
        XCTAssertEqual(updated.pages,try fixture().pages)
        let different=await store.recoverable(project:b,filmIDs:["other"]);XCTAssertTrue(different.isEmpty)
    }

    func testIndependentStoresDoNotOverwriteEachOthersRevisions() async throws {
        let root=try directory(),project=root.appendingPathComponent("film.bdproj"),recovery=root.appendingPathComponent("Recovery"),doc=try fixture()
        let first=VisualDraftStore(root:recovery),second=VisualDraftStore(root:recovery)
        async let a=first.save(document:doc,project:project,source:nil,needsExport:true)
        async let b=second.save(document:doc,project:project,source:nil,needsExport:true)
        let (left,right)=try await(a,b);XCTAssertNotEqual(left.id,right.id)
        let files=try FileManager.default.contentsOfDirectory(at:first.location(project:project,source:nil).appendingPathComponent("snapshots"),includingPropertiesForKeys:nil)
        XCTAssertEqual(files.count,2)
    }

    func testRecoveredImagesAndLatestEditsExportThroughRealBackend() async throws {
        let repo=URL(fileURLWithPath:#filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        let python=repo.appendingPathComponent(".venv/bin/python")
        guard FileManager.default.isExecutableFile(atPath:python.path) else { throw XCTSkip("Install the repository Python environment for the real backend round trip") }
        let root=try directory(),project=root.appendingPathComponent("film.bdproj"),image=root.appendingPathComponent("photo.png")
        let process=Process();process.executableURL=python;process.currentDirectoryURL=repo
        process.arguments=["-c","from core.disc_model import DiscProject,FilmNode; from PIL import Image; import sys; DiscProject(films=[FilmNode('film','Film',fps=24)]).save_to_file(sys.argv[1]); Image.new('RGB',(32,18),'navy').save(sys.argv[2])",project.path,image.path]
        try process.run();process.waitUntilExit();XCTAssertEqual(process.terminationStatus,0)
        let engine=Engine(.init(root:repo,python:python))
        let session=try await engine.run(.seedVisualMenu(project,"sidebar","soft-frost"))
        var doc=try JSONDecoder().decode(VisualMenuSession.self,from:Data(session.output.utf8)).document
        let source=root.appendingPathComponent("Source")
        _ = try await engine.run(.saveVisualMenu(project,source,String(decoding:JSONEncoder().encode(doc),as:UTF8.self)))
        let original=try Data(contentsOf:source.appendingPathComponent("visual-design.json"))
        doc.pages[0].image=image.path;doc.pages[0].name="Tên mới"
        doc.pages[0].elements[0].label="Tiêu đề mới";doc.pages[0].elements[0].font_family="Liberation Sans"
        for index in doc.pages.indices { doc.pages[index].elements.removeAll { $0.action == "menu:settings" } }
        doc.pages.removeAll { $0.id == "settings" };doc.node_positions=["menu:main":[128,256]]
        if let index=doc.pages[0].elements.firstIndex(where: { $0.kind == "button" }) { doc.pages[0].elements[index].label="Chọn phim mới" }
        let store=VisualDraftStore(root:root.appendingPathComponent("Recovery"))
        _ = try await store.save(document:doc,project:project,source:source,needsExport:true)
        try FileManager.default.removeItem(at:image)
        let restarted=VisualDraftStore(root:root.appendingPathComponent("Recovery"))
        let result=try await restarted.latest(project:project,source:source),saved=try XCTUnwrap(result)
        let export=root.appendingPathComponent("Exported")
        _ = try await engine.run(.saveVisualMenu(project,export,String(decoding:JSONEncoder().encode(saved.document),as:UTF8.self)))
        let loaded=try await engine.run(.loadVisualMenu(project,export))
        let reopened=try JSONDecoder().decode(VisualMenuSession.self,from:Data(loaded.output.utf8)).document
        XCTAssertEqual(reopened.pages.map(\.id),doc.pages.map(\.id));XCTAssertEqual(reopened.pages[0].elements,doc.pages[0].elements)
        XCTAssertEqual(reopened.pages[0].name,"Tên mới");XCTAssertEqual(reopened.node_positions,doc.node_positions)
        XCTAssertEqual(try Data(contentsOf:URL(fileURLWithPath:reopened.pages[0].image)),try Data(contentsOf:URL(fileURLWithPath:saved.document.pages[0].image)))
        XCTAssertEqual(try Data(contentsOf:source.appendingPathComponent("visual-design.json")),original)
    }
}
