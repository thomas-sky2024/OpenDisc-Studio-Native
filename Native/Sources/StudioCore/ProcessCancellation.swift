// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
#if os(macOS)
import Darwin
#else
import Glibc
#endif

/// Synchronizes Swift task cancellation with Process startup; never signals the app's group.
final class ProcessCancellation: @unchecked Sendable {
    private let lock = NSLock()
    private var cancelled = false
    private var signalled = false
    private var process: Process?
    private var readiness: URL?
    func install(_ process: Process, readiness: URL?) {
        lock.lock(); self.process = process; self.readiness = readiness; lock.unlock()
    }
    func check() throws {
        lock.lock(); let value = cancelled; lock.unlock()
        if value { throw CancellationError() }
    }
    func started() { lock.lock(); let value = cancelled; lock.unlock(); if value { signal() } }
    func cancel() { lock.lock(); cancelled = true; lock.unlock(); signal() }
    private func signal() {
        lock.lock()
        guard !signalled, let process, process.isRunning else { lock.unlock(); return }
        signalled = true; let readiness = self.readiness; lock.unlock()
        DispatchQueue.global(qos: .userInitiated).async {
            let pid = process.processIdentifier
            // Wait briefly for the isolated wrapper to publish its own PGID.
            var group = false
            for _ in 0..<50 {
                if let readiness, (try? String(contentsOf: readiness, encoding: .utf8)) == String(pid) { group = true; break }
                if !process.isRunning { return }; if readiness == nil { break }
                Thread.sleep(forTimeInterval: 0.02)
            }
            guard process.isRunning else { return }
            if group { _ = kill(-pid, SIGTERM) } else { process.terminate() }
            // Best-effort forced cleanup for children that ignore graceful TERM.
            let isolatedGroup = group
            DispatchQueue.global().asyncAfter(deadline: .now()+3) {
                if isolatedGroup { _ = kill(-pid, SIGKILL) }
                else if process.isRunning { _ = kill(pid, SIGKILL) }
            }
        }
    }
}
