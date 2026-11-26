// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// HDMV/PGS indexed graphics codec, ported from S modules/igs/rle.py.
/// Valid streams match S byte for byte. Malformed/trailing data is rejected strictly.
public enum GraphicsRLE {
    private static func geometry(_ width: Int, _ height: Int) throws -> Int {
        guard (1...65535).contains(width), (1...65535).contains(height), width <= 64*1024*1024/height else {
            throw EngineError.invalid("Invalid indexed graphics dimensions")
        }
        return width*height
    }
    public static func encode(_ pixels: Data, width: Int, height: Int) throws -> Data {
        guard try geometry(width, height) == pixels.count else { throw EngineError.invalid("Indexed pixel count does not match dimensions") }
        var output = Data()
        for y in 0..<height {
            try Task.checkCancellation()
            var i = y*width; let end = i+width
            while i < end {
                let color = pixels[pixels.startIndex+i]; var length = 1
                while i+length < end && pixels[pixels.startIndex+i+length] == color && length < 16383 { length += 1 }
                if color != 0 && length == 1 { output.append(color) }
                else {
                    output.append(0)
                    let colored: UInt8 = color == 0 ? 0 : 0x80
                    if length <= 63 { output.append(colored | UInt8(length)) }
                    else { output.append(colored | 0x40 | UInt8(length >> 8)); output.append(UInt8(length & 255)) }
                    if color != 0 { output.append(color) }
                }
                i += length
            }
            output.append(contentsOf: [0, 0])
        }
        return output
    }
    public static func decode(_ encoded: Data, width: Int, height: Int) throws -> Data {
        let count = try geometry(width, height)
        var output = Data(); output.reserveCapacity(count); var i = 0
        func read() throws -> UInt8 {
            guard i < encoded.count else { throw EngineError.invalid("Truncated graphics RLE") }
            defer { i += 1 }; return encoded[encoded.startIndex+i]
        }
        for _ in 0..<height {
            try Task.checkCancellation(); var line = 0
            while true {
                let first = try read()
                if first != 0 {
                    guard line < width else { throw EngineError.invalid("Graphics RLE exceeds scanline") }
                    output.append(first); line += 1; continue
                }
                let control = try read()
                if control == 0 { break }
                var length = Int(control & 0x3f)
                if control & 0x40 != 0 { length = length << 8 | Int(try read()) }
                let color: UInt8 = control & 0x80 != 0 ? try read() : 0
                guard length > 0, length <= width-line else { throw EngineError.invalid("Invalid graphics RLE run length") }
                output.append(contentsOf: repeatElement(color, count: length)); line += length
            }
            guard line == width else { throw EngineError.invalid("Graphics RLE scanline width mismatch") }
        }
        guard i == encoded.count else { throw EngineError.invalid("Trailing graphics RLE bytes") }
        return output
    }
}
