// SPDX-License-Identifier: GPL-3.0-or-later
import XCTest
@testable import StudioCore

final class VisualMenuGraphTests: XCTestCase {
    private func fixture() throws -> VisualMenuDocument {
        let data = ##"{"format":"opendisc-script-design","version":1,"engine":"hdmv","preset":"sidebar","main":"main","end_mode":"chain","order":["film-a","film-b"],"pages":[{"id":"main","name":"CCC","color":"#111820","secondary":"#35485C","gradient":true,"image":"","image_opacity":65,"elements":[{"id":"heading","kind":"text","label":"CCC","action":"","box":[800,120,980,160],"font_size":56,"radius":0,"normal":{"fill":"#202A36","text":"#FFFFFF","border":"#202A36","opacity":100},"selected":{"fill":"#E6C98A","text":"#18202A","border":"#E6C98A","opacity":100},"activated":{"fill":"#FFFFFF","text":"#18202A","border":"#FFFFFF","opacity":100}}]}]}"##
        var doc=try JSONDecoder().decode(VisualMenuDocument.self,from:Data(data.utf8))
        var button=doc.pages[0].elements[0];button.id="choose";button.kind="button";button.label="Choose Film";button.action="menu:detail";button.box=[120,140,560,104]
        doc.pages[0].elements.append(button)
        var page=doc.pages[0];page.id="detail";page.name="Film A";page.film_id="film-a"
        page.elements[1].action="title:film-a";doc.pages.append(page)
        return doc
    }
    private var targets: [VisualMenuSession.Target] { [
        .init(id:"title:film-a",label:"Play · Film A"),.init(id:"title:film-b",label:"Play · Film B"),
        .init(id:"chapter:film-a:c1",label:"Film A · Opening"),.init(id:"audio:film-a:a1",label:"Film A · Vietnamese"),
        .init(id:"audio:film-b:a2",label:"Film B · English"),.init(id:"subtitle:film-a:off",label:"Film A · Subtitles off")
    ] }
    func testRenameChangesDefaultHeadingAndPreservesStableLinksAndCustomHeading() throws {
        var doc=try fixture();let old=doc
        doc.renamePage("main",to:"Bộ sưu tập")
        XCTAssertEqual(doc.pages[0].name,"Bộ sưu tập");XCTAssertEqual(doc.pages[0].elements[0].label,"Bộ sưu tập")
        XCTAssertEqual(doc.pages[0].id,"main");XCTAssertEqual(doc.pages[0].elements[1].action,"menu:detail")
        doc.pages[0].elements[0].label="Custom screen title";doc.renamePage("main",to:"Another name")
        XCTAssertEqual(doc.pages[0].elements[0].label,"Custom screen title")
        var history=VisualMenuHistory();history.record(from:old,to:doc)
        XCTAssertEqual(history.restore(current:doc,redo:false),old)
    }
    func testNewFilmsAppendWithoutChangingCustomOrderPagesOrConnections() throws {
        var doc=try fixture();doc.order.reverse()
        doc.node_positions=["menu:main":[128,256]]
        let original=doc
        let catalog=targets + [.init(id:"title:film-c",label:"New film C"),.init(id:"title:film-d",label:"New film D")]
        XCTAssertEqual(try doc.includeNewFilms(from:catalog),["film-c","film-d"])
        XCTAssertEqual(doc.order,["film-b","film-a","film-c","film-d"])
        XCTAssertEqual(doc.pages,original.pages)
        XCTAssertEqual(doc.node_positions,original.node_positions)
        XCTAssertNotEqual(doc,original,"Appending a film must mark the source as needing export")
        XCTAssertEqual(try doc.includeNewFilms(from:catalog),[])
        let graph=VisualMenuGraph(document:doc,targets:catalog)
        XCTAssertTrue(graph.nodes.contains { $0.id=="title:film-c" })
        XCTAssertTrue(graph.edges.contains { $0.source=="title:film-a" && $0.target=="title:film-c" && $0.kind=="playback" })
    }
    func testMissingOrDuplicateFilmsCannotSilentlyRewritePlayback() throws {
        for order in [["film-a","missing"],["film-a","film-a"],[]] {
            var doc=try fixture();doc.order=order;let before=doc
            XCTAssertThrowsError(try doc.includeNewFilms(from:targets))
            XCTAssertEqual(doc,before)
        }
    }
    func testConnectEnforcesFilmScopeAndManagedPlaybackWithoutPartialChanges() throws {
        var doc=try fixture()
        try doc.connect(page:"main",element:"choose",to:"menu:detail",targets:targets)
        XCTAssertThrowsError(try doc.connect(page:"main",element:"choose",to:"audio:film-a:a1",targets:targets))
        XCTAssertEqual(doc.pages[0].elements[1].action,"menu:detail")
        try doc.connect(page:"detail",element:"choose",to:"audio:film-a:a1",targets:targets)
        XCTAssertEqual(doc.pages[1].elements[1].action,"audio:film-a:a1")
        XCTAssertThrowsError(try doc.connect(page:"detail",element:"choose",to:"audio:film-b:a2",targets:targets))
        XCTAssertThrowsError(try doc.connect(page:"detail",element:"choose",to:"menu:missing",targets:targets))
        doc.pages[1].elements[1].role="sequence"
        XCTAssertThrowsError(try doc.connect(page:"detail",element:"choose",to:"menu:main",targets:targets))
        XCTAssertEqual(doc.pages[1].elements[1].action,"audio:film-a:a1")
    }
    func testGraphMatchesCompilerPlaybackAndSeparatesAssetMembership() throws {
        var doc=try fixture()
        try doc.connect(page:"detail",element:"choose",to:"chapter:film-a:c1",targets:targets)
        let graph=VisualMenuGraph(document:doc,targets:targets)
        XCTAssertTrue(graph.edges.contains { $0.source=="menu:detail" && $0.port=="choose" && $0.target=="chapter:film-a:c1" && $0.kind=="action" })
        XCTAssertTrue(graph.edges.contains { $0.source=="title:film-a" && $0.target=="chapter:film-a:c1" && $0.kind=="contains" })
        XCTAssertFalse(graph.nodes.contains { $0.id=="audio:film-a:a1" })
        XCTAssertTrue(graph.edges.contains { $0.source=="title:film-a" && $0.target=="title:film-b" && $0.kind=="playback" })
        XCTAssertTrue(graph.edges.contains { $0.source=="title:film-b" && $0.target=="menu:main" && $0.kind=="playback" })
        doc.end_mode="single"
        XCTAssertEqual(VisualMenuGraph(document:doc,targets:targets).edges.filter { $0.kind=="playback" && $0.target=="menu:main" }.count,2)
        doc.end_mode="repeat"
        XCTAssertTrue(VisualMenuGraph(document:doc,targets:targets).edges.contains { $0.source=="title:film-b" && $0.target=="title:film-a" && $0.kind=="playback" })
        XCTAssertTrue(VisualMenuGraph(document:doc,targets:targets,includeUnusedAssets:true).nodes.contains { $0.id=="audio:film-b:a2" })
    }
    func testNodePositionsAndTypographyRoundTripWithoutChangingActions() throws {
        var doc=try fixture();let action=doc.pages[0].elements[1].action
        doc.node_positions=["menu:main":[128,256]]
        doc.pages[0].elements[0].font_family="Liberation Sans";doc.pages[0].elements[0].font_weight=700;doc.pages[0].elements[0].italic=true
        let copy=try JSONDecoder().decode(VisualMenuDocument.self,from:JSONEncoder().encode(doc))
        XCTAssertEqual(copy,doc)
        let node=try XCTUnwrap(VisualMenuGraph(document:copy,targets:targets).nodes.first { $0.id=="menu:main" })
        XCTAssertEqual(node.x,128);XCTAssertEqual(node.y,256);XCTAssertEqual(node.ports.first?.target,action)
        let at=copy.element(at:CGPoint(x:200,y:190),on:"main")
        XCTAssertEqual(at?.id,"choose")
    }
    func testPageLayoutAlignDistributeMoveAndDuplicate() throws {
        var doc = try fixture()
        var extra1 = doc.pages[0].elements[1]; extra1.id = "b1"; extra1.box = [120, 140, 200, 80]; extra1.role = "sequence"
        var extra2 = extra1; extra2.id = "b2"; extra2.box = [400, 220, 200, 80]; extra2.role = nil
        var extra3 = extra1; extra3.id = "b3"; extra3.box = [900, 180, 200, 80]; extra3.role = nil
        doc.pages[0].elements = [extra1, extra2, extra3]

        doc.pages[0].alignElements(ids: ["b1", "b2", "b3"], alignment: .top)
        XCTAssertEqual(doc.pages[0].elements.map { $0.box[1] }, [140, 140, 140])

        doc.pages[0].distributeElements(ids: ["b1", "b2", "b3"], axis: .horizontal)
        XCTAssertEqual(doc.pages[0].elements[1].box[0], 512) // midway between 120 and 900, snapped to 8px

        doc.pages[0].moveElements(ids: ["b1", "b2"], dx: -100, dy: 0)
        // b1 starts at 120, safeMinX is 96 -> group clamped to dx = -24, preserving spacing
        XCTAssertEqual(doc.pages[0].elements[0].box[0], 96)
        XCTAssertEqual(doc.pages[0].elements[1].box[0], 488)

        let created = doc.pages[0].duplicateElements(ids: ["b1"])
        XCTAssertEqual(created.count, 1)
        let dup = try XCTUnwrap(doc.pages[0].elements.first { $0.id == created[0] })
        XCTAssertNil(dup.role)
        XCTAssertEqual(dup.box, [120, 164, 200, 80])
    }

    func testReconcileStreamsAndSyncTrackPages() throws {
        var doc = try fixture()
        doc.pages[1].elements.append(
            VisualMenuElement(id: "note", kind: "text", role: nil, label: "1 chapters · 1 audio · 0 subtitles", action: "", box: [120, 80, 600, 40], font_size: 24, font_family: nil, font_weight: nil, italic: nil, radius: 0, normal: doc.pages[1].elements[0].normal, selected: doc.pages[1].elements[0].selected, activated: doc.pages[1].elements[0].activated)
        )
        var tracksPage = doc.pages[1]
        tracksPage.id = "tracks-1-1"
        tracksPage.name = "Film A · Tracks"
        var audioBtn = tracksPage.elements[1]
        audioBtn.id = "track-1"
        audioBtn.label = "Audio · ENG"
        audioBtn.action = "audio:film-a:a1"
        var brokenBtn = audioBtn
        brokenBtn.id = "track-2"
        brokenBtn.label = "Audio · JPN"
        brokenBtn.action = "audio:film-a:removed"
        tracksPage.elements = [tracksPage.elements[0], audioBtn, brokenBtn]
        doc.pages.append(tracksPage)
        doc.node_positions = ["menu:main": [128, 256], "audio:film-a:removed": [400, 400]]

        let updatedTargets: [VisualMenuSession.Target] = [
            .init(id: "title:film-a", label: "Play · Film A"),
            .init(id: "title:film-b", label: "Play · Film B"),
            .init(id: "audio:film-a:a1", label: "Film A · Audio · vie · a1"),
            .init(id: "audio:film-a:a2", label: "Film A · Audio · eng · a2"),
            .init(id: "audio:film-b:b1", label: "Film B · Audio · eng · b1")
        ]
        let summaryJSON = ##"{"name":"Test","profile":"bdmv","start":null,"films":[{"id":"film-a","name":"Film A","video":null,"end":null,"frameRate":null,"audio":2,"subtitles":0,"chapters":1,"audioItems":[{"id":"a1","path":"/a1.wav","lang":"vie"},{"id":"a2","path":"/a2.wav","lang":"eng"}],"subtitleItems":[],"chapterItems":[{"id":"c1","time":"00:00:00.000","name":null}]}],"menus":[]}"##
        let summary = try JSONDecoder().decode(DiscSummary.self, from: Data(summaryJSON.utf8))

        let report = doc.reconcileStreams(with: updatedTargets, films: summary.films)
        XCTAssertEqual(report.brokenButtons, 1)
        XCTAssertEqual(report.newStreamTargets, 2) // audio:film-a:a2 and audio:film-b:b1
        XCTAssertEqual(doc.node_positions, ["menu:main": [128, 256]])
        XCTAssertEqual(doc.pages[1].elements.first(where: { $0.id == "note" })?.label, "1 chapters · 2 audio · 0 subtitles")
        XCTAssertEqual(doc.pages[2].elements.first(where: { $0.id == "track-1" })?.label, "Audio · VIE")

        let synced = doc.syncTrackPages(from: updatedTargets)
        XCTAssertEqual(synced, 1)
        let trackActions = doc.pages[2].elements.filter { $0.kind == "button" }.map(\.action)
        XCTAssertEqual(trackActions, ["audio:film-a:a1", "audio:film-a:a2"])
        let afterSync = doc.streamSyncReport(with: updatedTargets)
        XCTAssertEqual(afterSync.brokenButtons, 0)
        XCTAssertEqual(afterSync.newStreamTargets, 1) // film-b track has no tracks page in fixture
    }

    func testCatalogCheckDetectsTrackAndLanguageChanges() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("catalog-check-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = #"[{"id":"title:film-a","label":"Play · Film A"},{"id":"audio:film-a:a1","label":"Film A · Audio · eng · a1"}]"#
        try catalog.write(to: dir.appendingPathComponent("target-catalog.json"), atomically: true, encoding: .utf8)

        let matchingJSON = ##"{"name":"Test","profile":"bdmv","start":null,"films":[{"id":"film-a","name":"Film A","video":null,"end":null,"frameRate":null,"audio":1,"subtitles":0,"chapters":0,"audioItems":[{"id":"a1","path":"/a1.wav","lang":"eng"}],"subtitleItems":[],"chapterItems":[]}],"menus":[]}"##
        let matching = try JSONDecoder().decode(DiscSummary.self, from: Data(matchingJSON.utf8))
        XCTAssertNil(VisualMenuCatalogCheck.outOfSyncSummary(source: dir, summary: matching))

        let langChangedJSON = ##"{"name":"Test","profile":"bdmv","start":null,"films":[{"id":"film-a","name":"Film A","video":null,"end":null,"frameRate":null,"audio":1,"subtitles":0,"chapters":0,"audioItems":[{"id":"a1","path":"/a1.wav","lang":"vie"}],"subtitleItems":[],"chapterItems":[]}],"menus":[]}"##
        let langChanged = try JSONDecoder().decode(DiscSummary.self, from: Data(langChangedJSON.utf8))
        XCTAssertNotNil(VisualMenuCatalogCheck.outOfSyncSummary(source: dir, summary: langChanged))

        let trackReplacedJSON = ##"{"name":"Test","profile":"bdmv","start":null,"films":[{"id":"film-a","name":"Film A","video":null,"end":null,"frameRate":null,"audio":1,"subtitles":0,"chapters":0,"audioItems":[{"id":"a2","path":"/a2.wav","lang":"eng"}],"subtitleItems":[],"chapterItems":[]}],"menus":[]}"##
        let trackReplaced = try JSONDecoder().decode(DiscSummary.self, from: Data(trackReplacedJSON.utf8))
        XCTAssertNotNil(VisualMenuCatalogCheck.outOfSyncSummary(source: dir, summary: trackReplaced))
    }
}
