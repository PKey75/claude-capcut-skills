import Vision
import AppKit
// usage: ocrfind <png> "<text>"  -> prints center x y in IMAGE pixels of the best match (or nothing)
let a = CommandLine.arguments
guard let img = NSImage(contentsOf: URL(fileURLWithPath: a[1])), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }
let want = a[2].lowercased()
let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false
try VNImageRequestHandler(cgImage: cg).perform([req])
let W = Double(cg.width), H = Double(cg.height)
for r in req.results ?? [] {
  guard let c = r.topCandidates(1).first else { continue }
  if c.string.lowercased() == want || c.string.lowercased().hasPrefix(want) {
    let b = r.boundingBox
    print(Int((b.midX) * W), Int((1 - b.midY) * H), c.string); exit(0)
  }
}
