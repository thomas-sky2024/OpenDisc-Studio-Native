// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import StudioCore

@main enum StudioNativeCLI {
    static func main() async {
        do {
            let args = Array(CommandLine.arguments.dropFirst())
            switch args.first {
            case "rle-encode", "rle-decode":
                guard args.count == 4, let width = Int(args[2]), let height = Int(args[3]) else { throw EngineError.invalid("Expected RLE input, width and height") }
                let input = try Data(contentsOf: URL(fileURLWithPath: args[1]))
                let output = try args[0] == "rle-encode" ? GraphicsRLE.encode(input, width: width, height: height) : GraphicsRLE.decode(input, width: width, height: height)
                FileHandle.standardOutput.write(output)
            #if os(macOS)
            case "cd-export" where args.count == 4:
                let project = try AudioCDProject.load(URL(fileURLWithPath: args[1]))
                print(try NativeAudioCD.export(project, parent: URL(fileURLWithPath: args[2]), mode: args[3]).path)
            case "cd-plan" where args.count == 2:
                let project = try AudioCDProject.load(URL(fileURLWithPath: args[1]))
                let layout = try NativeAudioCD.plan(project)
                let rows: [[String: Any]] = layout.rows.map { ["number": $0.number, "source_start": $0.start, "source_end": $0.end, "pad_samples": $0.pad, "silence_sectors": $0.gap, "index00_sectors": $0.recordedGap, "offset": $0.offset, "index00": $0.index00.map { $0 as Any } ?? NSNull(), "index01": $0.index01, "sectors": $0.sectors] }
                print(String(decoding: try JSONSerialization.data(withJSONObject: ["sectors": layout.sectors, "tracks": rows], options: [.sortedKeys]), as: UTF8.self))
            #endif
            case "menu-nav" where args.count == 2:
                let model = try JSONDecoder().decode(CompiledMenuModel.self, from: Data(contentsOf: URL(fileURLWithPath: args[1])))
                let output = model.pages.map { NativeMenuNavigation.links(for: $0.buttons) }
                print(String(decoding: try JSONSerialization.data(withJSONObject: output, options: [.sortedKeys]), as: UTF8.self))
            case "menu-patch" where args.count == 4:
                let source = try String(contentsOfFile: args[1], encoding: .utf8)
                let box = try JSONDecoder().decode([Int].self, from: Data(args[3].utf8))
                print(try MenuSourcePatch.applying(to: source, buttonID: args[2], box: box))
            case "pcm-info" where args.count == 2:
                let info = try NativePCM.analyze(URL(fileURLWithPath: args[1]))
                print("{\"frames\":\(info.frames),\"seconds\":\(info.seconds),\"sectorAligned\":\(info.sectorAligned)}")
            default:
                throw EngineError.invalid("Usage: StudioNativeCLI menu-nav model.json | menu-patch source.html buttonID '[x,y,w,h]' | pcm-info file.wav | cd-plan album.cdproj | cd-export album.cdproj output-folder bin|wav|both | rle-encode|rle-decode input width height")
            }
        } catch {
            FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8)); exit(1)
        }
    }
}
