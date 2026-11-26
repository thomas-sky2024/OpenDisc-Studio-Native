// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public struct PCMOverview: Sendable, Codable {
    public let frames: Int
    public let left: [Double]
    public let right: [Double]
    public var seconds: Double { Double(frames) / 44100 }
    public var sectorAligned: Bool { frames % 588 == 0 }
}
public struct PCMFile: Sendable {
    public let url: URL
    public let offset: UInt64
    public let frames: Int
    let signature: [String]
    static func signature(_ url: URL) throws -> [String] {
        let a = try FileManager.default.attributesOfItem(atPath: url.path)
        return [String(describing: a[.systemNumber]), String(describing: a[.systemFileNumber]),
                String(describing: a[.size]), String((a[.modificationDate] as? Date)?.timeIntervalSince1970.bitPattern ?? 0),
                String((a[.creationDate] as? Date)?.timeIntervalSince1970.bitPattern ?? 0)]
    }
    public func checkUnchanged() throws {
        guard try Self.signature(url) == signature else { throw EngineError.invalid("Source WAV changed during processing: \(url.lastPathComponent)") }
    }
}
/// Read-only, streaming RIFF PCM waveform. Authoritative CD validation/export remains S.
public enum NativePCM {
    public static func inspect(_ source: URL) throws -> PCMFile {
        let url = source.resolvingSymlinksInPath()
        let signature = try PCMFile.signature(url)
        let h = try FileHandle(forReadingFrom: url); defer { try? h.close() }
        let length = try h.seekToEnd(); try h.seek(toOffset: 0)
        func read(_ n: Int) throws -> Data { let d = try h.read(upToCount: n) ?? Data(); guard d.count == n else { throw EngineError.invalid("Truncated WAV") }; return d }
        func u(_ d: Data, _ i: Int, _ n: Int) -> UInt64 { (0..<n).reduce(0) { $0 | (UInt64(d[i+$1]) << (8*$1)) } }
        func label(_ d: Data, _ i: Int) -> String { String(decoding: d[i..<i+4],as:UTF8.self) }
        let head = try read(12)
        guard label(head,0)=="RIFF", label(head,8)=="WAVE", u(head,4,4)+8==length else { throw EngineError.invalid("Expected RIFF/WAVE PCM") }
        var fmt = false; var payload: (UInt64,UInt64)?
        while try h.offset() < length {
            let chunk = try read(8); let size=u(chunk,4,4); let pos=try h.offset(); let next=pos+size+(size%2)
            guard next<=length else { throw EngineError.invalid("Truncated WAV chunk") }
            switch label(chunk,0) {
            case "fmt ":
                guard !fmt, size>=16, size<=65536 else { throw EngineError.invalid("Invalid WAV format chunk") }
                let f=try read(Int(size)); let tag=u(f,0,2)
                guard u(f,2,2)==2, u(f,4,4)==44100, u(f,8,4)==176400, u(f,12,2)==4, u(f,14,2)==16 else { throw EngineError.invalid("Expected stereo PCM 16-bit / 44.1 kHz") }
                if tag==65534 {
                    let guid:[UInt8]=[1,0,0,0,0,0,16,0,128,0,0,170,0,56,155,113]
                    guard size>=40,u(f,16,2)>=22,18+u(f,16,2)<=size,u(f,18,2)==16,[0,3].contains(u(f,20,4)),Array(f[24..<40])==guid else {throw EngineError.invalid("Unsupported extensible PCM")}
                } else if tag != 1 { throw EngineError.invalid("Compressed WAV is not CD PCM") }
                fmt=true
            case "data":
                guard payload==nil,size>0,size%4==0 else { throw EngineError.invalid("Invalid PCM data chunk") }; payload=(pos,size)
            default: break
            }
            try h.seek(toOffset:next)
        }
        guard fmt, let (offset,size)=payload else { throw EngineError.invalid("Missing PCM data") }
        let info = PCMFile(url: url, offset: offset, frames: Int(size/4), signature: signature)
        try info.checkUnchanged(); return info
    }
    public static func analyze(_ url: URL, bins: Int = 512) throws -> PCMOverview {
        guard (1...4096).contains(bins) else { throw EngineError.invalid("Invalid waveform resolution") }
        let info = try inspect(url)
        let h = try FileHandle(forReadingFrom: info.url); defer { try? h.close() }
        func read(_ n: Int) throws -> Data { let d = try h.read(upToCount: n) ?? Data(); guard d.count == n else { throw EngineError.invalid("Truncated WAV") }; return d }
        let frames=info.frames, count=min(bins,frames)
        var l=Array(repeating:0.0,count:count),r=l; var done=0
        try h.seek(toOffset:info.offset)
        while done<frames {
            try Task.checkCancellation()
            let n=min(16384,frames-done); let data=try read(n*4)
            data.withUnsafeBytes { (bytes: UnsafeRawBufferPointer) in
                for i in 0..<n {
                    let at=i*4, bin=(done+i)*count/frames
                    let a=Int16(bitPattern:UInt16(bytes[at]) | UInt16(bytes[at+1])<<8)
                    let b=Int16(bitPattern:UInt16(bytes[at+2]) | UInt16(bytes[at+3])<<8)
                    l[bin]=max(l[bin],abs(Double(a))/32768);r[bin]=max(r[bin],abs(Double(b))/32768)
                }
            };done+=n
        }
        try info.checkUnchanged()
        return PCMOverview(frames:frames,left:l,right:r)
    }
}
