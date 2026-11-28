// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public enum EngineError: LocalizedError {
    case invalid(String), failed(Int32, String)
    public var errorDescription: String? {
        switch self { case .invalid(let s): return s; case .failed(let code, let s): return "Engine exited with \(code)\n\(s)" }
    }
}
public struct EngineConfiguration: Sendable {
    public var root: URL
    public var python: URL
    public init(root: URL, python: URL) { self.root = root; self.python = python }
}
public enum EngineCommand: Sendable {
    case diagnostics, inspectProject(URL), inspectMedia(URL), initMenu(URL, String, Bool), validateMenu(URL), buildMenu(URL, URL, URL), testMenu(URL), verifyMenu(URL)
    case master(URL, URL, String, String, String), dataMaster(URL, URL, String, String, String), verifyMaster(URL)
    case inspectCD(URL), validateCD(URL), exportCD(URL, URL, String), verifyCD(URL)
    case createDisc(URL, [URL], String), createCD(URL, [URL], String), importDisc(URL, [URL], String)
    case editDisc(URL, URL, String, String, String, String)
    case previewMarkers(URL, String, String)
    case previewSubtitle(URL, String, String)
    case seedVisualMenu(URL, String, String), restyleVisualMenu(URL, String, String), loadVisualMenu(URL, URL), saveVisualMenu(URL, URL, String)
    case visualTargets(URL)
    public var arguments: [String] {
        switch self {
        case .diagnostics: return ["tools/runtime_diagnostics.py"]
        case .inspectProject(let p): return ["tools/native_bridge.py", "inspect", p.path]
        case .inspectMedia(let p): return ["tools/inspect_media.py", p.path]
        case .initMenu(let p, let t, let popup): return ["tools/script_menu.py", "init", p.path, "--template", t] + (popup ? ["--popup"] : [])
        case .validateMenu(let p): return ["tools/script_menu.py", "validate", p.path]
        case .buildMenu(let s, let p, let o): return ["tools/script_menu.py", "build", s.path, p.path, o.path, "--simulate"]
        case .testMenu(let p): return ["tools/script_menu.py", "test", p.path]
        case .verifyMenu(let p): return ["tools/script_menu.py", "verify", p.path]
        case .master(let p, let o, let label, let format, let capacity): return ["tools/master_disc.py", "export", "--project", p.path, "--out", o.path, "--label", label, "--format", format, "--capacity", capacity]
        case .dataMaster(let p, let o, let label, let format, let capacity): return ["tools/master_disc.py", "export", "--data", p.path, "--out", o.path, "--label", label, "--format", format, "--capacity", capacity, "--data-filesystem", capacity.hasPrefix("CD-") || capacity.hasPrefix("DVD-") ? "iso9660" : "udf250"]
        case .verifyMaster(let p): return ["tools/master_disc.py", "verify", p.path]
        case .inspectCD(let p): return ["tools/audio_cd_master.py", "inspect", p.path]
        case .validateCD(let p): return ["tools/audio_cd_master.py", "validate", p.path]
        case .exportCD(let p, let o, let f): return ["tools/audio_cd_master.py", "export", p.path, o.path, "--format", f]
        case .verifyCD(let p): return ["tools/audio_cd_master.py", "verify", p.path]
        case .createDisc(let p, let files, let name): return ["tools/native_bridge.py", "new-disc", p.path, "--name", name, "--"] + files.map(\.path)
        case .importDisc(let p, let files, let name): return ["tools/native_bridge.py", "import-disc", p.path, "--name", name, "--"] + files.map(\.path)
        case .editDisc(let p, let o, let op, let id, let value, let lang): return ["tools/native_bridge.py", "edit", p.path, o.path, op, id, value, "--lang", lang]
        case .seedVisualMenu(let p, let preset, let theme): return ["tools/native_bridge.py", "visual-seed", p.path, preset, "--theme", theme]
        case .restyleVisualMenu(let p, let theme, let design): return ["tools/native_bridge.py", "visual-restyle", p.path, theme, design]
        case .loadVisualMenu(let p, let source): return ["tools/native_bridge.py", "visual-load", p.path, source.path]
        case .visualTargets(let p): return ["tools/native_bridge.py", "visual-targets", p.path]
        case .saveVisualMenu(let p, let dest, let design): return ["tools/native_bridge.py", "visual-save", p.path, dest.path, design]
        case .previewSubtitle(let p, let id, let settings): return ["tools/native_bridge.py", "preview-subtitle", p.path, id, settings]
        case .previewMarkers(let p, let id, let settings): return ["tools/native_bridge.py", "preview-markers", p.path, id, settings]
        case .createCD(let p, let files, let name): return ["tools/native_bridge.py", "new-cd", p.path, "--name", name, "--"] + files.map(\.path)
        }
    }
}
public struct EngineResult: Sendable { public let output: String; public let status: Int32 }
public struct Engine: Sendable {
    public let config: EngineConfiguration
    public init(_ config: EngineConfiguration) { self.config = config }
    public func run(_ command: EngineCommand, onOutput: @escaping @Sendable (String) -> Void = { _ in }) async throws -> EngineResult {
        let cancellation = ProcessCancellation()
        return try await withTaskCancellationHandler(operation: {
        try Task.checkCancellation()
        return try await withCheckedThrowingContinuation { continuation in
            DispatchQueue.global(qos: .userInitiated).async {
                do { continuation.resume(returning: try execute(command, cancellation: cancellation, onOutput: onOutput)) }
                catch { continuation.resume(throwing: error) }
            }
        }
        }, onCancel: { cancellation.cancel() })
    }
    private func execute(_ command: EngineCommand, cancellation: ProcessCancellation, onOutput: @Sendable (String) -> Void) throws -> EngineResult {
        try cancellation.check()
        let fm = FileManager.default
        guard fm.isExecutableFile(atPath: config.python.path) else { throw EngineError.invalid("Select an executable Python from the existing S environment in Settings.") }
        var args = command.arguments
        guard fm.fileExists(atPath: config.root.appendingPathComponent(args[0]).path) else { throw EngineError.invalid("Backend not found: \(config.root.path)") }
        let dir = fm.temporaryDirectory.appendingPathComponent("OpenDiscNative-\(UUID().uuidString)", isDirectory: true)
        try fm.createDirectory(at: dir, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700]); defer { try? fm.removeItem(at: dir) }
        switch command {
        case .saveVisualMenu, .restyleVisualMenu:
            // Avoid OS argument-size limits for multi-page visual documents.
            let request = dir.appendingPathComponent("visual-design.json")
            try Data(args[args.count-1].utf8).write(to: request, options: .atomic)
            args[args.count-1] = "@" + request.path
        default: break
        }
        let log = dir.appendingPathComponent("output.log")
        guard fm.createFile(atPath: log.path, contents: nil) else { throw EngineError.invalid("Cannot create job log") }
        let handle = try FileHandle(forWritingTo: log); defer { try? handle.close() }
        let process = Process(); process.executableURL = config.python
        let wrapper = config.root.appendingPathComponent("tools/native_job.py")
        let readiness = dir.appendingPathComponent("group-ready")
        let isolated = fm.fileExists(atPath: wrapper.path)
        process.arguments = (isolated ? [wrapper.path, readiness.path] : []) + [config.root.appendingPathComponent(args[0]).path] + Array(args.dropFirst())
        process.currentDirectoryURL = config.root
        var env = ProcessInfo.processInfo.environment; env["PYTHONPATH"] = config.root.path; env["PYTHONUNBUFFERED"] = "1"; env["OPENBDAUTH_FAKE_BURNER"] = "1"
        env["OPENDISC_BACKEND"] = config.root.path
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        let bundled = RuntimeDiscovery.bundledPaths(at: config.root)
        if let chromium = bundled["chromium"] { env["OPENDISC_CHROMIUM"] = chromium.path }
        if let udfread = bundled["udfread"] { env["OPENDISC_UDFREAD"] = udfread.path }
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + (env["PATH"] ?? "")
        process.environment = env; process.standardOutput = handle; process.standardError = handle; process.standardInput = FileHandle.nullDevice
        cancellation.install(process, readiness: isolated ? readiness : nil)
        try cancellation.check(); try process.run(); cancellation.started()
        let stream = try FileHandle(forReadingFrom: log); defer { try? stream.close() }
        var pending = Data()
        repeat {
            pending.append(try stream.read(upToCount: 65536) ?? Data())
            if !pending.isEmpty, let text = String(data: pending, encoding: .utf8) { onOutput(text); pending.removeAll(keepingCapacity: true) }
            if pending.count > 65536 { onOutput(String(decoding: pending, as: UTF8.self)); pending.removeAll(keepingCapacity: true) }
            if process.isRunning { Thread.sleep(forTimeInterval: 0.05) }
        } while process.isRunning
        process.waitUntilExit(); try handle.synchronize()
        pending.append(try stream.readToEnd() ?? Data())
        if !pending.isEmpty { onOutput(String(decoding: pending, as: UTF8.self)) }
        try cancellation.check()
        let reader = try FileHandle(forReadingFrom: log); defer { try? reader.close() }
        let length = try reader.seekToEnd(); if length > 2_000_000 { try reader.seek(toOffset: length - 2_000_000) } else { try reader.seek(toOffset: 0) }
        let output = (length > 2_000_000 ? "[Earlier log omitted]\n" : "") + String(decoding: try reader.readToEnd() ?? Data(), as: UTF8.self)
        guard process.terminationReason == .exit, process.terminationStatus == 0 else { throw EngineError.failed(process.terminationStatus, output) }
        return EngineResult(output: output, status: process.terminationStatus)
    }
}
public struct DiscSummary: Decodable, Sendable {
    public struct Track: Decodable, Identifiable, Sendable { public let id: String; public let path: String; public let lang: String }
    public struct Chapter: Decodable, Identifiable, Sendable { public let id: String; public let time: String; public let name: String? }
    public struct Film: Decodable, Identifiable, Sendable {
        public let id: String; public let name: String; public let video: String?; public let end: String?
        public let frameRate: String?
        public let audio: Int; public let subtitles: Int; public let chapters: Int
        public let audioItems: [Track]?; public let subtitleItems: [Track]?; public let chapterItems: [Chapter]?
    }
    public struct Menu: Decodable, Identifiable, Sendable { public let id: String; public let name: String; public let buttons: Int }
    public let name: String; public let profile: String; public let start: String?; public let films: [Film]; public let menus: [Menu]
}
