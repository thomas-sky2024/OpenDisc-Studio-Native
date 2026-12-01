// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

struct VisualMenuGraphView: NSViewRepresentable {
    let graph: VisualMenuGraph
    let zoom: Double
    let selectedNode: String?
    let selectedPort: String?
    let select: (String,String?) -> Void
    let openPage: (String) -> Void
    let connect: (String,String,String) -> Void
    let move: (String,Int,Int) -> Void
    let beginMove: () -> Void
    let endMove: () -> Void

    func makeNSView(context:Context) -> NSScrollView {
        let scroll=NSScrollView()
        scroll.hasVerticalScroller=true;scroll.hasHorizontalScroller=true;scroll.autohidesScrollers=false
        scroll.borderType = .lineBorder
        scroll.documentView=VisualGraphCanvas(frame:.zero)
        scroll.setAccessibilityLabel("Menu connection graph")
        return scroll
    }
    func updateNSView(_ scroll:NSScrollView,context:Context) {
        guard let view=scroll.documentView as? VisualGraphCanvas else { return }
        let oldZoom=view.zoom
        let center=CGPoint(x:scroll.contentView.bounds.midX/max(oldZoom,0.01),y:scroll.contentView.bounds.midY/max(oldZoom,0.01))
        view.graph=graph;view.zoom=zoom;view.selectedNode=selectedNode;view.selectedPort=selectedPort
        view.select=select;view.openPage=openPage;view.connect=connect;view.move=move;view.beginMove=beginMove;view.endMove=endMove
        view.setFrameSize(CGSize(width:max(scroll.contentSize.width,graph.size.width*zoom),height:max(scroll.contentSize.height,graph.size.height*zoom)))
        if abs(oldZoom-zoom)>0.001 {
            scroll.contentView.scroll(to:CGPoint(x:max(0,center.x*zoom-scroll.contentSize.width/2),y:max(0,center.y*zoom-scroll.contentSize.height/2)))
            scroll.reflectScrolledClipView(scroll.contentView)
        }
        view.needsDisplay=true
    }
}

/// AppKit handles bounded pointer coordinates, port wiring and node dragging.
final class VisualGraphCanvas: NSView {
    var graph: VisualMenuGraph?
    var zoom=0.65
    var selectedNode: String?
    var selectedPort: String?
    var select: (String,String?) -> Void = { _,_ in }
    var openPage: (String) -> Void = { _ in }
    var connect: (String,String,String) -> Void = { _,_,_ in }
    var move: (String,Int,Int) -> Void = { _,_,_ in }
    var beginMove: () -> Void = {}
    var endMove: () -> Void = {}
    private var wiring: (node:String,port:String,point:CGPoint)?
    private var wireEnd=CGPoint.zero
    private var moving: VisualMenuGraph.Node?
    private var down=CGPoint.zero
    private var moved=false
    private var panning=false
    private var panWindowOrigin=CGPoint.zero
    private var panClipOrigin=CGPoint.zero
    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }
    override func acceptsFirstMouse(for event:NSEvent?) -> Bool { true }
    private func point(_ event:NSEvent) -> CGPoint {
        let p=convert(event.locationInWindow,from:nil);return CGPoint(x:p.x/zoom,y:p.y/zoom)
    }
    func node(at point:CGPoint) -> VisualMenuGraph.Node? { graph?.nodes.reversed().first { $0.rect.insetBy(dx:-8,dy:-8).contains(point) } }
    func port(at point:CGPoint,on node:VisualMenuGraph.Node) -> VisualMenuGraph.Port? {
        node.ports.first { hypot(node.output($0.id).x-point.x,node.output($0.id).y-point.y)<12 }
    }
    override func mouseDown(with event:NSEvent) {
        window?.makeFirstResponder(self)
        down=point(event);moved=false;panning=false
        guard let node=node(at:down) else {
            if let clip = enclosingScrollView?.contentView {
                panning = true
                panWindowOrigin = event.locationInWindow
                panClipOrigin = clip.bounds.origin
            }
            return
        }
        if let port=port(at:down,on:node), !port.locked {
            select(node.id,port.id);wiring=(node.id,port.id,node.output(port.id));wireEnd=down
        } else {
            let row=Int(floor((down.y-node.y-64)/30))
            let selected=node.kind == "page" && row>=0 && row<node.ports.count ? node.ports[row].id : nil
            select(node.id,selected)
            if event.clickCount>1,node.kind == "page" { openPage(String(node.id.dropFirst(5)));return }
            if down.y < node.y+56 { moving=node }
        }
        needsDisplay=true
    }
    override func mouseDragged(with event:NSEvent) {
        if panning, let scroll = enclosingScrollView {
            let cur = event.locationInWindow
            let maxX = max(0, bounds.width - scroll.contentSize.width)
            let maxY = max(0, bounds.height - scroll.contentSize.height)
            let nx = max(0, min(maxX, panClipOrigin.x - (cur.x - panWindowOrigin.x)))
            let ny = max(0, min(maxY, panClipOrigin.y + (cur.y - panWindowOrigin.y)))
            scroll.contentView.scroll(to: CGPoint(x: nx, y: ny))
            scroll.reflectScrolledClipView(scroll.contentView)
            return
        }
        let p=point(event)
        if wiring != nil { wireEnd=p;needsDisplay=true;return }
        guard let node=moving,hypot(p.x-down.x,p.y-down.y)>=2 || moved else { return }
        if !moved { moved=true;beginMove() }
        move(node.id,max(24,min(50000,Int(((node.x+p.x-down.x)/8).rounded())*8)),max(24,min(50000,Int(((node.y+p.y-down.y)/8).rounded())*8)))
    }
    override func mouseUp(with event:NSEvent) {
        if let wire=wiring,let destination=node(at:point(event)) {
            connect(wire.node,wire.port,destination.id)
        }
        if moved { endMove() }
        wiring=nil;moving=nil;moved=false;panning=false;needsDisplay=true
    }
    override func draw(_ dirtyRect:NSRect) {
        NSColor.windowBackgroundColor.setFill();dirtyRect.fill()
        guard let graph,let context=NSGraphicsContext.current?.cgContext else { return }
        context.saveGState();context.scaleBy(x:zoom,y:zoom)
        defer { context.restoreGState() }
        let visible=CGRect(x:visibleRect.minX/zoom,y:visibleRect.minY/zoom,width:visibleRect.width/zoom,height:visibleRect.height/zoom)
        NSColor.separatorColor.withAlphaComponent(0.25).setFill()
        let step=32.0
        for x in stride(from:floor(visible.minX/step)*step,through:visible.maxX,by:step) {
            for y in stride(from:floor(visible.minY/step)*step,through:visible.maxY,by:step) { CGRect(x:x,y:y,width:1.5,height:1.5).fill() }
        }
        let lookup=Dictionary(uniqueKeysWithValues:graph.nodes.map { ($0.id,$0) })
        for edge in graph.edges {
            guard let source=lookup[edge.source],let target=lookup[edge.target] else { continue }
            let selected=(edge.source == selectedNode && (selectedPort == nil || edge.port == selectedPort)) || (edge.target == selectedNode && selectedPort == nil)
            let color: NSColor = edge.kind == "contains" ? .secondaryLabelColor : edge.kind == "playback" ? .systemGreen : .controlAccentColor
            curve(from:source.output(edge.port),to:target.input,color:color.withAlphaComponent(selected ? 1 : 0.35),dash:edge.kind == "contains" ? [2,5] : edge.kind == "playback" ? [7,4] : [],width:selected ? 2.5 : 1.5)
        }
        if let wire=wiring { curve(from:wire.point,to:wireEnd,color:.controlAccentColor,dash:[5,3],width:2.5) }
        for node in graph.nodes where node.rect.insetBy(dx:-20,dy:-20).intersects(visible) { draw(node) }
    }
    private func curve(from:CGPoint,to:CGPoint,color:NSColor,dash:[CGFloat],width:CGFloat) {
        let bend=max(64,min(180,abs(to.x-from.x)*0.5))
        let path=NSBezierPath();path.move(to:from);path.curve(to:to,controlPoint1:CGPoint(x:from.x+bend,y:from.y),controlPoint2:CGPoint(x:to.x-bend,y:to.y))
        path.lineWidth=width;path.setLineDash(dash,count:dash.count,phase:0);color.setStroke();path.stroke()
        let arrow=NSBezierPath();arrow.move(to:CGPoint(x:to.x-9,y:to.y-4));arrow.line(to:to);arrow.line(to:CGPoint(x:to.x-9,y:to.y+4));arrow.lineWidth=width;arrow.stroke()
    }
    private func text(_ text:String,in rect:CGRect,font:NSFont,color:NSColor) {
        let style=NSMutableParagraphStyle();style.lineBreakMode = .byTruncatingTail
        (text as NSString).draw(in:rect,withAttributes:[.font:font,.foregroundColor:color,.paragraphStyle:style])
    }
    private func draw(_ node:VisualMenuGraph.Node) {
        let selected=node.id == selectedNode
        NSColor.controlBackgroundColor.setFill();NSBezierPath(roundedRect:node.rect,xRadius:10,yRadius:10).fill()
        let outline=NSBezierPath(roundedRect:node.rect,xRadius:10,yRadius:10)
        (selected ? NSColor.controlAccentColor : .separatorColor).setStroke();outline.lineWidth=selected ? 2.5 : 1;outline.stroke()
        text(node.title,in:CGRect(x:node.x+16,y:node.y+10,width:236,height:22),font:.systemFont(ofSize:14,weight:.semibold),color:.labelColor)
        text(node.detail,in:CGRect(x:node.x+16,y:node.y+34,width:236,height:18),font:.systemFont(ofSize:11),color:.secondaryLabelColor)
        NSColor.controlAccentColor.setFill();NSBezierPath(ovalIn:CGRect(x:node.input.x-5,y:node.input.y-5,width:10,height:10)).fill()
        if node.kind == "page" {
            for (i,port) in node.ports.enumerated() {
                let y=node.y+64+Double(i)*30
                if selected && selectedPort == port.id { NSColor.controlAccentColor.withAlphaComponent(0.12).setFill();CGRect(x:node.x+1,y:y,width:node.width-2,height:30).fill() }
                text((port.locked ? "Order · " : "")+port.label,in:CGRect(x:node.x+16,y:y+6,width:236,height:22),font:.systemFont(ofSize:12),color:.labelColor)
                let p=node.output(port.id)
                (port.locked ? NSColor.secondaryLabelColor : .controlAccentColor).setFill();NSBezierPath(ovalIn:CGRect(x:p.x-5,y:p.y-5,width:10,height:10)).fill()
            }
        }
    }
}
#endif
