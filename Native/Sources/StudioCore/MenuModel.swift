// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
public struct CompiledMenuModel: Decodable, Sendable {
    public struct Page: Decodable, Sendable {
        public struct Button: Decodable, Identifiable, Sendable {
            public let id:String, action:String, label:String
            public let box:[Int]
            public let nav:[String:String]
            public let images:[String:String]?
        }
        public let id:String
        public let buttons:[Button]
        public let source_file:String?
        public let background:String?
        public let `default`:String?
    }
    public let pages:[Page]
    public let popups:[String:[Page]]
    public func page(for preview:URL) -> Page? {
        let parent=preview.deletingLastPathComponent(), group=parent.deletingLastPathComponent(), base=group.deletingLastPathComponent()
        if group.lastPathComponent=="menus" {return pages.first{$0.id==parent.lastPathComponent}}
        if base.lastPathComponent=="popups" {return popups[group.lastPathComponent]?.first{$0.id==parent.lastPathComponent}}
        return nil
    }
}
