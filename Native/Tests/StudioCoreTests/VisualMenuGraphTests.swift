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
}
