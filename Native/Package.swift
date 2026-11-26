// swift-tools-version: 5.9
import PackageDescription
let package = Package(
    name: "OpenDiscNative", platforms: [.macOS(.v14)],
    products: [.executable(name: "OpenDiscNative", targets: ["OpenDiscNative"]),
               .executable(name: "StudioNativeCLI", targets: ["StudioNativeCLI"])],
    targets: [.target(name: "StudioCore"),
              .executableTarget(name: "OpenDiscNative", dependencies: ["StudioCore"]),
              .executableTarget(name: "StudioNativeCLI", dependencies: ["StudioCore"]),
              .testTarget(name: "StudioCoreTests", dependencies: ["StudioCore"]),
              .testTarget(name: "StudioAppTests", dependencies: ["OpenDiscNative"])])
