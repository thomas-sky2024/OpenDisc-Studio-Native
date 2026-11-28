// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public enum VisualMenuEditError: LocalizedError {
    case invalid(String)
    public var errorDescription: String? { if case .invalid(let message) = self { return message }; return nil }
}

public extension VisualMenuDocument {
    /// Display names may change; page IDs and action references remain stable.
    mutating func renamePage(_ id: String, to name: String) {
        guard let pi = pages.firstIndex(where: { $0.id == id }) else { return }
        let old = pages[pi].name
        pages[pi].name = name
        if let heading = pages[pi].elements.firstIndex(where: { $0.id == "heading" && $0.kind == "text" && $0.label == old }) {
            pages[pi].elements[heading].label = name
        }
    }

    mutating func connect(page: String, element: String, to target: String, targets: [VisualMenuSession.Target]) throws {
        guard let pi = pages.firstIndex(where: { $0.id == page }), let ei = pages[pi].elements.firstIndex(where: { $0.id == element && $0.kind == "button" }) else {
            throw VisualMenuEditError.invalid("Select a button output before connecting it.")
        }
        guard pages[pi].elements[ei].role != "sequence" else { throw VisualMenuEditError.invalid("This output follows film order. Change it in Disc Playback.") }
        let allowed = Set(pages.map { "menu:"+$0.id } + targets.map(\.id))
        guard allowed.contains(target) else { throw VisualMenuEditError.invalid("The destination no longer exists.") }
        let parts = target.split(separator: ":").map(String.init)
        if ["audio","subtitle"].contains(parts.first ?? ""), parts.count < 3 || pages[pi].film_id != parts[1] {
            throw VisualMenuEditError.invalid("Audio and subtitle outputs must belong to this page’s film context.")
        }
        pages[pi].elements[ei].action = target
    }

    func element(at point: CGPoint, on pageID: String) -> VisualMenuElement? {
        pages.first(where: { $0.id == pageID })?.elements.reversed().first { element in
            let b = element.box
            return b.count == 4 && CGRect(x:b[0],y:b[1],width:b[2],height:b[3]).contains(point)
        }
    }
}

public struct VisualMenuGraph: Sendable {
    public struct Port: Identifiable, Sendable {
        public let id: String
        public let label: String
        public let target: String
        public let locked: Bool
    }
    public struct Node: Identifiable, Sendable {
        public let id: String
        public let kind: String
        public let title: String
        public let detail: String
        public let ports: [Port]
        public var x: Double
        public var y: Double
        public var width: Double { 268 }
        public var height: Double { kind == "page" ? 64 + Double(ports.count)*30 : 76 }
        public var rect: CGRect { CGRect(x:x,y:y,width:width,height:height) }
        public var input: CGPoint { CGPoint(x:x,y:y+24) }
        public func output(_ port: String?) -> CGPoint {
            if let port, let i = ports.firstIndex(where: { $0.id == port }) { return CGPoint(x:x+width,y:y+64+Double(i)*30+15) }
            return CGPoint(x:x+width,y:y+24)
        }
    }
    public struct Edge: Sendable {
        public let source: String
        public let port: String?
        public let target: String
        public let kind: String // action, playback, contains
    }
    public let nodes: [Node]
    public let edges: [Edge]
    public var size: CGSize { CGSize(width:max(1000,(nodes.map { $0.x+$0.width }.max() ?? 0)+80),height:max(600,(nodes.map { $0.y+$0.height }.max() ?? 0)+80)) }

    public init(document: VisualMenuDocument, targets: [VisualMenuSession.Target], includeUnusedAssets: Bool = false) {
        let pages = document.pages
        var levels = [document.main:0]; var queue = [document.main]
        while !queue.isEmpty {
            let current = queue.removeFirst()
            for action in pages.first(where: { $0.id == current })?.elements.map(\.action) ?? [] where action.hasPrefix("menu:") {
                let id = String(action.dropFirst(5))
                if levels[id] == nil, pages.contains(where: { $0.id == id }) { levels[id] = (levels[current] ?? 0)+1; queue.append(id) }
            }
        }
        var result: [Node] = []; var links: [Edge] = []; var laneY: [Int:Double] = [:]
        for page in pages.sorted(by: { (levels[$0.id] ?? 0, pages.firstIndex(of:$0) ?? 0) < (levels[$1.id] ?? 0, pages.firstIndex(of:$1) ?? 0) }) {
            let ports = page.elements.filter { $0.kind == "button" }.map { Port(id:$0.id,label:$0.label,target:$0.action,locked:$0.role == "sequence") }
            let level = levels[page.id] ?? 0
            let node = Node(id:"menu:"+page.id,kind:"page",title:page.name,detail:page.id == document.main ? "Main · \(page.id)" : "Page · \(page.id)",ports:ports,x:64+Double(level)*380,y:laneY[level] ?? 64)
            result.append(node); laneY[level] = node.y+node.height+56
            for port in ports { links.append(Edge(source:node.id,port:port.id,target:port.target,kind:"action")) }
        }
        let referenced = Set(links.map(\.target))
        let assetsX = 64+Double((levels.values.max() ?? 0)+1)*380
        var baseY = 64.0
        for (index,fid) in document.order.enumerated() {
            let film = "title:"+fid
            let filmTarget = targets.first(where: { $0.id == film })
            result.append(Node(id:film,kind:"title",title:filmTarget?.label.replacingOccurrences(of:"Play · ",with:"") ?? fid,detail:"Film · \(fid)",ports:[],x:assetsX,y:baseY))
            var counts: [String:Int] = [:]
            for target in targets where target.id != film {
                let parts = target.id.split(separator:":").map(String.init)
                guard parts.count >= 3, parts[1] == fid, includeUnusedAssets || referenced.contains(target.id) else { continue }
                let kind = parts[0]; let column = ["chapter":1,"audio":2,"subtitle":3][kind] ?? 1
                let row = counts[kind] ?? 0; counts[kind] = row+1
                result.append(Node(id:target.id,kind:kind,title:target.label,detail:target.id,ports:[],x:assetsX+Double(column)*360,y:baseY+Double(row)*104))
                links.append(Edge(source:film,port:nil,target:target.id,kind:"contains"))
            }
            let end: String
            if document.end_mode == "single" { end = "menu:"+document.main }
            else if index+1 < document.order.count { end = "title:"+document.order[index+1] }
            else { end = document.end_mode == "repeat" ? "title:"+(document.order.first ?? fid) : "menu:"+document.main }
            links.append(Edge(source:film,port:nil,target:end,kind:"playback"))
            baseY += max(144,Double(counts.values.max() ?? 0)*104+48)
        }
        for i in result.indices {
            if let point = document.node_positions?[result[i].id], point.count == 2 {
                result[i].x = Double(point[0]); result[i].y = Double(point[1])
            }
        }
        let ids = Set(result.map(\.id))
        nodes = result; edges = links.filter { ids.contains($0.source) && ids.contains($0.target) }
    }
}
