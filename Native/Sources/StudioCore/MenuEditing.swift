// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public enum MenuSourcePatch {
    public static func applying(to source: String, buttonID: String, box: [Int]) throws -> String {
        guard buttonID.range(of: "^[A-Za-z0-9_-]{1,64}$", options: .regularExpression) != nil,
              box.count == 4, box[0] >= 0, box[1] >= 0, box[2] >= 8, box[3] >= 8,
              box[2] <= 1920, box[3] <= 1080, box[0] <= 1920 - box[2], box[1] <= 1080 - box[3] else {
            throw EngineError.invalid("Use an ASCII button ID and integer bounds within the 1920 × 1080 canvas.")
        }
        let begin = "<!-- OpenDisc geometry \(buttonID) -->", end = "<!-- /OpenDisc geometry \(buttonID) -->"
        let patch = """
        \(begin)
        <style>
        [id="\(buttonID)"], [id="\(buttonID)"]:focus, [id="\(buttonID)"]:active {
          position: absolute !important;
          left: \(box[0])px !important; top: \(box[1])px !important;
          width: \(box[2])px !important; height: \(box[3])px !important;
        }
        </style>
        \(end)
        """
        if let a = source.range(of: begin), let b = source.range(of: end, range: a.upperBound..<source.endIndex) {
            var result = source; result.replaceSubrange(a.lowerBound..<b.upperBound, with: patch); return result
        }
        guard !source.contains(begin), !source.contains(end) else { throw EngineError.invalid("Incomplete geometry block; repair it in the source editor first.") }
        return source + "\n" + patch + "\n"
    }
}

/// Same spatial algorithm as S MenuLayoutEngine.link_spatial; explicit links win.
public enum NativeMenuNavigation {
    public static func links(for buttons: [CompiledMenuModel.Page.Button]) -> [String: [String: String]] {
        guard buttons.allSatisfy({ $0.box.count == 4 }) else { return [:] }
        func center(_ b: CompiledMenuModel.Page.Button) -> [Double] { [Double(b.box[0]) + Double(b.box[2])/2, Double(b.box[1]) + Double(b.box[3])/2] }
        var output: [String: [String: String]] = [:]
        for (index, button) in buttons.enumerated() {
            var links: [String: String] = [:]
            let here = center(button)
            let others = buttons.indices.filter { $0 != index }
            for (direction, axis, sign) in [("up", 1, -1.0), ("down", 1, 1.0), ("left", 0, -1.0), ("right", 0, 1.0)] {
                func primary(_ i: Int) -> Double { (center(buttons[i])[axis] - here[axis]) * sign }
                func lateral(_ i: Int) -> Double { abs(center(buttons[i])[1-axis] - here[1-axis]) }
                let size = Double(button.box[axis + 2])
                let ahead = others.filter { primary($0) > size/2 }
                let cone = ahead.filter { lateral($0) <= primary($0) }
                let behind = others.filter { primary($0) < -size/2 }
                let candidates = !cone.isEmpty ? cone : !ahead.isEmpty ? ahead : behind
                let far = behind.map(primary).min() ?? 0
                func score(_ i: Int) -> Double { primary(i) + 2*lateral(i) - (ahead.isEmpty ? far : 0) }
                let target = candidates.min { a, b in score(a) == score(b) ? a < b : score(a) < score(b) } ?? index
                links[direction] = button.nav[direction].flatMap { id in buttons.contains(where: { $0.id == id }) ? id : nil } ?? buttons[target].id
            }
            output[button.id] = links
        }
        return output
    }
}
