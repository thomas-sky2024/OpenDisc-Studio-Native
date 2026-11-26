// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public enum RuntimeDiscovery {
    /// Explicit settings win. Otherwise walk from the executable to locate a checkout.
    public static func configuration(environment: [String: String], savedRoot: String? = nil,
                                     savedPython: String? = nil, executable: URL,
                                     resources: URL? = nil, workingDirectory: URL,
                                     home: URL = FileManager.default.homeDirectoryForCurrentUser) -> EngineConfiguration {
        let fm = FileManager.default
        var candidates = resources.map { [$0.appendingPathComponent("Backend")] } ?? []
        candidates.append(workingDirectory)
        var parent = executable.deletingLastPathComponent()
        for _ in 0..<8 { candidates.append(parent); parent.deleteLastPathComponent() }
        let base = home.appendingPathComponent("Downloads/Bluray-burn")
        candidates += [base.appendingPathComponent("OpenDisc-Studio-Native"), base.appendingPathComponent("OpenDisc-Studio-Native-N2")]
        let discovered = candidates.first { fm.fileExists(atPath: $0.appendingPathComponent("tools/native_bridge.py").path) }
        let root = (environment["OPENDISC_BACKEND"] ?? savedRoot).map { URL(fileURLWithPath: $0) }
            ?? discovered ?? candidates[0]
        let interpreters = [root.appendingPathComponent(".venv/bin/python"),
                            base.appendingPathComponent("OpenDisc-Studio-M1A/.venv/bin/python"),
                            URL(fileURLWithPath: "/opt/homebrew/bin/python3"), URL(fileURLWithPath: "/usr/bin/python3")]
        let python = (environment["OPENDISC_PYTHON"] ?? savedPython).map { URL(fileURLWithPath: $0) }
            ?? interpreters.first { fm.isExecutableFile(atPath: $0.path) } ?? interpreters[0]
        return EngineConfiguration(root: root.standardizedFileURL, python: python.standardizedFileURL)
    }
}
