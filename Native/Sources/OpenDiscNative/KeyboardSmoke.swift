// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

/// Explicitly requested UI acceptance probe. Uses an isolated in-memory design;
/// never opens, edits or saves the user's project/draft. No global event injection.
@MainActor enum KeyboardSmoke {
    private static var started=false
    static func runIfRequested() {
        let env=ProcessInfo.processInfo.environment
        guard !started,let path=env["OPENDISC_KEYBOARD_SMOKE_REPORT"],path.hasPrefix("/") else { return }
        started=true
        Task { await run(path:path,quit:env["OPENDISC_KEYBOARD_SMOKE_QUIT"] == "1") }
    }
    private static func all(_ view:NSView) -> [NSView] { [view]+view.subviews.flatMap { all($0) } }
    private static func require<T>(_ value:T?,_ reason:String) throws -> T {
        guard let value else { throw NSError(domain:"OpenDiscKeyboardCheck",code:1,userInfo:[NSLocalizedDescriptionKey:reason]) };return value
    }
    private static func settle() async { try? await Task.sleep(nanoseconds:200_000_000) }
    private static func key(_ value:String,in window:NSWindow,code:UInt16=0) throws {
        let codes: [Character:UInt16] = ["h":4,"e":14,"l":37,"o":31,"m":46,"n":45,"u":32]
        for character in value {
            let text=String(character)
            let event=try require(NSEvent.keyEvent(with:.keyDown,location:.zero,modifierFlags:[],timestamp:ProcessInfo.processInfo.systemUptime,windowNumber:window.windowNumber,context:nil,characters:text,charactersIgnoringModifiers:text,isARepeat:false,keyCode:codes[character] ?? code),"Cannot create local keyboard event")
            NSApp.sendEvent(event)
        }
    }
    private struct ProbeHost: View {
        let studio: Studio
        let session: VisualMenuSession
        @State private var presented=true
        var body: some View {
            Text("Keyboard acceptance check · no user project is opened")
                .frame(width:900,height:500)
                .sheet(isPresented:$presented) {
                    VisualMenuDesigner(studio:studio,project:FileManager.default.temporaryDirectory.appendingPathComponent("OpenDisc-Keyboard-Check.bdproj"),source:nil,initialSession:session,initialWorkspace:"layout")
                }
        }
    }
    private static func run(path:String,quit:Bool) async {
        var report: [String:Any]=["passed":false,"method":"Foreground .app; NSApplication key dispatch; isolated actual VisualMenuDesigner","version":Bundle.main.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "raw"]
        var probe:NSWindow?
        do {
            let json=##"{"document":{"format":"opendisc-script-design","version":1,"engine":"hdmv","preset":"sidebar","main":"main","end_mode":"chain","order":["film"],"pages":[{"id":"main","name":"CCC","color":"#F5F5F7","secondary":"#DFEAF7","gradient":true,"image":"","image_opacity":65,"elements":[{"id":"heading","kind":"text","label":"CCC","action":"","box":[800,120,980,160],"font_size":56,"radius":0,"normal":{"fill":"#FFFFFF","text":"#1D1D1F","border":"#D1D5DB","opacity":100},"selected":{"fill":"#007AFF","text":"#FFFFFF","border":"#007AFF","opacity":100},"activated":{"fill":"#0059C7","text":"#FFFFFF","border":"#0059C7","opacity":100}},{"id":"play","kind":"button","label":"Play Film","action":"title:film","box":[120,140,560,104],"font_size":32,"radius":18,"normal":{"fill":"#FFFFFF","text":"#1D1D1F","border":"#D1D5DB","opacity":100},"selected":{"fill":"#007AFF","text":"#FFFFFF","border":"#007AFF","opacity":100},"activated":{"fill":"#0059C7","text":"#FFFFFF","border":"#0059C7","opacity":100}}]}]},"targets":[{"id":"title:film","label":"Play · Test film"}]}"##
            let session=try JSONDecoder().decode(VisualMenuSession.self,from:Data(json.utf8))
            let studio=Studio()
            if let resources=Bundle.main.resourceURL {
                let backend=resources.appendingPathComponent("Backend")
                if FileManager.default.fileExists(atPath:backend.appendingPathComponent("runtime.json").path) { studio.root=backend.path }
            }
            report["backend_root"]=studio.root
            let host=NSHostingView(rootView:ProbeHost(studio:studio,session:session))
            let parent=NSWindow(contentRect:NSRect(x:0,y:0,width:900,height:500),styleMask:[.titled,.closable],backing:.buffered,defer:false)
            probe=parent;parent.isReleasedWhenClosed=false;parent.title="OpenDisc keyboard check · isolated test design";parent.contentView=host;parent.center()
            NSApp.activate();parent.makeKeyAndOrderFront(nil)
            for _ in 0..<20 { await settle();if NSApp.isActive && parent.attachedSheet?.isKeyWindow == true { break } }
            let window=try require(parent.attachedSheet,"Designer sheet did not open")
            let content=try require(window.contentView,"Designer sheet has no content")
            report["designer_is_sheet"]=window.sheetParent === parent
            report["activation_policy"]=NSApp.activationPolicy().rawValue
            report["app_active"]=NSApp.isActive
            report["frontmost_own_process"]=NSWorkspace.shared.frontmostApplication?.processIdentifier == ProcessInfo.processInfo.processIdentifier
            report["key_window"]=window.isKeyWindow
            guard NSApp.activationPolicy() == .regular,NSApp.isActive,window.isKeyWindow else {
                throw NSError(domain:"OpenDiscKeyboardCheck",code:2,userInfo:[NSLocalizedDescriptionKey:"Application did not own foreground keyboard focus"])
            }
            content.layoutSubtreeIfNeeded()
            let canvas=try require(all(content).compactMap { $0 as? VisualCanvasHitView }.first,"Layout canvas not ready")
            canvas.select(["heading"], "heading");await settle()
            let editor=try require(all(content).compactMap { $0 as? NSTextView }.first { $0.string == "CCC" },"Heading text editor not ready")
            guard window.makeFirstResponder(editor) else { throw NSError(domain:"OpenDiscKeyboardCheck",code:3,userInfo:[NSLocalizedDescriptionKey:"Text editor cannot become first responder"]) }
            report["editor_is_first_responder"]=window.firstResponder === editor
            editor.selectAll(nil)
            try key("hello",in:window);await settle()
            report["editor_actual_text"]=editor.string
            report["text_editor_received_keys"]=editor.string == "hello"
            report["text_binding_updated"]=canvas.page?.elements.first { $0.id == "heading" }?.label == "hello"
            let field=try require(all(content).compactMap { $0 as? NSTextField }.first { $0.placeholderString == "Page name" },"Page name field not ready")
            field.selectText(nil)
            report["page_field_is_first_responder"]=field.currentEditor() != nil && window.firstResponder === field.currentEditor()
            try key("menu",in:window);await settle();try key("\t",in:window,code:48);await settle()
            report["page_field_actual_text"]=field.stringValue
            report["page_field_received_keys"]=field.stringValue == "menu"
            report["page_name_binding_updated"]=canvas.page?.name == "menu"
            report["custom_heading_preserved"]=canvas.page?.elements.first { $0.id == "heading" }?.label == "hello"
            let checks=["designer_is_sheet","app_active","frontmost_own_process","key_window","text_editor_received_keys","text_binding_updated","page_field_is_first_responder","page_field_received_keys","page_name_binding_updated","custom_heading_preserved"]
            report["passed"]=checks.allSatisfy { report[$0] as? Bool == true }
        } catch { report["error"]=error.localizedDescription }
        do { try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]).write(to:URL(fileURLWithPath:path),options:.withoutOverwriting) }
        catch { FileHandle.standardError.write(Data("Keyboard check report: \(error)\n".utf8)) }
        if let sheet=probe?.attachedSheet { probe?.endSheet(sheet) }
        probe?.close()
        if quit { NSApp.terminate(nil) }
    }
}
#endif
