// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import CoreText
import StudioCore

/// The same redistributable font files are used in the draft and HTML export.
@MainActor enum VisualMenuFonts {
    static var loaded: Set<String> = []
    static func register(root: String) {
        let bundled=Bundle.main.resourceURL?.appendingPathComponent("Backend/assets/fonts")
        let directory=bundled.flatMap { FileManager.default.fileExists(atPath:$0.appendingPathComponent("NotoSans-Regular.ttf").path) ? $0 : nil }
            ?? URL(fileURLWithPath:root).appendingPathComponent("assets/fonts")
        for file in ["NotoSans-Regular.ttf","LiberationSans-Regular.ttf"] {
            let path = directory.appendingPathComponent(file)
            if !loaded.contains(path.path), FileManager.default.fileExists(atPath:path.path) {
                CTFontManagerRegisterFontsForURL(path as CFURL,.process,nil); loaded.insert(path.path)
            }
        }
    }
    static func font(_ item: VisualMenuElement, scale: Double) -> Font {
        var font = Font.custom(item.font_family == "Liberation Sans" ? "LiberationSans" : "NotoSans-Regular",fixedSize:Double(item.font_size)*scale)
        if item.font_weight == 700 { font = font.bold() }
        if item.italic == true { font = font.italic() }
        return font
    }
}

struct VisualDesignCanvas: View {
    let page: VisualMenuPage
    let selected: String?
    let state: String
    let guides: Bool
    let select: (String?) -> Void
    let move: (String, Int, Int) -> Void
    let beginDrag: () -> Void
    let endDrag: () -> Void
    let drop: (String, Int, Int) -> Void
    @State private var backgroundImage: NSImage?

    var body: some View {
        GeometryReader { proxy in
            let scale = proxy.size.width/1920
            ZStack(alignment: .topLeading) {
                Rectangle().fill(page.gradient ? AnyShapeStyle(LinearGradient(colors:[visualColor(page.color),visualColor(page.secondary)],startPoint:.topLeading,endPoint:.bottomTrailing)) : AnyShapeStyle(visualColor(page.color)))
                if let image = backgroundImage {
                    Image(nsImage:image).resizable().scaledToFill().frame(width:proxy.size.width,height:proxy.size.height).clipped().opacity(Double(page.image_opacity)/100)
                }
                ForEach(page.elements) { item in
                    if item.box.count == 4 {
                        let look = item.kind == "text" || item.id != selected ? item.normal : state == "selected" ? item.selected : state == "activated" ? item.activated : item.normal
                        Text(item.label).font(VisualMenuFonts.font(item,scale:scale))
                            .foregroundStyle(visualColor(look.text)).multilineTextAlignment(.leading)
                            .padding(.horizontal,item.kind == "button" ? 24*scale : 0)
                            .frame(width:max(1,Double(item.box[2])*scale),height:max(1,Double(item.box[3])*scale),alignment:item.kind == "button" ? .leading : .topLeading)
                            .background(item.kind == "button" ? visualColor(look.fill).opacity(Double(look.opacity)/100) : .clear)
                            .clipShape(RoundedRectangle(cornerRadius:Double(item.radius)*scale))
                            .overlay(RoundedRectangle(cornerRadius:Double(item.radius)*scale).stroke(selected == item.id && guides ? Color.accentColor : item.kind == "button" ? visualColor(look.border) : .clear,lineWidth:selected == item.id && guides ? 2 : 3*scale))
                            .offset(x:Double(item.box[0])*scale,y:Double(item.box[1])*scale)
                    }
                }
                if guides {
                    Rectangle().stroke(.white.opacity(0.4),style:StrokeStyle(lineWidth:1,dash:[4,4]))
                        .frame(width:proxy.size.width*0.9,height:proxy.size.height*0.9)
                        .offset(x:proxy.size.width*0.05,y:proxy.size.height*0.05)
                }
            }.frame(width:proxy.size.width,height:proxy.size.height,alignment:.topLeading).clipped().allowsHitTesting(false)
            VisualCanvasInteraction(page:page,select:select,move:move,beginDrag:beginDrag,endDrag:endDrag,drop:drop)
                .frame(width:proxy.size.width,height:proxy.size.height)
        }.aspectRatio(16.0/9.0,contentMode:.fit)
            .task(id:page.image) { backgroundImage=page.image.isEmpty ? nil : NSImage(contentsOfFile:page.image) }
    }
}

struct VisualCanvasInteraction: NSViewRepresentable {
    let page: VisualMenuPage
    let select: (String?) -> Void
    let move: (String,Int,Int) -> Void
    let beginDrag: () -> Void
    let endDrag: () -> Void
    var drop: ((String,Int,Int) -> Void)? = nil
    func makeNSView(context:Context) -> VisualCanvasHitView { VisualCanvasHitView() }
    func updateNSView(_ view:VisualCanvasHitView,context:Context) {
        view.page=page;view.select=select;view.move=move;view.beginDrag=beginDrag;view.endDrag=endDrag;view.drop=drop
    }
}

/// One bounded hit surface: later positioned SwiftUI layers cannot intercept other elements.
final class VisualCanvasHitView: NSView {
    var page: VisualMenuPage?
    var select: (String?) -> Void = { _ in }
    var move: (String,Int,Int) -> Void = { _,_,_ in }
    var beginDrag: () -> Void = {}
    var endDrag: () -> Void = {}
    var drop: ((String,Int,Int) -> Void)?
    private var pressed: VisualMenuElement?
    private var origin=CGPoint.zero
    private var dragging=false
    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }
    override func acceptsFirstMouse(for event:NSEvent?) -> Bool { true }
    override init(frame:NSRect) { super.init(frame:frame); registerForDraggedTypes([.string]) }
    required init?(coder:NSCoder) { fatalError("init(coder:) has not been implemented") }
    private var scale: Double { max(0.001,bounds.width/1920) }
    func element(at point:CGPoint) -> VisualMenuElement? {
        page?.elements.reversed().first { item in
            let b=item.box
            return b.count == 4 && CGRect(x:Double(b[0])*scale,y:Double(b[1])*scale,width:Double(b[2])*scale,height:Double(b[3])*scale).contains(point)
        }
    }
    override func mouseDown(with event:NSEvent) {
        window?.makeFirstResponder(self)
        origin=convert(event.locationInWindow,from:nil); pressed=element(at:origin);dragging=false
        select(pressed?.id)
    }
    override func mouseDragged(with event:NSEvent) {
        guard let item=pressed else { return }
        let point=convert(event.locationInWindow,from:nil)
        guard dragging || hypot(point.x-origin.x,point.y-origin.y)>=2 else { return }
        if !dragging { dragging=true;beginDrag() }
        let x=max(96,min(1824-item.box[2],item.box[0]+Int(((point.x-origin.x)/scale/8).rounded())*8))
        let y=max(54,min(1026-item.box[3],item.box[1]+Int(((point.y-origin.y)/scale/8).rounded())*8))
        move(item.id,x,y)
    }
    override func mouseUp(with event:NSEvent) { if dragging { endDrag() };dragging=false;pressed=nil }
    override func draggingEntered(_ sender:NSDraggingInfo) -> NSDragOperation {
        guard let value=sender.draggingPasteboard.string(forType:.string),["visual-button","visual-text"].contains(value) else { return [] }
        return .copy
    }
    override func performDragOperation(_ sender:NSDraggingInfo) -> Bool {
        guard let value=sender.draggingPasteboard.string(forType:.string),["visual-button","visual-text"].contains(value),let drop else { return false }
        let point=convert(sender.draggingLocation,from:nil)
        drop(value == "visual-button" ? "button" : "text",Int(point.x/scale),Int(point.y/scale));return true
    }
}
#endif
