// swift-tools-version:6.0
import PackageDescription
let package = Package(
    name: "asr-eval",
    platforms: [.macOS(.v15)],
    dependencies: [
        // Same revision FCPCaptionCore resolves (WhisperKit 1.1.0).
        .package(url: "https://github.com/argmaxinc/WhisperKit.git", revision: "1e2a163736dfa5a198e637ae44c114e1c6d5cc2d")
    ],
    targets: [
        .executableTarget(name: "asr-eval", dependencies: [.product(name: "WhisperKit", package: "WhisperKit")])
    ],
    swiftLanguageModes: [.v5]
)
