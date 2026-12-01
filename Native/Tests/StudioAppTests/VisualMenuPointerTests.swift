// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import XCTest
import SwiftUI
import AppKit
import StudioCore
@testable import OpenDiscNative

final class VisualMenuPointerTests: XCTestCase {
    @MainActor private func fixture() throws -> VisualMenuSession {
        let raw=##"{"document":{"format":"opendisc-script-design","version":1,"engine":"hdmv","preset":"sidebar","main":"main","end_mode":"chain","order":["film-a","film-b"],"pages":[{"id":"main","name":"CCC","color":"#F5F5F7","secondary":"#DFEAF7","gradient":true,"image":"","image_opacity":65,"elements":[{"id":"choose","kind":"button","label":"Choose Film","action":"menu:detail","box":[120,140,560,104],"font_size":32,"radius":18,"normal":{"fill":"#FFFFFF","text":"#1D1D1F","border":"#D1D5DB","opacity":96},"selected":{"fill":"#007AFF","text":"#FFFFFF","border":"#007AFF","opacity":100},"activated":{"fill":"#0059C7","text":"#FFFFFF","border":"#0059C7","opacity":100}}]}]},"targets":[{"id":"title:film-a","label":"Play · Film A"},{"id":"title:film-b","label":"Play · Film B"},{"id":"chapter:film-a:c1","label":"Film A · Opening"}]}"##
        var session=try JSONDecoder().decode(VisualMenuSession.self,from:Data(raw.utf8))
        var heading=session.document.pages[0].elements[0]
        heading.id="heading";heading.kind="text";heading.label="CCC";heading.action="";heading.box=[800,120,980,160];heading.font_size=56;heading.radius=0
        var note=heading;note.id="note";note.label="Navigation and chapter settings";note.box=[800,320,980,260];note.font_size=26
        session.document.pages[0].elements += [heading,note]
        var detail=session.document.pages[0];detail.id="detail";detail.name="Film A";detail.film_id="film-a";detail.elements[0].action="title:film-a";detail.elements[0].label="Play Film A"
        var back=detail.elements[0];back.id="back";back.label="Back";back.action="menu:main";back.box=[120,930,300,72]
        var chapter=detail.elements[0];chapter.id="chapter";chapter.label="Opening chapter";chapter.action="chapter:film-a:c1";chapter.box=[120,300,560,104]
        detail.elements += [chapter,back];session.document.pages.append(detail)
        return session
    }
    @MainActor private func host(_ workspace:String,studio:Studio,store:VisualDraftStore? = nil) async throws -> (NSWindow,NSHostingView<VisualMenuDesigner>) {
        _ = NSApplication.shared
        let view=NSHostingView(rootView:VisualMenuDesigner(studio:studio,project:URL(fileURLWithPath:"/tmp/pointer-fixture.bdproj"),source:nil,initialSession:try fixture(),initialWorkspace:workspace,draftStore:store))
        let window=NSWindow(contentRect:NSRect(x:0,y:0,width:1140,height:720),styleMask:[.borderless],backing:.buffered,defer:false)
        window.isReleasedWhenClosed=false;window.contentView=view
        view.layoutSubtreeIfNeeded();try await settle();view.layoutSubtreeIfNeeded()
        return (window,view)
    }
    @MainActor private func settle() async throws { try await Task.sleep(nanoseconds:150_000_000) }
    @MainActor private func all(_ view:NSView) -> [NSView] { [view]+view.subviews.flatMap { all($0) } }
    @MainActor private func event(_ type:NSEvent.EventType,point:CGPoint,in view:NSView,count:Int=1) throws -> NSEvent {
        try XCTUnwrap(NSEvent.mouseEvent(with:type,location:view.convert(point,to:nil),modifierFlags:[],timestamp:0,windowNumber:view.window?.windowNumber ?? 0,context:nil,eventNumber:1,clickCount:count,pressure:1))
    }
    @MainActor private func click(_ view:VisualCanvasHitView,_ x:Double,_ y:Double) throws {
        let point=CGPoint(x:x*view.bounds.width/1920,y:y*view.bounds.width/1920)
        if let root=view.window?.contentView {
            XCTAssertTrue(root.hitTest(view.convert(point,to:root.superview)) === view,"The actual hosting hierarchy must deliver this click to the bounded canvas surface")
        }
        view.mouseDown(with:try event(.leftMouseDown,point:point,in:view));view.mouseUp(with:try event(.leftMouseUp,point:point,in:view))
    }
    @MainActor private func snapshot(_ view:NSView,name:String) throws {
        guard let folder=ProcessInfo.processInfo.environment["OPENDISC_DESIGN_SNAPSHOT_DIR"] else { return }
        let directory=URL(fileURLWithPath:folder);try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:true)
        view.layoutSubtreeIfNeeded();view.displayIfNeeded()
        let bitmap=try XCTUnwrap(view.bitmapImageRepForCachingDisplay(in:view.bounds));view.cacheDisplay(in:view.bounds,to:bitmap)
        try XCTUnwrap(bitmap.representation(using:.png,properties:[:])).write(to:directory.appendingPathComponent(name+".png"))
    }
    @MainActor func testCanvasClicksSelectSeparateButtonHeadingAndNoteInspectors() async throws {
        let (window,host)=try await host("layout",studio:Studio());defer { window.close() }
        let canvas=try XCTUnwrap(all(host).compactMap { $0 as? VisualCanvasHitView }.first)
        try click(canvas,900,160);try await settle()
        XCTAssertTrue(all(host).contains { ($0 as? NSTextView)?.string=="CCC" },"Heading click must reveal its text inspector")
        try click(canvas,900,400);try await settle()
        XCTAssertTrue(all(host).contains { ($0 as? NSTextView)?.string=="Navigation and chapter settings" })
        try click(canvas,200,190);try await settle()
        XCTAssertTrue(all(host).contains { ($0 as? NSTextView)?.string=="Choose Film" },"Later text layers must not intercept this button")
        XCTAssertNotNil(NSFont(name:"NotoSans-Regular",size:24),"Draft must register the same bundled family used by export")
        try snapshot(host,name:"layout-selection-font-colors")
    }
    @MainActor func testNativePageNameEditingUpdatesHeadingAndGraphWithoutChangingID() async throws {
        let studio=Studio();let (window,host)=try await host("connections",studio:studio);defer { window.close() }
        let canvas=try XCTUnwrap(all(host).compactMap { $0 as? VisualGraphCanvas }.first)
        let node=try XCTUnwrap(canvas.graph?.nodes.first { $0.id=="menu:main" })
        let point=CGPoint(x:(node.x+100)*canvas.zoom,y:(node.y+20)*canvas.zoom)
        canvas.mouseDown(with:try event(.leftMouseDown,point:point,in:canvas));canvas.mouseUp(with:try event(.leftMouseUp,point:point,in:canvas));try await settle()
        let name=try XCTUnwrap(all(host).compactMap { $0 as? NSTextField }.first { $0.placeholderString=="Page name" })
        name.stringValue="Bộ sưu tập mới"
        name.delegate?.controlTextDidChange?(Notification(name:NSControl.textDidChangeNotification,object:name));try await settle()
        XCTAssertEqual(canvas.graph?.nodes.first { $0.id=="menu:main" }?.title,"Bộ sưu tập mới")
        let heading=try XCTUnwrap(all(host).compactMap { $0 as? NSTextField }.first { $0.placeholderString=="Heading on screen" })
        XCTAssertEqual(heading.stringValue,"Bộ sưu tập mới")
        XCTAssertTrue(canvas.graph?.edges.contains { $0.source=="menu:main" && $0.target=="menu:detail" } == true)
    }

    @MainActor func testAutosaveAndCommandSRetainLatestTextAcrossEditorHosts() async throws {
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at:root) }
        let store=VisualDraftStore(root:root),studio=Studio()
        let (window,host)=try await host("layout",studio:studio,store:store)
        let canvas=try XCTUnwrap(all(host).compactMap { $0 as? VisualCanvasHitView }.first)
        try click(canvas,900,160);try await settle()
        let editor=try XCTUnwrap(all(host).compactMap { $0 as? NSTextView }.first { $0.string=="CCC" })
        editor.setSelectedRange(NSRange(location:0,length:editor.string.utf16.count))
        editor.insertText("Latest draft text",replacementRange:editor.selectedRange());try await settle()
        studio.saveFocused()
        try await Task.sleep(nanoseconds:650_000_000)
        let project=URL(fileURLWithPath:"/tmp/pointer-fixture.bdproj")
        let persisted=try await store.latest(project:project,source:nil)
        XCTAssertEqual(persisted?.document.pages[0].elements.first { $0.id=="heading" }?.label,"Latest draft text")
        XCTAssertTrue(studio.visualSourceNeedsExport);XCTAssertTrue(studio.visualDesignerCanClose?() ?? false)
        window.close()
        // Opening a fresh editor must show recovery, never autosave its older scaffold over the draft.
        let (second,secondHost)=try await self.host("layout",studio:Studio(),store:store)
        defer { second.close() }
        try await Task.sleep(nanoseconds:550_000_000)
        XCTAssertTrue(all(secondHost).compactMap { $0 as? VisualCanvasHitView }.isEmpty,"Recovery choice must precede showing the older design")
        let unchanged=try await store.latest(project:project,source:nil)
        XCTAssertEqual(unchanged?.id,persisted?.id,"Merely opening recovery must not replace the saved draft")
    }

    @MainActor func testPointerDragIsOneUndoAndRedo() async throws {
        let studio=Studio();let (window,host)=try await host("layout",studio:studio);defer { window.close() }
        let canvas=try XCTUnwrap(all(host).compactMap { $0 as? VisualCanvasHitView }.first)
        let scale=canvas.bounds.width/1920
        let start=CGPoint(x:200*scale,y:190*scale);let end=CGPoint(x:248*scale,y:214*scale)
        canvas.mouseDown(with:try event(.leftMouseDown,point:start,in:canvas))
        canvas.mouseDragged(with:try event(.leftMouseDragged,point:end,in:canvas))
        canvas.mouseUp(with:try event(.leftMouseUp,point:end,in:canvas));try await settle()
        XCTAssertEqual(canvas.page?.elements.first?.box,[168,164,560,104])
        studio.undoFocused();try await settle();XCTAssertEqual(canvas.page?.elements.first?.box,[120,140,560,104])
        studio.undoFocused(true);try await settle();XCTAssertEqual(canvas.page?.elements.first?.box,[168,164,560,104])
    }
    @MainActor func testGraphWireUpdatesSameDocumentAndUndoRestoresIt() async throws {
        let studio=Studio();let (window,host)=try await host("connections",studio:studio);defer { window.close() }
        let canvas=try XCTUnwrap(all(host).compactMap { $0 as? VisualGraphCanvas }.first)
        let graph=try XCTUnwrap(canvas.graph)
        let source=try XCTUnwrap(graph.nodes.first { $0.id=="menu:main" })
        let destination=try XCTUnwrap(graph.nodes.first { $0.id=="title:film-b" })
        let from=source.output("choose");let to=destination.input
        let start=CGPoint(x:from.x*canvas.zoom,y:from.y*canvas.zoom);let end=CGPoint(x:to.x*canvas.zoom,y:to.y*canvas.zoom)
        XCTAssertTrue(host.hitTest(canvas.convert(start,to:host.superview)) === canvas,"Node ports must receive pointer events through the scroll view")
        canvas.mouseDown(with:try event(.leftMouseDown,point:start,in:canvas))
        canvas.mouseDragged(with:try event(.leftMouseDragged,point:end,in:canvas))
        canvas.mouseUp(with:try event(.leftMouseUp,point:end,in:canvas));try await settle()
        XCTAssertTrue(canvas.graph?.edges.contains { $0.source=="menu:main" && $0.port=="choose" && $0.target=="title:film-b" } == true)
        studio.undoFocused();try await settle()
        XCTAssertTrue(canvas.graph?.edges.contains { $0.source=="menu:main" && $0.port=="choose" && $0.target=="menu:detail" } == true)
        try snapshot(host,name:"node-connections")
        try snapshot(canvas,name:"node-canvas")
    }
    @MainActor func testGraphHeaderDragPersistsPositionWithoutRewiring() async throws {
        let studio=Studio();let (window,host)=try await host("connections",studio:studio);defer { window.close() }
        let canvas=try XCTUnwrap(all(host).compactMap { $0 as? VisualGraphCanvas }.first)
        let node=try XCTUnwrap(canvas.graph?.nodes.first { $0.id=="menu:main" })
        let start=CGPoint(x:(node.x+100)*canvas.zoom,y:(node.y+20)*canvas.zoom)
        let end=CGPoint(x:start.x+64*canvas.zoom,y:start.y+32*canvas.zoom)
        canvas.mouseDown(with:try event(.leftMouseDown,point:start,in:canvas));canvas.mouseDragged(with:try event(.leftMouseDragged,point:end,in:canvas));canvas.mouseUp(with:try event(.leftMouseUp,point:end,in:canvas));try await settle()
        XCTAssertEqual(canvas.graph?.nodes.first { $0.id==node.id }?.x,node.x+64)
        XCTAssertTrue(canvas.graph?.edges.contains { $0.source=="menu:main" && $0.target=="menu:detail" } == true)
        studio.undoFocused();try await settle();XCTAssertEqual(canvas.graph?.nodes.first { $0.id==node.id }?.x,node.x)
    }
    @MainActor func testResizeHandleAndMultiSelectGroupMoveAndNudge() async throws {
        let studio = Studio(); let (window, host) = try await host("layout", studio: studio); defer { window.close() }
        let canvas = try XCTUnwrap(all(host).compactMap { $0 as? VisualCanvasHitView }.first)
        let scale = canvas.bounds.width / 1920

        // 1. Select 'choose' [120, 140, 560, 104] and drag bottom-right handle (680, 244) by (+64, +32)
        try click(canvas, 200, 190); try await settle()
        let brStart = CGPoint(x: 680 * scale, y: 244 * scale)
        let brEnd = CGPoint(x: (680 + 64) * scale, y: (244 + 32) * scale)
        canvas.mouseDown(with: try event(.leftMouseDown, point: brStart, in: canvas))
        canvas.mouseDragged(with: try event(.leftMouseDragged, point: brEnd, in: canvas))
        canvas.mouseUp(with: try event(.leftMouseUp, point: brEnd, in: canvas)); try await settle()
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "choose" }?.box, [120, 140, 624, 136])
        studio.undoFocused(); try await settle()
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "choose" }?.box, [120, 140, 560, 104])

        // 2. Shift-click 'heading' [800, 120, 980, 160] to multi-select both, then drag group by (+16, +24)
        let headPt = CGPoint(x: 900 * scale, y: 180 * scale)
        let shiftDown = try XCTUnwrap(NSEvent.mouseEvent(with: .leftMouseDown, location: canvas.convert(headPt, to: nil), modifierFlags: [.shift], timestamp: 0, windowNumber: window.windowNumber, context: nil, eventNumber: 2, clickCount: 1, pressure: 1))
        let shiftUp = try XCTUnwrap(NSEvent.mouseEvent(with: .leftMouseUp, location: canvas.convert(headPt, to: nil), modifierFlags: [.shift], timestamp: 0, windowNumber: window.windowNumber, context: nil, eventNumber: 3, clickCount: 1, pressure: 1))
        canvas.mouseDown(with: shiftDown); canvas.mouseUp(with: shiftUp); try await settle()
        XCTAssertEqual(canvas.selectedIDs, ["choose", "heading"])

        let dragStart = CGPoint(x: 200 * scale, y: 190 * scale)
        let dragEnd = CGPoint(x: (200 + 16) * scale, y: (190 + 24) * scale)
        canvas.mouseDown(with: try event(.leftMouseDown, point: dragStart, in: canvas))
        canvas.mouseDragged(with: try event(.leftMouseDragged, point: dragEnd, in: canvas))
        canvas.mouseUp(with: try event(.leftMouseUp, point: dragEnd, in: canvas)); try await settle()
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "choose" }?.box.prefix(2).map { $0 }, [136, 164])
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "heading" }?.box.prefix(2).map { $0 }, [816, 144])
        studio.undoFocused(); try await settle()
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "choose" }?.box.prefix(2).map { $0 }, [120, 140])
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "heading" }?.box.prefix(2).map { $0 }, [800, 120])

        // 3. Arrow-key nudge right by 8px
        let rightArrow = try XCTUnwrap(NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: [], timestamp: 0, windowNumber: window.windowNumber, context: nil, characters: "", charactersIgnoringModifiers: "", isARepeat: false, keyCode: 124))
        canvas.keyDown(with: rightArrow); try await settle()
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "choose" }?.box[0], 128)
        XCTAssertEqual(canvas.page?.elements.first { $0.id == "heading" }?.box[0], 808)
    }
}
#endif
