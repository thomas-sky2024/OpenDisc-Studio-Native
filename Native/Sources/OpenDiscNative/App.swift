// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import UniformTypeIdentifiers
import StudioCore
import AVKit
import AVFoundation

enum Workspace: String, CaseIterable, Identifiable {
    case project = "Project", menu = "Script Menu", master = "Mastering", audio = "Audio CD", settings = "Settings"
    var id: String { rawValue }
    var icon: String { switch self { case .project: return "film.stack"; case .menu: return "rectangle.on.rectangle"; case .master: return "shippingbox"; case .audio: return "waveform"; case .settings: return "gearshape" } }
}
@MainActor final class Studio: ObservableObject {
    @Published var root: String
    @Published var python: String
    @Published var project: URL?; @Published var summary: DiscSummary?
    @Published var busy = false; @Published var log = "Ready. Original media is never automatically transcoded."; @Published var status = "Ready"
    @Published var visualDesignerActive = false
    @Published var visualSourceNeedsExport = false
    @Published var visualDraftOrigin: URL?
    var visualDesignerSave: (() -> Void)?
    var visualDesignerFlush: (() async -> Bool)?
    var visualDesignerCanClose: (() -> Bool)?
    func saveFocused() { if let save = visualDesignerSave { save() } else { saveCode() } }
    @Published var source: URL?; @Published var build: URL?; @Published var builtForProject: URL?; @Published var compiled: URL?
    @Published var files: [URL] = []; @Published var selectedFile: URL?; @Published var code = ""; @Published var dirty = false
    var loadedCode = ""
    @Published var previews: [URL] = []; @Published var preview: URL?; @Published var compiledModel: CompiledMenuModel?
    @Published var cd: URL?; @Published var output: URL?
    @Published var history = ProjectHistory()
    @Published var workspace: Workspace? = .project
    @Published var showLog = false
    @Published var cdProject: AudioCDProject?
    @Published var cdSelection: Int?
    @Published var cdDirty = false
    @Published var cdOverview = ""
    @Published var cdHistory = AudioCDHistory()
    @Published var jobs: [StudioJob] = []
    @Published var priorJobs: [StudioJob] = []
    @Published var pendingJobs: [PendingStudioJob] = []
    let jobStore: JobHistoryStore
    var jobTask: Task<Void, Never>?
    var activeJob: UUID?
    init(jobStore: JobHistoryStore = .shared) {
        self.jobStore = jobStore
        let env = ProcessInfo.processInfo.environment, defaults = UserDefaults.standard
        let config = RuntimeDiscovery.configuration(environment: env,
            savedRoot: defaults.string(forKey: "native.n2.root"), savedPython: defaults.string(forKey: "native.python"),
            executable: Bundle.main.executableURL ?? URL(fileURLWithPath: CommandLine.arguments[0]),
            resources: Bundle.main.resourceURL, workingDirectory: URL(fileURLWithPath: FileManager.default.currentDirectoryPath))
        root = config.root.path; python = config.python.path
        priorJobs = jobStore.load()
    }
    func saveSettings() { UserDefaults.standard.set(root, forKey: "native.n2.root"); UserDefaults.standard.set(python, forKey: "native.python") }
    func run(_ cmd: EngineCommand, name: String, onSuccess: @escaping (String)->Void = {_ in}) {
        let id = UUID()
        let receiver = self
        let engine = Engine(.init(root: URL(fileURLWithPath: root), python: URL(fileURLWithPath: python)))
        enqueue(id: id, name: name, operation: {
            let output = try await engine.run(cmd) { chunk in
                Task { @MainActor [receiver] in
                    guard receiver.activeJob == id else { return }; receiver.log += chunk
                    if receiver.log.utf8.count > 2_000_000 { receiver.log = String(receiver.log.suffix(500_000)) }
                }
            }
            return output.output
        }, onSuccess: onSuccess)
    }
    func runNative(name: String, operation: @escaping @Sendable () throws -> String, onSuccess: @escaping (String) -> Void = { _ in }) {
        enqueue(name: name, operation: {
            let worker = Task.detached(priority: .userInitiated) { try operation() }
            return try await withTaskCancellationHandler(operation: { try await worker.value }, onCancel: { worker.cancel() })
        }, onSuccess: onSuccess)
    }
    private func enqueue(id: UUID = UUID(), name: String, operation: @escaping @Sendable () async throws -> String, onSuccess: @escaping (String) -> Void) {
        if jobs.count > 100 { jobs.removeAll { ["Completed", "Failed", "Cancelled", "Removed", "Interrupted"].contains($0.state) } }
        jobs.append(StudioJob(id: id, name: name, state: "Queued"))
        jobStore.save(priorJobs + jobs)
        pendingJobs.append(PendingStudioJob(id: id, name: name, operation: operation, success: onSuccess))
        startNextJob()
    }
    private func startNextJob() {
        guard !busy, !pendingJobs.isEmpty else { return }
        let job = pendingJobs.removeFirst()
        busy = true; activeJob = job.id; status = job.name; log = "Running \(job.name)…\n"
        setJob(job.id, "Running")
        jobTask = Task {
            do {
                let output = try await job.operation(); try Task.checkCancellation()
                log = output; status = "Completed: \(job.name)"; setJob(job.id, "Completed")
                busy = false; activeJob = nil; jobTask = nil; job.success(output)
            } catch is CancellationError {
                status = "Cancelled: \(job.name)"; setJob(job.id, "Cancelled"); busy = false; activeJob = nil; jobTask = nil
                log += "\nJob cancelled. Published outputs and source media are retained."
            } catch {
                log = error.localizedDescription; status = "Failed: \(job.name)"; setJob(job.id, "Failed"); showLog = true
                busy = false; activeJob = nil; jobTask = nil
            }
            startNextJob()
        }
    }
    private func setJob(_ id: UUID, _ state: String) {
        if let i = jobs.firstIndex(where: { $0.id == id }) {
            jobs[i].state = state
            jobStore.save(priorJobs + jobs)
        }
    }
    func clearFinishedJobs() {
        jobs.removeAll { $0.state != "Running" && $0.state != "Queued" }
        priorJobs.removeAll()
        jobStore.save(jobs)
    }
    func cancelCurrentJob() { jobTask?.cancel(); status = "Cancelling…" }
    func removeQueued(_ id: UUID) { pendingJobs.removeAll { $0.id == id }; setJob(id, "Removed") }
    func openProject(_ url: URL, revision: Bool = false, loaded: @escaping () -> Void = {}) {
        guard !visualDesignerActive else { status = "Save and close the Visual Designer before opening another project."; return }
        if !revision && !confirmDiscardProject() { return }
        run(.inspectProject(url), name: "Open project") { text in
        do {
            let s = try JSONDecoder().decode(DiscSummary.self, from: Data(text.utf8)); self.project = url; self.summary = s
            if !revision { self.history.reset(url) }; loaded()
        }
        catch { self.log = "Cannot decode project: \(error)"; self.status = "Project not opened" }
    } }
    func confirmDiscardProject() -> Bool {
        guard history.isDirty else { return true }
        let alert = NSAlert(); alert.messageText = "Save your project changes?"
        alert.informativeText = "Save a project copy before opening another project."
        alert.addButton(withTitle: "Keep Editing"); alert.addButton(withTitle: "Discard Changes")
        return alert.runModal() == .alertSecondButtonReturn
    }
    func choose(directory: Bool = false, multiple: Bool = false, ext: String? = nil, extensions: [String] = [], message: String? = nil) -> [URL] {
        let p = NSOpenPanel(); p.canChooseDirectories = directory; p.canChooseFiles = !directory; p.allowsMultipleSelection = multiple
        let types = (ext.map { [$0] } ?? extensions).compactMap { UTType(filenameExtension: $0) }
        if !types.isEmpty { p.allowedContentTypes = types }
        p.message = message ?? "Choose local files"
        return p.runModal() == .OK ? p.urls : []
    }
    func saveURL(_ name: String) -> URL? {
        let p = NSSavePanel(); p.nameFieldStringValue = name; p.canCreateDirectories = true
        let ext = URL(fileURLWithPath: name).pathExtension
        if ["bdproj", "cdproj"].contains(ext), let type = UTType(filenameExtension: ext) { p.allowedContentTypes = [type] }
        return p.runModal() == .OK ? p.url : nil
    }
    func newProject(cd isCD: Bool, blank: Bool = false, containers: Bool = false) {
        guard !visualDesignerActive else { status = "Save and close the Visual Designer first."; return }
        if !isCD && !confirmDiscardProject() { return }
        let paths = blank ? [] : choose(multiple: true,
            extensions: isCD ? ["wav"] : containers ? ["mp4", "mov", "mkv", "m2ts", "ts", "m4v"] : ["264", "h264", "avc"],
            message: isCD ? "Select stereo 16-bit / 44.1 kHz PCM WAV tracks" : containers ? "Copy compatible AVC and audio/subtitle streams. AAC and HEVC require externally prepared masters." : "Select AVC elementary streams. For MP4, MOV or MKV use Import Containers.")
        guard (blank || !paths.isEmpty), let dest = saveURL(isCD ? "Album.cdproj" : "Concert.bdproj") else { return }
        let title = dest.deletingPathExtension().lastPathComponent
        run(isCD ? .createCD(dest, paths, title) : containers ? .importDisc(dest, paths, title) : .createDisc(dest, paths, title), name: "Create project") { _ in
            if isCD { self.cd = dest } else { self.openProject(dest, revision: true) { self.history.reset(dest) } }
        }
    }
    func editCopy(_ operation: String, film: String, value: String, lang: String = "und") {
        guard !busy, let project else { return }
        do {
            let folder = FileManager.default.temporaryDirectory.appendingPathComponent("OpenDisc-Revisions", isDirectory: true)
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
            let dest = folder.appendingPathComponent(UUID().uuidString + ".bdproj")
            run(.editDisc(project, dest, operation, film, value, lang), name: "Edit project") { _ in
                self.openProject(dest, revision: true) { self.history.append(dest) }
            }
        } catch { log = error.localizedDescription; status = "Edit failed" }
    }
    func saveProjectCopy() {
        guard !visualDesignerActive else { status = "Save and close the Visual Designer first."; return }
        guard let project, let dest = saveURL((summary?.name ?? "Disc") + "-edit.bdproj") else { return }
        run(.editDisc(project, dest, "copy", "", "", "und"), name: "Save project copy") { _ in
            self.project = dest; self.history.markSaved(dest)
        }
    }
    func undoProject(_ redo: Bool = false) {
        guard let url = redo ? history.redoURL : history.undoURL else { return }
        openProject(url, revision: true) { if redo { self.history.redo() } else { self.history.undo() } }
    }
    func undoCD(_ redo: Bool = false) {
        guard let current = cdProject, let next = cdHistory.restore(current: current, redo: redo) else { return }
        cdProject = next
        if let cdSelection, !next.tracks.indices.contains(cdSelection) {
            self.cdSelection = next.tracks.isEmpty ? nil : next.tracks.count - 1
        }
        cdDirty = true
    }
    var visualDesignerUndo: ((Bool) -> Void)?
    func undoFocused(_ redo: Bool = false) {
        if let text = NSApp.keyWindow?.firstResponder as? NSTextView, let manager = text.undoManager,
           (redo ? manager.canRedo : manager.canUndo) {
            if redo { manager.redo() } else { manager.undo() }
        } else if let visualDesignerUndo { visualDesignerUndo(redo) }
        else if workspace == .audio { undoCD(redo) }
        else { undoProject(redo) }
    }
    func canClose() -> Bool {
        if visualDesignerCanClose?() == false { status = "Saving the visual draft. Keep the Designer open until it is saved."; return false }
        if busy { status = "Wait for the current job before closing."; return false }
        if cdDirty {
            let a = NSAlert(); a.messageText = "Save your Audio CD layout?"
            a.addButton(withTitle: "Save Copy…"); a.addButton(withTitle: "Discard"); a.addButton(withTitle: "Cancel")
            switch a.runModal() {
            case .alertFirstButtonReturn: saveCDCopy(); if cdDirty { return false }
            case .alertSecondButtonReturn: break
            default: return false
            }
        }
        if dirty {
            let a = NSAlert(); a.messageText = "Save menu source changes?"
            a.addButton(withTitle: "Save"); a.addButton(withTitle: "Discard"); a.addButton(withTitle: "Cancel")
            switch a.runModal() {
            case .alertFirstButtonReturn: saveCode(); if dirty { return false }
            case .alertSecondButtonReturn: break
            default: return false
            }
        }
        if history.isDirty {
            let a = NSAlert(); a.messageText = "Save a copy of your disc project?"
            a.informativeText = "Your original project has not been overwritten."
            a.addButton(withTitle: "Save Copy…"); a.addButton(withTitle: "Discard"); a.addButton(withTitle: "Cancel")
            switch a.runModal() {
            case .alertFirstButtonReturn: saveProjectCopy(); return false
            case .alertSecondButtonReturn: return true
            default: return false
            }
        }
        return true
    }
    func saveCDCopy() {
        guard let cdProject, let url = saveURL(cdProject.title+".cdproj") else { return }
        do { try cdProject.saveNew(url); cd = url; cdDirty = false }
        catch { log = error.localizedDescription; showLog = true }
    }
    func openProjectDialog() {
        guard !busy, !visualDesignerActive else { return }
        if let url = choose(ext: "bdproj", message: "Open an existing Blu-ray project").first {
            openDocument(url)
        }
    }
    func openDocument(_ url: URL) {
        guard !visualDesignerActive else { status = "Save and close the Visual Designer first."; return }
        if busy { status = "Wait for the current job before opening a document."; return }
        if url.pathExtension.lowercased() == "cdproj" {
            if cdDirty { workspace = .audio; status = "Save your current album before opening another."; return }
            do { cdProject = try AudioCDProject.load(url); cd = url; cdSelection = cdProject?.tracks.isEmpty == false ? 0 : nil; workspace = .audio }
            catch { log = error.localizedDescription; showLog = true }
        } else if url.pathExtension.lowercased() == "bdproj" { workspace = .project; openProject(url) }
    }
    func activateMenuAction(_ action: String) {
        let parts = action.split(separator: ":", maxSplits: 1).map(String.init)
        if parts.count == 2, ["menu", "page"].contains(parts[0]), let preview {
            let scope = parts[0] == "menu" ? build?.appendingPathComponent("menus") : preview.deletingLastPathComponent().deletingLastPathComponent()
            if let scope, let next = previews.first(where: { $0.deletingLastPathComponent() == scope.appendingPathComponent(parts[1]) && $0.lastPathComponent == preview.lastPathComponent }) { self.preview = next }
        }
        status = "Menu action: " + action
    }
    func captureOutput(_ text: String, fallback: URL) {
        let last = text.split(whereSeparator: \.isNewline).last.map(String.init) ?? ""
        let candidate = URL(fileURLWithPath: last)
        output = last.hasPrefix("/") && FileManager.default.fileExists(atPath: candidate.path) ? candidate : fallback
    }
    func reveal(_ url: URL?) { if let url { NSWorkspace.shared.activateFileViewerSelecting([url]) } }
    func copy(_ url: URL?) { if let url { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(url.path, forType: .string) } }
    func loadSource(_ dir: URL) {
        guard !dirty else { status = "Save source before switching folders"; return }
        visualSourceNeedsExport = false;visualDraftOrigin = dir
        if let project {
            Task { [weak self] in
                let draft = try? await VisualDraftStore.shared.latest(project: project, source: dir)
                if self?.source == dir, self?.project == project, self?.visualDesignerActive == false { self?.visualSourceNeedsExport = draft?.needsExport == true }
            }
        }
        if FileManager.default.fileExists(atPath:dir.appendingPathComponent("visual-design.json").path) {
            var recent = UserDefaults.standard.stringArray(forKey:"native.visual.sources") ?? []
            recent.removeAll { $0 == dir.path };recent.insert(dir.path,at:0)
            UserDefaults.standard.set(Array(recent.prefix(12)),forKey:"native.visual.sources")
        }
        source = dir; files = []; selectedFile = nil; code = ""; previews = []; preview = nil; build = nil; builtForProject = nil; compiled = nil; compiledModel = nil
        // Only edit regular source files inside the selected root, no symlinks.
        let root = dir.resolvingSymlinksInPath().standardizedFileURL.path
        if let e = FileManager.default.enumerator(at: dir, includingPropertiesForKeys: [.isRegularFileKey,.isSymbolicLinkKey], options: [.skipsHiddenFiles,.skipsPackageDescendants]) {
            for case let u as URL in e {
                let v = try? u.resourceValues(forKeys: [.isRegularFileKey,.isSymbolicLinkKey]); if v?.isSymbolicLink == true { e.skipDescendants(); continue }
                if v?.isRegularFile == true, ["html","css","yaml","yml"].contains(u.pathExtension.lowercased()), u.resolvingSymlinksInPath().path.hasPrefix(root + "/") { files.append(u) }
                if files.count >= 500 { break }
            }
        }
        files.sort { $0.path < $1.path }; if let f = files.first { openFile(f) }
    }
    func openFile(_ file: URL) {
        guard !dirty else { status = "Save current file before switching"; return }
        do { guard let source, file.resolvingSymlinksInPath().path.hasPrefix(source.resolvingSymlinksInPath().path + "/"), ((try file.resourceValues(forKeys: [.fileSizeKey])).fileSize ?? Int.max) <= 1_000_000 else { throw EngineError.invalid("Source is outside project or too large") }; code = try String(contentsOf: file, encoding: .utf8); loadedCode = code; selectedFile = file }
        catch { status = error.localizedDescription }
    }
    func saveCode() {
        guard let selectedFile, let source, selectedFile.resolvingSymlinksInPath().path.hasPrefix(source.resolvingSymlinksInPath().path + "/") else { return }
        do {
            guard try String(contentsOf: selectedFile, encoding: .utf8) == loadedCode else { throw EngineError.invalid("Source changed on disk. Preserve your edits and reopen the file before saving.") }
            guard code.utf8.count <= 1_000_000 else { throw EngineError.invalid("Source exceeds the editor's 1 MB limit") }
            try code.write(to: selectedFile, atomically: true, encoding: .utf8); loadedCode = code; dirty = false; status = "Source saved — rebuild required"; build = nil; builtForProject = nil; compiled = nil; compiledModel = nil; previews = []; preview = nil
        }
        catch { status = error.localizedDescription }
    }
    func applyGeometry(_ page: CompiledMenuModel.Page, button: String, box: [Int]) {
        guard !busy, !dirty, let source, let file = page.source_file else { status = "Save source before applying a canvas change."; return }
        let url = source.appendingPathComponent(file)
        openFile(url)
        guard selectedFile == url else { return }
        do {
            code = try MenuSourcePatch.applying(to: code, buttonID: button, box: box)
            dirty = true; status = "Geometry added to HTML source. Save and rebuild to validate."
        } catch { status = error.localizedDescription }
    }
    func loadBuild(_ dir: URL) {
        build = dir; builtForProject = project; compiled = dir.appendingPathComponent("compiled.bdproj"); previews = []; compiledModel = (try? Data(contentsOf:dir.appendingPathComponent("menu-model.json"))).flatMap { try? JSONDecoder().decode(CompiledMenuModel.self,from:$0) }
        if let e = FileManager.default.enumerator(at: dir, includingPropertiesForKeys: nil, options: [.skipsHiddenFiles]) { for case let u as URL in e where u.lastPathComponent == "hdmv-preview.png" || u.lastPathComponent == "preview.png" { previews.append(u) } }
        previews.sort { $0.path < $1.path }; preview = previews.first(where: {$0.lastPathComponent == "hdmv-preview.png"}) ?? previews.first
    }
}

@main struct NativeApp: App {
    @StateObject private var studio = Studio()
    @NSApplicationDelegateAdaptor(StudioAppDelegate.self) private var delegate
    var body: some Scene {
        WindowGroup("OpenDisc Studio Native", id: "studio") {
            StudioView(studio: studio).frame(minWidth: 950, minHeight: 660)
                .background(WindowPolicy(studio: studio))
                .onAppear { delegate.studio = studio; LaunchMetrics.recordIfRequested(); KeyboardSmoke.runIfRequested() }
                .onOpenURL { studio.openDocument($0) }
        }
        .defaultSize(width: 1280, height: 820)
        .windowToolbarStyle(.unified)
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("New Empty Project…") { studio.newProject(cd: false, blank: true) }.keyboardShortcut("n").disabled(studio.busy || studio.visualDesignerActive)
                Button("Open Blu-ray Project…") { studio.openProjectDialog() }.keyboardShortcut("o").disabled(studio.busy || studio.visualDesignerActive)
                Button("Save Project Copy…") { studio.saveProjectCopy() }.keyboardShortcut("s", modifiers: [.command, .shift]).disabled(studio.project == nil || studio.busy || studio.visualDesignerActive)
                Button("Save") { studio.saveFocused() }.keyboardShortcut("s").disabled((!studio.dirty && !studio.visualDesignerActive) || studio.busy)
            }
            CommandGroup(replacing: .undoRedo) {
                Button("Undo") { studio.undoFocused() }.keyboardShortcut("z").disabled(studio.busy)
                Button("Redo") { studio.undoFocused(true) }.keyboardShortcut("z", modifiers: [.command, .shift]).disabled(studio.busy)
            }
        }
        Settings { SettingsView(studio: studio).padding(24).frame(width: 650) }
    }
}
struct StudioView: View {
    @ObservedObject var studio: Studio
    var body: some View {
        NavigationSplitView {
            VStack(alignment: .leading, spacing: 16) {
                VStack(alignment: .leading, spacing: 4) { Text("OPENDISC").font(.caption.weight(.semibold)).tracking(2); Text("Studio Native").font(.title2.weight(.semibold)); Text("Disc authoring").font(.caption).foregroundStyle(.secondary) }.padding(.horizontal, 14).padding(.top, 15)
                List(Workspace.allCases, selection: $studio.workspace) { w in Label(w.rawValue, systemImage: w.icon).tag(w) }.listStyle(.sidebar)
                Divider(); Label("Master only · no burning", systemImage: "lock.shield").font(.caption).foregroundStyle(.secondary).padding(12)
            }.navigationSplitViewColumnWidth(min: 190, ideal: 220)
        } detail: {
            VStack(spacing: 0) {
                Group { switch studio.workspace ?? .project { case .project: ProjectView(s: studio); case .menu: MenuView(s: studio); case .master: MasterView(s: studio); case .audio: AudioView(s: studio); case .settings: SettingsView(studio: studio).padding(24) } }.frame(maxWidth: .infinity,maxHeight: .infinity,alignment: .topLeading)
                Divider(); HStack { if studio.busy { ProgressView().controlSize(.small) }; Text(studio.status).font(.caption.weight(.medium)); Spacer(); Text("Local authoring · Original media retained").font(.caption).foregroundStyle(.secondary) }.padding(10)
                JobsView(studio: studio)
                DisclosureGroup("Engine log", isExpanded: $studio.showLog) { ScrollView { Text(studio.log).font(.system(.caption,design: .monospaced)).textSelection(.enabled).frame(maxWidth: .infinity,alignment: .leading).padding(8) }.frame(height: 110) }.padding(.horizontal,12).padding(.bottom,8)
            }
        }.toolbar { ToolbarItem(placement: .primaryAction) { Button { studio.openProjectDialog() } label: { Label("Open Project",systemImage: "folder") }.disabled(studio.busy) } }
    }
}
struct Heading: View { let title: String; let subtitle: String; var body: some View { VStack(alignment:.leading,spacing:4) { Text(title).font(.largeTitle.weight(.semibold)); Text(subtitle).foregroundStyle(.secondary) }.frame(maxWidth:.infinity,alignment:.leading) } }
struct MasterView: View {
    @ObservedObject var s:Studio; @State private var label="DISC"; @State private var format="iso"; @State private var capacity="BD-50"; @State private var data:URL?; @State private var isData=false
    var body: some View { VStack(alignment:.leading,spacing:18) { Heading(title:"Mastering",subtitle:"Create a standard image for Open Burning Suite — no physical drive access.")
        Form { Toggle("Data disc instead of Blu-ray project",isOn:$isData); if isData { HStack { Text(data?.path ?? "No folder selected"); Button("Choose…") { data=s.choose(directory:true).first } } } else { LabeledContent("Project",value:s.project?.lastPathComponent ?? "No project") }; TextField("Volume label",text:$label); Picker("Format",selection:$format) { ForEach(["iso","folder","package"],id:\.self) {Text($0).tag($0)} }; Picker("Capacity",selection:$capacity) { ForEach(["BD-25","BD-50","BDXL-100","BDXL-128","DVD-5","DVD-9","CD-700"],id:\.self) {Text($0).tag($0)} } }.formStyle(.grouped).disabled(s.busy)
        HStack { Button(s.busy ? "Queue Master…" : "Export Master…") { if let out=s.choose(directory:true).first,let input=(isData ? data : s.project) { s.run(isData ? .dataMaster(input,out,label,format,capacity) : .master(input,out,label,format,capacity),name:"Master export") { text in s.captureOutput(text,fallback:out) } } }.buttonStyle(.borderedProminent).disabled((isData ? data == nil : s.project == nil) || (!isData && !capacity.hasPrefix("BD"))); Button("Verify Package…") { if let u=s.choose(directory:true).first {s.run(.verifyMaster(u),name:"Verify master")} }.disabled(s.busy); Button("Reveal Output") {s.reveal(s.output)}.disabled(s.output == nil); Button("Copy Path") {s.copy(s.output)}.disabled(s.output == nil); Button("SHA-256 File…") { if let u=s.choose().first { s.runNative(name:"SHA-256 file",operation:{try nativeSHA256(u)}) } }.disabled(s.busy) }; Spacer(); Text("Existing S mastering engine; warnings block export by default. No automatic media transcoding.").font(.caption).foregroundStyle(.secondary)
    }.padding(24) }
}
struct SettingsView: View {
    @ObservedObject var studio:Studio
    var body: some View { VStack(alignment:.leading,spacing:16) {Heading(title:"Settings",subtitle:"Native runtime and independent S engine")
        Form { TextField("Backend folder",text:$studio.root); TextField("Python executable",text:$studio.python); Button("Choose backend…") {if let u=studio.choose(directory:true).first {studio.root=u.path}}; Button("Choose Python…") {if let u=studio.choose().first {studio.python=u.path}} }.formStyle(.grouped)
        HStack {Button("Save Settings") {studio.saveSettings()}.buttonStyle(.borderedProminent); Button("Runtime Diagnostics") {studio.run(.diagnostics,name:"Runtime diagnostics")}}.disabled(studio.busy); Text("Architecture: \(ProcessInfo.processInfo.operatingSystemVersionString). Use ARM64 Python and tools on Apple Silicon.").font(.caption).foregroundStyle(.secondary); Spacer()
    } }
}
#else
import Foundation
@main struct NativeApp { static func main() { print("OpenDisc Studio Native UI requires macOS 14+. Run swift test to test the portable engine bridge.") } }
#endif
