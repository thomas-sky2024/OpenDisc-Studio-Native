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
    let selectedIDs: Set<String>
    let state: String
    let guides: Bool
    let select: (Set<String>, String?) -> Void
    let updateBoxes: ([String: [Int]]) -> Void
    let beginDrag: () -> Void
    let endDrag: () -> Void
    let drop: (String, Int, Int) -> Void
    let nudge: (Int, Int) -> Void
    let deleteSelection: () -> Void
    let duplicateSelection: () -> Void
    @State private var backgroundImage: NSImage?
    @State private var marqueeRect: CGRect?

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
                        let isSelected = selectedIDs.contains(item.id)
                        let look = item.kind == "text" || !isSelected ? item.normal : state == "selected" ? item.selected : state == "activated" ? item.activated : item.normal
                        Text(item.label).font(VisualMenuFonts.font(item,scale:scale))
                            .foregroundStyle(visualColor(look.text)).multilineTextAlignment(.leading)
                            .padding(.horizontal,item.kind == "button" ? 24*scale : 0)
                            .frame(width:max(1,Double(item.box[2])*scale),height:max(1,Double(item.box[3])*scale),alignment:item.kind == "button" ? .leading : .topLeading)
                            .background(item.kind == "button" ? visualColor(look.fill).opacity(Double(look.opacity)/100) : .clear)
                            .clipShape(RoundedRectangle(cornerRadius:Double(item.radius)*scale))
                            .overlay(RoundedRectangle(cornerRadius:Double(item.radius)*scale).stroke(isSelected ? Color.accentColor : item.kind == "button" ? visualColor(look.border) : .clear,lineWidth:isSelected ? 2 : 3*scale))
                            .offset(x:Double(item.box[0])*scale,y:Double(item.box[1])*scale)
                    }
                }
                if selectedIDs.count == 1, let singleID = selectedIDs.first,
                   let item = page.elements.first(where: { $0.id == singleID }), item.box.count == 4 {
                    let x = Double(item.box[0])*scale, y = Double(item.box[1])*scale
                    let w = Double(item.box[2])*scale, h = Double(item.box[3])*scale
                    ForEach(VisualResizeHandle.allCases, id: \.self) { handle in
                        let pt = handle.point(in: CGRect(x: x, y: y, width: w, height: h))
                        Rectangle().fill(Color.white).frame(width: 8, height: 8)
                            .overlay(Rectangle().stroke(Color.accentColor, lineWidth: 1.5))
                            .position(pt)
                    }
                }
                if let marqueeRect {
                    Rectangle().fill(Color.accentColor.opacity(0.14))
                        .overlay(Rectangle().stroke(Color.accentColor, style: StrokeStyle(lineWidth: 1.5, dash: [4, 3])))
                        .frame(width: marqueeRect.width, height: marqueeRect.height)
                        .offset(x: marqueeRect.minX, y: marqueeRect.minY)
                }
                if guides {
                    Rectangle().stroke(.white.opacity(0.4),style:StrokeStyle(lineWidth:1,dash:[4,4]))
                        .frame(width:proxy.size.width*0.9,height:proxy.size.height*0.9)
                        .offset(x:proxy.size.width*0.05,y:proxy.size.height*0.05)
                }
            }.frame(width:proxy.size.width,height:proxy.size.height,alignment:.topLeading).clipped().allowsHitTesting(false)
            VisualCanvasInteraction(page:page,selectedIDs:selectedIDs,select:select,updateBoxes:updateBoxes,beginDrag:beginDrag,endDrag:endDrag,drop:drop,nudge:nudge,deleteSelection:deleteSelection,duplicateSelection:duplicateSelection,marqueeChanged:{ marqueeRect = $0 })
                .frame(width:proxy.size.width,height:proxy.size.height)
        }.aspectRatio(16.0/9.0,contentMode:.fit)
            .task(id:page.image) { backgroundImage=page.image.isEmpty ? nil : NSImage(contentsOfFile:page.image) }
    }
}

enum VisualResizeHandle: CaseIterable {
    case topLeft, top, topRight, right, bottomRight, bottom, bottomLeft, left

    func point(in rect: CGRect) -> CGPoint {
        switch self {
        case .topLeft: CGPoint(x: rect.minX, y: rect.minY)
        case .top: CGPoint(x: rect.midX, y: rect.minY)
        case .topRight: CGPoint(x: rect.maxX, y: rect.minY)
        case .right: CGPoint(x: rect.maxX, y: rect.midY)
        case .bottomRight: CGPoint(x: rect.maxX, y: rect.maxY)
        case .bottom: CGPoint(x: rect.midX, y: rect.maxY)
        case .bottomLeft: CGPoint(x: rect.minX, y: rect.maxY)
        case .left: CGPoint(x: rect.minX, y: rect.midY)
        }
    }
}

struct VisualCanvasInteraction: NSViewRepresentable {
    let page: VisualMenuPage
    let selectedIDs: Set<String>
    let select: (Set<String>, String?) -> Void
    let updateBoxes: ([String: [Int]]) -> Void
    let beginDrag: () -> Void
    let endDrag: () -> Void
    var drop: ((String,Int,Int) -> Void)? = nil
    var nudge: ((Int, Int) -> Void)? = nil
    var deleteSelection: (() -> Void)? = nil
    var duplicateSelection: (() -> Void)? = nil
    var marqueeChanged: ((CGRect?) -> Void)? = nil
    func makeNSView(context:Context) -> VisualCanvasHitView { VisualCanvasHitView() }
    func updateNSView(_ view:VisualCanvasHitView,context:Context) {
        view.page=page;view.selectedIDs=selectedIDs;view.select=select;view.updateBoxes=updateBoxes
        view.beginDrag=beginDrag;view.endDrag=endDrag;view.drop=drop
        view.nudge=nudge;view.deleteSelection=deleteSelection;view.duplicateSelection=duplicateSelection
        view.marqueeChanged=marqueeChanged
    }
}

/// One bounded hit surface: later positioned SwiftUI layers cannot intercept other elements.
final class VisualCanvasHitView: NSView {
    var page: VisualMenuPage?
    var selectedIDs: Set<String> = []
    var select: (Set<String>, String?) -> Void = { _, _ in }
    var updateBoxes: ([String: [Int]]) -> Void = { _ in }
    var beginDrag: () -> Void = {}
    var endDrag: () -> Void = {}
    var drop: ((String,Int,Int) -> Void)?
    var nudge: ((Int, Int) -> Void)?
    var deleteSelection: (() -> Void)?
    var duplicateSelection: (() -> Void)?
    var marqueeChanged: ((CGRect?) -> Void)?
    private var pressed: VisualMenuElement?
    private var activeHandle: VisualResizeHandle?
    private var startBoxes: [String: [Int]] = [:]
    private var baseSelection: Set<String> = []
    private var isMarquee = false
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
    private func handle(at point: CGPoint) -> (VisualMenuElement, VisualResizeHandle)? {
        guard selectedIDs.count == 1, let id = selectedIDs.first,
              let item = page?.elements.first(where: { $0.id == id }), item.box.count == 4 else { return nil }
        let rect = CGRect(x: Double(item.box[0])*scale, y: Double(item.box[1])*scale, width: Double(item.box[2])*scale, height: Double(item.box[3])*scale)
        for h in VisualResizeHandle.allCases {
            let p = h.point(in: rect)
            if hypot(point.x - p.x, point.y - p.y) <= 8 { return (item, h) }
        }
        return nil
    }
    override func mouseDown(with event:NSEvent) {
        window?.makeFirstResponder(self)
        origin = convert(event.locationInWindow,from:nil)
        dragging = false; activeHandle = nil; pressed = nil; isMarquee = false; startBoxes = [:]
        let additive = event.modifierFlags.contains(.shift) || event.modifierFlags.contains(.command)
        if !additive, let (item, h) = handle(at: origin) {
            pressed = item; activeHandle = h; startBoxes = [item.id: item.box]
            return
        }
        if let hit = element(at: origin) {
            pressed = hit
            if additive {
                var next = selectedIDs
                if next.contains(hit.id) { next.remove(hit.id) } else { next.insert(hit.id) }
                select(next, next.contains(hit.id) ? hit.id : next.first)
            } else if !selectedIDs.contains(hit.id) {
                select([hit.id], hit.id)
            }
            let active = additive ? (selectedIDs.contains(hit.id) ? selectedIDs : []) : (selectedIDs.contains(hit.id) ? selectedIDs : [hit.id])
            for el in page?.elements ?? [] where active.contains(el.id) && el.box.count == 4 {
                startBoxes[el.id] = el.box
            }
        } else {
            isMarquee = true
            baseSelection = additive ? selectedIDs : []
            if !additive { select([], nil) }
        }
    }
    override func mouseDragged(with event:NSEvent) {
        let point = convert(event.locationInWindow,from:nil)
        if isMarquee {
            let rect = CGRect(x: min(origin.x, point.x), y: min(origin.y, point.y), width: abs(point.x - origin.x), height: abs(point.y - origin.y))
            marqueeChanged?(rect)
            let hitIDs = Set((page?.elements ?? []).filter { item in
                let b = item.box
                guard b.count == 4 else { return false }
                let r = CGRect(x: Double(b[0])*scale, y: Double(b[1])*scale, width: Double(b[2])*scale, height: Double(b[3])*scale)
                return r.intersects(rect)
            }.map(\.id))
            let combined = baseSelection.union(hitIDs)
            select(combined, combined.count == 1 ? combined.first : nil)
            return
        }
        guard let item = pressed else { return }
        guard dragging || hypot(point.x-origin.x,point.y-origin.y)>=2 else { return }
        if !dragging { dragging=true;beginDrag() }
        let rawDx = VisualMenuPage.snap(Int(((point.x - origin.x) / scale).rounded()))
        let rawDy = VisualMenuPage.snap(Int(((point.y - origin.y) / scale).rounded()))
        if let h = activeHandle, let b = startBoxes[item.id] {
            var x = b[0], y = b[1], r = b[0] + b[2], bot = b[1] + b[3]
            let minW = VisualMenuPage.minElementWidth, minH = VisualMenuPage.minElementHeight
            switch h {
            case .topLeft, .left, .bottomLeft:
                x = max(VisualMenuPage.safeMinX, min(r - minW, b[0] + rawDx))
            case .topRight, .right, .bottomRight:
                r = min(VisualMenuPage.safeMaxX, max(x + minW, b[0] + b[2] + rawDx))
            case .top, .bottom: break
            }
            switch h {
            case .topLeft, .top, .topRight:
                y = max(VisualMenuPage.safeMinY, min(bot - minH, b[1] + rawDy))
            case .bottomLeft, .bottom, .bottomRight:
                bot = min(VisualMenuPage.safeMaxY, max(y + minH, b[1] + b[3] + rawDy))
            case .left, .right: break
            }
            updateBoxes([item.id: [x, y, r - x, bot - y]])
            return
        }
        guard !startBoxes.isEmpty else { return }
        var minDx = Int.min, maxDx = Int.max, minDy = Int.min, maxDy = Int.max
        for (_, b) in startBoxes {
            minDx = max(minDx, VisualMenuPage.safeMinX - b[0])
            maxDx = min(maxDx, VisualMenuPage.safeMaxX - (b[0] + b[2]))
            minDy = max(minDy, VisualMenuPage.safeMinY - b[1])
            maxDy = min(maxDy, VisualMenuPage.safeMaxY - (b[1] + b[3]))
        }
        let dx = max(minDx, min(maxDx, rawDx))
        let dy = max(minDy, min(maxDy, rawDy))
        var next: [String: [Int]] = [:]
        for (id, b) in startBoxes { next[id] = [b[0] + dx, b[1] + dy, b[2], b[3]] }
        updateBoxes(next)
    }
    override func mouseUp(with event:NSEvent) {
        if isMarquee { marqueeChanged?(nil) }
        else if !dragging, activeHandle == nil, let hit = pressed,
                !(event.modifierFlags.contains(.shift) || event.modifierFlags.contains(.command)),
                selectedIDs.count > 1 {
            select([hit.id], hit.id)
        }
        if dragging { endDrag() }
        dragging=false;pressed=nil;activeHandle=nil;isMarquee=false;startBoxes=[:]
    }
    override func keyDown(with event: NSEvent) {
        let step = event.modifierFlags.contains(.shift) ? 24 : 8
        switch event.keyCode {
        case 123: nudge?(-step, 0)
        case 124: nudge?(step, 0)
        case 125: nudge?(0, step)
        case 126: nudge?(0, -step)
        case 51, 117: deleteSelection?()
        default:
            if event.modifierFlags.contains(.command), event.charactersIgnoringModifiers?.lowercased() == "d" {
                duplicateSelection?()
            } else {
                super.keyDown(with: event)
            }
        }
    }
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
