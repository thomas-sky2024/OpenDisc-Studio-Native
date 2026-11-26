// swift-tools-version: 5.9
import PackageDescription
let package = Package(name: "OpenDiscNative", platforms: [.macOS(.v14)], products: [.executable(name: "OpenDiscNative", targets: ["OpenDiscNative"])], targets: [.target(name: "StudioCore"), .executableTarget(name: "OpenDiscNative", dependencies: ["StudioCore"]), .testTarget(name: "StudioCoreTests", dependencies: ["StudioCore"])])
