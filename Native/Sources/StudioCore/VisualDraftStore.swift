// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CryptoKit
#if canImport(Darwin)
import Darwin
#else
import Glibc
#endif

public struct VisualDraft: Codable, Sendable, Identifiable {
    public var format = "opendisc-visual-draft"
    public var version = 1
    public var id: String
    public var updated: Date
    public var project: String
    public var source: String?
    public var needsExport: Bool
    public var document: VisualMenuDocument
}

/// Serialized, revisioned recovery storage. Source folders and original images are never written.
public actor VisualDraftStore {
    public static let shared = VisualDraftStore()
    public nonisolated let root: URL
    private let fm = FileManager.default
    private struct Asset { let modified: Date?; let bytes: Int?; let url: URL }
    private var assets: [String:Asset] = [:]
    public init(root: URL? = nil) {
        self.root = root ?? FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
            .appendingPathComponent("OpenDisc Studio Native/Visual Drafts",isDirectory:true)
    }
    public nonisolated func location(project:URL,source:URL?) -> URL {
        let key = project.standardizedFileURL.path + "\0" + (source?.standardizedFileURL.path ?? "new-design")
        let digest = SHA256.hash(data:Data(key.utf8)).map { String(format:"%02x",$0) }.joined()
        return root.appendingPathComponent(digest,isDirectory:true)
    }
    private func snapshots(_ directory:URL) -> [URL] {
        ((try? fm.contentsOfDirectory(at:directory.appendingPathComponent("snapshots"),includingPropertiesForKeys:nil)) ?? [])
            .filter { $0.pathExtension == "json" }.sorted { $0.lastPathComponent > $1.lastPathComponent }
    }
    private func decoder() -> JSONDecoder { let decoder=JSONDecoder();decoder.dateDecodingStrategy = .millisecondsSince1970;return decoder }
    private func encode(_ draft:VisualDraft) throws -> Data {
        let encoder=JSONEncoder();encoder.dateEncodingStrategy = .millisecondsSince1970
        let data=try encoder.encode(draft)
        guard data.count <= 8*1024*1024 else { throw EngineError.invalid("Design draft is too large to save safely.") }
        return data
    }
    private func read(_ file:URL,directory:URL) throws -> VisualDraft {
        guard ((try file.resourceValues(forKeys:[.fileSizeKey])).fileSize ?? Int.max) <= 8*1024*1024 else { throw EngineError.invalid("Draft is too large") }
        var draft=try decoder().decode(VisualDraft.self,from:Data(contentsOf:file))
        guard draft.format == "opendisc-visual-draft",draft.version == 1,UUID(uuidString:draft.id) != nil else { throw EngineError.invalid("Unsupported recovery draft") }
        guard draft.document.format == "opendisc-script-design",draft.document.version == 1,draft.document.engine == "hdmv",
              Set(draft.document.pages.map(\.id)).count == draft.document.pages.count,
              draft.document.pages.allSatisfy({ $0.elements.allSatisfy { $0.box.count == 4 && ["button","text"].contains($0.kind) } }) else { throw EngineError.invalid("Recovery draft has invalid element structure") }
        let assetRoot=directory.appendingPathComponent("assets").resolvingSymlinksInPath().path+"/"
        for i in draft.document.pages.indices where !draft.document.pages[i].image.isEmpty {
            let relative=draft.document.pages[i].image
            let asset=directory.appendingPathComponent(relative).resolvingSymlinksInPath()
            guard relative.hasPrefix("assets/"),asset.path.hasPrefix(assetRoot) else { throw EngineError.invalid("Draft image leaves its recovery folder") }
            guard ((try asset.resourceValues(forKeys:[.fileSizeKey])).fileSize ?? Int.max)<=32*1024*1024 else { throw EngineError.invalid("Recovery image is too large") }
            let data=try Data(contentsOf:asset,options:.mappedIfSafe)
            let digest=SHA256.hash(data:data).map { String(format:"%02x",$0) }.joined()
            guard data.count<=32*1024*1024,asset.deletingPathExtension().lastPathComponent == digest else { throw EngineError.invalid("Recovery image is damaged") }
            draft.document.pages[i].image=asset.path
        }
        return draft
    }
    public func latest(project:URL,source:URL?) throws -> VisualDraft? {
        let directory=location(project:project,source:source),files=snapshots(location(project:project,source:source))
        for file in files {
            if let draft=try? read(file,directory:directory),draft.project == project.standardizedFileURL.path,draft.source == source?.standardizedFileURL.path { return draft }
        }
        if !files.isEmpty { throw EngineError.invalid("Recovery files exist but no intact revision could be read. Keep this folder for recovery: "+directory.path) }
        return nil
    }
    public func recoverable(project:URL,filmIDs:Set<String>? = nil) -> [VisualDraft] {
        let folders=(try? fm.contentsOfDirectory(at:root,includingPropertiesForKeys:nil)) ?? []
        return folders.compactMap { folder in
            for file in snapshots(folder) {
                if let draft=try? read(file,directory:folder),
                   (draft.project == project.standardizedFileURL.path ||
                    (filmIDs.map { !draft.document.order.isEmpty && Set(draft.document.order).isSubset(of:$0) } == true)) {
                    return draft.needsExport ? draft : nil
                }
            }
            return nil
        }.sorted { $0.updated > $1.updated }
    }
    @discardableResult public func save(document:VisualMenuDocument,project:URL,source:URL?,needsExport:Bool) throws -> VisualDraft {
        try Task.checkCancellation()
        let directory=location(project:project,source:source)
        let imageDir=directory.appendingPathComponent("assets",isDirectory:true),revisionDir=directory.appendingPathComponent("snapshots",isDirectory:true)
        let safeRoot=root.resolvingSymlinksInPath().path+"/"
        guard directory.resolvingSymlinksInPath().path.hasPrefix(safeRoot),
              imageDir.resolvingSymlinksInPath().path.hasPrefix(directory.resolvingSymlinksInPath().path+"/"),
              revisionDir.resolvingSymlinksInPath().path.hasPrefix(directory.resolvingSymlinksInPath().path+"/") else { throw EngineError.invalid("Recovery folder points outside application storage") }
        try fm.createDirectory(at:imageDir,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
        try fm.createDirectory(at:revisionDir,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
        let lock=open(directory.appendingPathComponent(".lock").path,O_CREAT|O_RDWR|O_NOFOLLOW,0o600)
        guard lock>=0 else { throw EngineError.invalid("Cannot lock design recovery folder") }
        defer { _ = flock(lock,LOCK_UN);_ = close(lock) }
        guard flock(lock,LOCK_EX)==0 else { throw EngineError.invalid("Cannot coordinate design recovery save") }
        var stored=document
        for i in stored.pages.indices where !stored.pages[i].image.isEmpty {
            let raw=stored.pages[i].image
            let file=raw.hasPrefix("/") ? URL(fileURLWithPath:raw) : source?.appendingPathComponent(raw)
            guard let file else { throw EngineError.invalid("Reopen the source folder before saving its background image.") }
            let key=directory.path+"|"+file.path
            let values=try? file.resourceValues(forKeys:[.fileSizeKey,.contentModificationDateKey])
            let target:URL
            if let cached=assets[key],fm.fileExists(atPath:cached.url.path),values == nil || (cached.modified == values?.contentModificationDate && cached.bytes == values?.fileSize) {
                target=cached.url
            } else {
                guard ["png","jpg","jpeg","webp"].contains(file.pathExtension.lowercased()),let size=values?.fileSize,size<=32*1024*1024 else { throw EngineError.invalid("Draft background must be a local PNG/JPEG/WebP under 32 MB.") }
                let data=try Data(contentsOf:file,options:.mappedIfSafe)
                let digest=SHA256.hash(data:data).map { String(format:"%02x",$0) }.joined()
                target=imageDir.appendingPathComponent(digest+"."+file.pathExtension.lowercased())
                if fm.fileExists(atPath:target.path) {
                    guard try Data(contentsOf:target,options:.mappedIfSafe) == data else { throw EngineError.invalid("Recovery image checksum mismatch; draft was not saved.") }
                } else { try data.write(to:target,options:.atomic) }
                assets[key]=Asset(modified:values?.contentModificationDate,bytes:values?.fileSize,url:target)
            }
            stored.pages[i].image="assets/"+target.lastPathComponent
        }
        let existing=snapshots(directory)
        let previous=existing.first.flatMap { UInt64($0.lastPathComponent.prefix(20)) } ?? 0
        guard previous<UInt64.max else { throw EngineError.invalid("Draft revision limit reached") }
        let draft=VisualDraft(id:UUID().uuidString,updated:Date(),project:project.standardizedFileURL.path,source:source?.standardizedFileURL.path,needsExport:needsExport,document:stored)
        // Unique append-only revisions; interrupted writes cannot replace the last good snapshot.
        let destination=revisionDir.appendingPathComponent(String(format:"%020llu",previous+1)+"-"+draft.id+".json")
        let data=try encode(draft);try data.write(to:destination,options:.atomic)
        for file in snapshots(directory).dropFirst(20) { try? fm.removeItem(at:file) }
        return try read(destination,directory:directory)
    }
    public func dismissRecovery(project:URL,source:URL?) throws {
        if let draft=try latest(project:project,source:source) {
            try save(document:draft.document,project:project,source:source,needsExport:false)
        }
    }
}
