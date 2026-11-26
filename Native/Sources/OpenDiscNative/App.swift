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
    @Published var source: URL?; @Published var build: URL?; @Published var compiled: URL?
    @Published var files: [URL] = []; @Published var selectedFile: URL?; @Published var code = ""; @Published var dirty = false
    @Published var previews: [URL] = []; @Published var preview: URL?; @Published var compiledModel: CompiledMenuModel?
    @Published var cd: URL?; @Published var output: URL?
    init() {
        let env = ProcessInfo.processInfo.environment, defaults = UserDefaults.standard
        let config = RuntimeDiscovery.configuration(environment: env,
            savedRoot: defaults.string(forKey: "native.n2.root"), savedPython: defaults.string(forKey: "native.python"),
            executable: Bundle.main.executableURL ?? URL(fileURLWithPath: CommandLine.arguments[0]),
            resources: Bundle.main.resourceURL, workingDirectory: URL(fileURLWithPath: FileManager.default.currentDirectoryPath))
        root = config.root.path; python = config.python.path
    }
    func saveSettings() { UserDefaults.standard.set(root, forKey: "native.n2.root"); UserDefaults.standard.set(python, forKey: "native.python") }
    func run(_ cmd: EngineCommand, name: String, onSuccess: @escaping (String)->Void = {_ in}) {
        guard !busy else { return }; busy = true; status = name; log = "Running \(name)…\nThe interface remains available; wait for this job before starting another."
        let engine = Engine(.init(root: URL(fileURLWithPath: root), python: URL(fileURLWithPath: python)))
        Task { do { let result = try await engine.run(cmd); log = result.output; status = "Completed: \(name)"; busy = false; onSuccess(result.output) } catch { log = error.localizedDescription; status = "Failed: \(name)"; busy = false } }
    }
    func openProject(_ url: URL) { run(.inspectProject(url), name: "Open project") { text in
        do { let s = try JSONDecoder().decode(DiscSummary.self, from: Data(text.utf8)); self.project = url; self.summary = s }
        catch { self.log = "Cannot decode project: \(error)"; self.status = "Project not opened" }
    } }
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
        let paths = blank ? [] : choose(multiple: true,
            extensions: isCD ? ["wav"] : containers ? ["mp4", "mov", "mkv", "m2ts", "ts", "m4v"] : ["264", "h264", "avc"],
            message: isCD ? "Select stereo 16-bit / 44.1 kHz PCM WAV tracks" : containers ? "Copy compatible AVC and audio/subtitle streams. AAC and HEVC require externally prepared masters." : "Select AVC elementary streams. For MP4, MOV or MKV use Import Containers.")
        guard (blank || !paths.isEmpty), let dest = saveURL(isCD ? "Album.cdproj" : "Concert.bdproj") else { return }
        let title = dest.deletingPathExtension().lastPathComponent
        run(isCD ? .createCD(dest, paths, title) : containers ? .importDisc(dest, paths, title) : .createDisc(dest, paths, title), name: "Create project") { _ in
            if isCD { self.cd = dest } else { self.openProject(dest) }
        }
    }
    func editCopy(_ operation: String, film: String, value: String, lang: String = "und") {
        guard let project, let dest = saveURL(project.deletingPathExtension().lastPathComponent + "-edit.bdproj") else { return }
        run(.editDisc(project, dest, operation, film, value, lang), name: "Save edited project copy") { _ in self.openProject(dest) }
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
        source = dir; files = []; selectedFile = nil; code = ""; previews = []; preview = nil; build = nil; compiled = nil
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
        do { guard let source, file.resolvingSymlinksInPath().path.hasPrefix(source.resolvingSymlinksInPath().path + "/"), ((try file.resourceValues(forKeys: [.fileSizeKey])).fileSize ?? Int.max) <= 1_000_000 else { throw EngineError.invalid("Source is outside project or too large") }; code = try String(contentsOf: file, encoding: .utf8); selectedFile = file }
        catch { status = error.localizedDescription }
    }
    func saveCode() {
        guard let selectedFile, let source, selectedFile.resolvingSymlinksInPath().path.hasPrefix(source.resolvingSymlinksInPath().path + "/") else { return }
        do { try code.write(to: selectedFile, atomically: true, encoding: .utf8); dirty = false; status = "Source saved — rebuild required"; build = nil; compiled = nil; previews = []; preview = nil }
        catch { status = error.localizedDescription }
    }
    func loadBuild(_ dir: URL) {
        build = dir; compiled = dir.appendingPathComponent("compiled.bdproj"); previews = []; compiledModel = (try? Data(contentsOf:dir.appendingPathComponent("menu-model.json"))).flatMap { try? JSONDecoder().decode(CompiledMenuModel.self,from:$0) }
        if let e = FileManager.default.enumerator(at: dir, includingPropertiesForKeys: nil, options: [.skipsHiddenFiles]) { for case let u as URL in e where u.lastPathComponent == "hdmv-preview.png" || u.lastPathComponent == "preview.png" { previews.append(u) } }
        previews.sort { $0.path < $1.path }; preview = previews.first(where: {$0.lastPathComponent == "hdmv-preview.png"}) ?? previews.first
    }
}

@main struct NativeApp: App {
    @StateObject private var studio = Studio()
    var body: some Scene {
        WindowGroup("OpenDisc Studio Native") { StudioView(studio: studio).frame(minWidth: 950, minHeight: 660) }
        .defaultSize(width: 1280, height: 820)
        .commands { CommandGroup(replacing: .newItem) { Button("Open Blu-ray Project…") { if let u = studio.choose(ext: "bdproj").first { studio.openProject(u) } }.keyboardShortcut("o").disabled(studio.busy) } }
        Settings { SettingsView(studio: studio).padding(24).frame(width: 650) }
    }
}
struct StudioView: View {
    @ObservedObject var studio: Studio; @State private var workspace: Workspace? = .project
    var body: some View {
        NavigationSplitView {
            VStack(alignment: .leading, spacing: 16) {
                VStack(alignment: .leading, spacing: 4) { Text("OPENDISC").font(.caption.weight(.semibold)).tracking(2); Text("Studio Native").font(.title2.weight(.semibold)); Text("N2 · Hybrid engine").font(.caption).foregroundStyle(.secondary) }.padding(.horizontal, 14).padding(.top, 15)
                List(Workspace.allCases, selection: $workspace) { w in Label(w.rawValue, systemImage: w.icon).tag(w) }.listStyle(.sidebar)
                Divider(); Label("Master only · no burning", systemImage: "lock.shield").font(.caption).foregroundStyle(.secondary).padding(12)
            }.navigationSplitViewColumnWidth(min: 190, ideal: 220)
        } detail: {
            VStack(spacing: 0) {
                Group { switch workspace ?? .project { case .project: ProjectView(s: studio); case .menu: MenuView(s: studio); case .master: MasterView(s: studio); case .audio: AudioView(s: studio); case .settings: SettingsView(studio: studio).padding(24) } }.frame(maxWidth: .infinity,maxHeight: .infinity,alignment: .topLeading)
                Divider(); HStack { if studio.busy { ProgressView().controlSize(.small) }; Text(studio.status).font(.caption.weight(.medium)); Spacer(); Text("S authoring engine · native workspace").font(.caption).foregroundStyle(.secondary) }.padding(10)
                DisclosureGroup("Engine log") { ScrollView { Text(studio.log).font(.system(.caption,design: .monospaced)).textSelection(.enabled).frame(maxWidth: .infinity,alignment: .leading).padding(8) }.frame(height: 110) }.padding(.horizontal,12).padding(.bottom,8)
            }
        }.toolbar { ToolbarItem(placement: .primaryAction) { Button { if let u = studio.choose(ext: "bdproj").first { studio.openProject(u); workspace = .project } } label: { Label("Open Project",systemImage: "folder") }.disabled(studio.busy) } }
    }
}
struct Heading: View { let title: String; let subtitle: String; var body: some View { VStack(alignment:.leading,spacing:4) { Text(title).font(.largeTitle.weight(.semibold)); Text(subtitle).foregroundStyle(.secondary) }.frame(maxWidth:.infinity,alignment:.leading) } }
struct ProjectView: View {
    @ObservedObject var s: Studio
    @State private var selected: String?
    @State private var value = ""
    @State private var lang = "und"
    @State private var player: AVPlayer?
    @State private var previewName = ""
    var body: some View { VStack(alignment:.leading,spacing:16) {
        Heading(title:s.summary?.name ?? "Disc project",subtitle:"Inspect your Blu-ray project and prepare a script menu.")
        HStack {
            Button("New Empty…") { s.newProject(cd:false,blank:true) }
            Button("Import AVC…") { s.newProject(cd:false) }
            Button("Import Containers…") { s.newProject(cd:false,containers:true) }.buttonStyle(.borderedProminent)
            Button("Inspect Media…") { if let u=s.choose().first { s.run(.inspectMedia(u),name:"Inspect media") } }
        }.disabled(s.busy)
        Text("Container import copies compatible streams into a sibling Media folder. Unsupported codecs or timing offsets block import. No transcoding.").font(.caption).foregroundStyle(.secondary)
        if let p=s.summary {
            HStack { Label(p.profile,systemImage:"disc"); Spacer(); Text("\(p.films.count) titles · \(p.menus.count) menus") }.foregroundStyle(.secondary)
            HSplitView {
                VStack(alignment:.leading) {
                    Table(p.films,selection:$selected) { TableColumn("Title",value:\.name); TableColumn("Audio") { f in Text("\(f.audio)") }; TableColumn("Subs") { f in Text("\(f.subtitles)") }; TableColumn("Chapters") { f in Text("\(f.chapters)") } }
                    Button("Add AVC title…") { if let u=s.choose().first { s.editCopy("add-title",film:"",value:u.path) } }.disabled(s.busy)
                    Text("Menu pages").font(.headline); List(p.menus) { m in HStack { Text(m.name); Spacer(); Text("\(m.buttons) buttons").foregroundStyle(.secondary) } }.frame(minHeight:60,maxHeight:100)
                }.frame(minWidth:320)
                VStack(alignment:.leading,spacing:10) {
                    Text("TITLE INSPECTOR").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                    if let f=p.films.first(where:{$0.id==selected}) {
                        Text(f.name).font(.headline); Text(f.video ?? "No video").font(.caption).textSelection(.enabled)
                        TextField("New title name / chapter HH:MM:SS.mmm",text:$value)
                        HStack { Button("Rename…") {s.editCopy("rename",film:f.id,value:value)}; Button("Add Chapter…") {s.editCopy("chapter",film:f.id,value:value)} }.disabled(s.busy || value.isEmpty)
                        TextField("Language (ISO 639-2)",text:$lang)
                        HStack { Button("Attach Audio…") {if let u=s.choose().first {s.editCopy("audio",film:f.id,value:u.path,lang:lang)}}; Button("Attach Subtitle…") {if let u=s.choose().first {s.editCopy("subtitle",film:f.id,value:u.path,lang:lang)}} }.disabled(s.busy)
                        Text("Edits create a new .bdproj; the previous project is retained.").font(.caption).foregroundStyle(.secondary)
                    } else { Text("Select a title to edit.").foregroundStyle(.secondary) }
                    Divider()
                    Button("Preview Local Media…") { if let u=s.choose().first { player?.pause(); player=AVPlayer(url:u); previewName=u.lastPathComponent } }
                    if let player { VideoPlayer(player:player).frame(minHeight:120); Text(previewName).font(.caption); Button("Close Preview") {player.pause();self.player=nil} }
                    Text("AVFoundation preview only; unsupported elementary streams may not play. This is not Blu-ray navigation validation.").font(.caption).foregroundStyle(.secondary)
                    Spacer(minLength:0)
                }.frame(minWidth:280)
            }
        } else { ContentUnavailableView("No project open",systemImage:"film.stack",description:Text("Open a .bdproj or create a new project.")) }

    }.padding(24) }
}
struct MenuView: View {
    @ObservedObject var s: Studio; @State private var template="concert"; @State private var popup=true; @State private var draft=false
    var body: some View { VStack(alignment:.leading,spacing:12) {
        Heading(title:"Script Menu",subtitle:"HTML · CSS · YAML  /  HDMV compiler preview")
        HStack { Picker("Template",selection:$template) { ForEach(["concert","cinema","minimal"],id:\.self) { Text($0).tag($0) } }.frame(width:185); Toggle("Pop-up",isOn:$popup); Button("New…") { if let u=s.saveURL("ConcertMenu") { s.run(.initMenu(u,template,popup),name:"Create template") { _ in s.loadSource(u) } } }; Button("Open Source…") { if let u=s.choose(directory:true).first { s.loadSource(u) } }; Spacer(); Button("Save Source") { s.saveCode() }.disabled(!s.dirty); Button("Validate") { if let src=s.source { s.run(.validateMenu(src),name:"Validate source") } }.disabled(s.source == nil || s.dirty); Button("Build + Test…") { if let p=s.project,let src=s.source,let out=s.saveURL("CompiledMenu-\(UUID().uuidString.prefix(6))") { s.run(.buildMenu(src,p,out),name:"Compile HDMV") { _ in s.loadBuild(out) } } }.buttonStyle(.borderedProminent).disabled(s.project == nil || s.source == nil || s.dirty) }.disabled(s.busy)
        HSplitView { VStack(alignment:.leading) { Text("SOURCE").font(.caption.weight(.semibold)).foregroundStyle(.secondary); List(s.files,id:\.self) { f in Button { s.openFile(f) } label: { Label(f.lastPathComponent,systemImage:"doc.text").foregroundStyle(s.selectedFile == f ? Color.accentColor : Color.primary) }.buttonStyle(.plain).disabled(s.dirty) }.frame(minHeight:100,maxHeight:155); TextEditor(text:Binding(get:{s.code},set:{s.code=$0;s.dirty=true})).font(.system(.body,design:.monospaced)).disabled(s.selectedFile == nil || s.busy) }.frame(minWidth:260)
            VStack(alignment:.leading) { Toggle("Draft HTML (inline only)",isOn:$draft).disabled(s.selectedFile?.pathExtension != "html"); if draft && s.selectedFile?.pathExtension == "html" { DraftWebView(html:s.code) } else { Text("COMPILED PREVIEW").font(.caption.weight(.semibold)).foregroundStyle(.secondary); Picker("Page",selection:$s.preview) { Text("None").tag(URL?.none); ForEach(s.previews,id:\.self) { u in Text(u.path.replacingOccurrences(of:(s.build?.path ?? "")+"/",with:"")).tag(Optional(u)) } }.labelsHidden(); if let p=s.preview,let image=NSImage(contentsOf:p) { CompiledCanvas(image:image,page:s.compiledModel?.page(for:p)).id(p) } else { ContentUnavailableView("No compiled preview",systemImage:"rectangle.on.rectangle",description:Text("Build a script menu to view the rendered pages.")) } }; HStack { Button("Test") { if let u=s.compiled {s.run(.testMenu(u),name:"Test menu")} }; Button("Verify") { if let u=s.build {s.run(.verifyMenu(u),name:"Verify menu")} }; Button("Reveal Build") { s.reveal(s.build) }; Button("Open Compiled Project") { if let u=s.compiled { s.openProject(u) } } }.disabled(s.build == nil || s.busy) }.frame(minWidth:300) }
        Text("Draft preview does not expand Jinja or load external CSS/assets. Compiled preview updates after build. BD-J and runtime CSS animation are not supported. Script source remains authoritative.").font(.caption).foregroundStyle(.secondary)
    }.padding(24) }
}
struct MasterView: View {
    @ObservedObject var s:Studio; @State private var label="DISC"; @State private var format="iso"; @State private var capacity="BD-50"; @State private var data:URL?; @State private var isData=false
    var body: some View { VStack(alignment:.leading,spacing:18) { Heading(title:"Mastering",subtitle:"Create a standard image for Open Burning Suite — no physical drive access.")
        Form { Toggle("Data disc instead of Blu-ray project",isOn:$isData); if isData { HStack { Text(data?.path ?? "No folder selected"); Button("Choose…") { data=s.choose(directory:true).first } } } else { LabeledContent("Project",value:s.project?.lastPathComponent ?? "No project") }; TextField("Volume label",text:$label); Picker("Format",selection:$format) { ForEach(["iso","folder","package"],id:\.self) {Text($0).tag($0)} }; Picker("Capacity",selection:$capacity) { ForEach(["BD-25","BD-50","BDXL-100","BDXL-128","DVD-5","DVD-9","CD-700"],id:\.self) {Text($0).tag($0)} } }.formStyle(.grouped).disabled(s.busy)
        HStack { Button("Export Master…") { if let out=s.choose(directory:true).first,let input=(isData ? data : s.project) { s.run(isData ? .dataMaster(input,out,label,format,capacity) : .master(input,out,label,format,capacity),name:"Master export") { text in s.captureOutput(text,fallback:out) } } }.buttonStyle(.borderedProminent).disabled(s.busy || (isData ? data == nil : s.project == nil) || (!isData && !capacity.hasPrefix("BD"))); Button("Verify Package…") { if let u=s.choose(directory:true).first {s.run(.verifyMaster(u),name:"Verify master")} }.disabled(s.busy); Button("Reveal Output") {s.reveal(s.output)}.disabled(s.output == nil); Button("Copy Path") {s.copy(s.output)}.disabled(s.output == nil); Button("SHA-256 File…") { if let u=s.choose().first { s.busy=true;s.status="Hashing file";Task{ do {s.log=try await Task.detached{try nativeSHA256(u)}.value;s.status="SHA-256 complete"} catch{s.log=error.localizedDescription;s.status="Hash failed"};s.busy=false} } }.disabled(s.busy) }; Spacer(); Text("Existing S mastering engine; warnings block export by default. No automatic media transcoding.").font(.caption).foregroundStyle(.secondary)
    }.padding(24) }
}
struct AudioView: View {
    @ObservedObject var s:Studio; @State private var format="both"; @State private var waveform:PCMOverview?; @State private var waveBusy=false
    var body: some View { VStack(alignment:.leading,spacing:18) { Heading(title:"Audio CD",subtitle:"Bit-preserving PCM mastering · BIN/CUE and WAV/CUE")
        HStack { Button("Open CD Project…") { if let u=s.choose(ext:"cdproj").first {s.cd=u} }; Button("New from WAV…") {s.newProject(cd:true)}; Button("Inspect WAV…") {if let u=s.choose(ext:"wav").first {s.run(.inspectCD(u),name:"Inspect PCM")}} }.disabled(s.busy)
        Button("Native PCM Waveform…") { if let u=s.choose(ext:"wav").first { waveBusy=true; waveform=nil; Task { do { let result=try await Task.detached{try NativePCM.analyze(u)}.value; waveform=result } catch {s.log=error.localizedDescription};waveBusy=false } } }.disabled(waveBusy || s.busy)
        if waveBusy { ProgressView() }; if let waveform { NativeWaveform(overview:waveform) }
        Form { LabeledContent("Project",value:s.cd?.path ?? "No .cdproj selected"); Picker("Export format",selection:$format) {ForEach(["bin","wav","both"],id:\.self){Text($0.uppercased()).tag($0)}} }.formStyle(.grouped)
        HStack {Button("Validate") {if let p=s.cd {s.run(.validateCD(p),name:"Validate CD layout")}}.disabled(s.cd == nil || s.busy); Button("Export…") {if let p=s.cd,let out=s.choose(directory:true).first {s.run(.exportCD(p,out,format),name:"Audio CD mastering") { text in s.captureOutput(text,fallback:out) }}}.buttonStyle(.borderedProminent).disabled(s.cd == nil || s.busy); Button("Verify…") {if let u=s.choose(directory:true).first{s.run(.verifyCD(u),name:"Verify CD master")}}.disabled(s.busy) }; Spacer(); Text("For waveform, trim, gap and metadata editing, use the original S Audio CD Studio. PCM remains 16-bit / 44.1 kHz / stereo.").font(.caption).foregroundStyle(.secondary)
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
