// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import Foundation
import AppKit
import Darwin

/// Opt-in benchmark instrumentation; no telemetry or persistent preference changes.
@MainActor enum LaunchMetrics {
    private static var recorded = false
    static func recordIfRequested() {
        let env = ProcessInfo.processInfo.environment
        guard !recorded, let path = env["OPENDISC_BENCHMARK_REPORT"] else { return }
        recorded = true
        DispatchQueue.main.async {
            var usage = rusage(); getrusage(RUSAGE_SELF, &usage)
            let windows = NSApp.windows.map { ["title": $0.title, "visible": $0.isVisible, "main": $0.isMainWindow] as [String: Any] }
            let report: [String: Any] = ["phase": "workspace appeared", "peak_rss_bytes": usage.ru_maxrss, "os": ProcessInfo.processInfo.operatingSystemVersionString, "windows": windows, "activation_policy": NSApp.activationPolicy().rawValue]
            do { try JSONSerialization.data(withJSONObject: report, options: [.sortedKeys]).write(to: URL(fileURLWithPath: path), options: .withoutOverwriting) }
            catch { FileHandle.standardError.write(Data("Launch metrics: \(error)\n".utf8)) }
            if env["OPENDISC_BENCHMARK_QUIT"] == "1" { NSApp.terminate(nil) }
        }
    }
}
#endif
