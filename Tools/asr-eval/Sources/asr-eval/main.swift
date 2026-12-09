import Foundation
import WhisperKit

// Usage: asr-eval <modelFolder> <manifest.jsonl> <out.jsonl>
// Decoding mirrors FCPCaptionCore.WhisperKitEngine defaults: language ko, 5 temperature
// fallbacks, word timestamps, 16 workers, encoder+decoder on the Neural Engine.
let args = CommandLine.arguments
guard args.count == 4 else { fatalError("usage: asr-eval <modelFolder> <manifest.jsonl> <out.jsonl>") }
let modelFolder = args[1], manifestPath = args[2], outPath = args[3]

struct Item: Decodable { let id: String; let path: String; let ref: String }
struct Row: Encodable { let id: String; let ref: String; let hyp: String; let seconds: Double; let words: Int }

let items = try String(contentsOfFile: manifestPath, encoding: .utf8)
    .split(separator: "\n").map { try JSONDecoder().decode(Item.self, from: Data($0.utf8)) }

var done = Set<String>()
if let existing = try? String(contentsOfFile: outPath, encoding: .utf8) {
    for line in existing.split(separator: "\n") {
        if let obj = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any], let id = obj["id"] as? String { done.insert(id) }
    }
}
if !FileManager.default.fileExists(atPath: outPath) { FileManager.default.createFile(atPath: outPath, contents: nil) }
let out = try FileHandle(forWritingTo: URL(fileURLWithPath: outPath))
try out.seekToEnd()

let loadStart = Date()
let config = WhisperKitConfig(
    modelFolder: modelFolder,
    computeOptions: ModelComputeOptions(audioEncoderCompute: .cpuAndNeuralEngine, textDecoderCompute: .cpuAndNeuralEngine),
    verbose: false, logLevel: .error, prewarm: false, load: true, download: false
)
let pipe = try await WhisperKit(config)
FileHandle.standardError.write("loaded in \(String(format: "%.1f", Date().timeIntervalSince(loadStart)))s\n".data(using: .utf8)!)

let options = DecodingOptions(
    verbose: false, task: .transcribe, language: "ko", temperatureFallbackCount: 5,
    detectLanguage: false, skipSpecialTokens: true, wordTimestamps: true, concurrentWorkerCount: 16
)
var n = 0
for item in items where !done.contains(item.id) {
    let t0 = Date()
    let results = try await pipe.transcribe(audioPath: item.path, decodeOptions: options)
    let secs = Date().timeIntervalSince(t0)
    let segs = results.flatMap(\.segments)
    let hyp = segs.map { $0.text.trimmingCharacters(in: .whitespacesAndNewlines) }.joined(separator: " ")
    let words = segs.reduce(0) { $0 + ($1.words?.count ?? 0) }
    var data = try JSONEncoder().encode(Row(id: item.id, ref: item.ref, hyp: hyp, seconds: secs, words: words))
    data.append(0x0A)
    try out.write(contentsOf: data)
    n += 1
    if n % 25 == 0 { FileHandle.standardError.write("\(n) done\n".data(using: .utf8)!) }
}
try out.close()
FileHandle.standardError.write("finished \(n)\n".data(using: .utf8)!)
