// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import Foundation
import AVFoundation
import Combine

@MainActor public final class SourcePlayback: ObservableObject {
    @Published public private(set) var player: AVPlayer?
    @Published public private(set) var message = "Choose a source preview file."
    @Published public private(set) var duration = 0.0
    private var generation = UUID()
    private var observation: NSKeyValueObservation?
    public init() {}
    @discardableResult public func load(_ url: URL) async -> Bool {
        stop(); let token = generation
        message = "Checking \(url.lastPathComponent)…"
        do {
            guard url.isFileURL, FileManager.default.isReadableFile(atPath: url.path) else { throw EngineError.invalid("Choose a readable local preview file.") }
            let asset = AVURLAsset(url: url)
            guard try await asset.load(.isPlayable) else { throw EngineError.invalid("AVFoundation cannot play this source. Choose a compatible preview container; the disc master is unchanged.") }
            let time = try await asset.load(.duration)
            try Task.checkCancellation()
            guard generation == token else { return false }
            guard time.seconds.isFinite, time.seconds > 0 else { throw EngineError.invalid("Preview duration is unavailable.") }
            let item = AVPlayerItem(asset: asset)
            observation = item.observe(\.status, options: [.new]) { [weak self] item, _ in
                let failure = item.status == .failed ? item.error?.localizedDescription ?? "Unsupported source" : nil
                if let failure { Task { @MainActor [weak self] in
                    guard self?.generation == token else { return }
                    self?.message = "Preview failed: \(failure). Choose a compatible preview file."
                } }
            }
            duration = time.seconds; player = AVPlayer(playerItem: item)
            message = url.lastPathComponent
            return true
        } catch {
            guard generation == token else { return false }
            message = error.localizedDescription; return false
        }
    }
    @discardableResult public func seek(seconds: Double) async -> Bool {
        guard let player, seconds.isFinite else { return false }
        return await player.seek(to: CMTime(seconds: min(max(seconds, 0), duration), preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero)
    }
    public func stop() {
        generation = UUID(); observation = nil; player?.pause(); player?.replaceCurrentItem(with: nil); player = nil; duration = 0
    }
}
#endif
