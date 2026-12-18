import Vision
import AppKit
// ocrboxes <png> -> one line per text: x y w h text   (image pixels, origin top-left)
guard let img = NSImage(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }
let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false
try VNImageRequestHandler(cgImage: cg).perform([req])
let W = Double(cg.width), H = Double(cg.height)
for r in req.results ?? [] {
  guard let c = r.topCandidates(1).first else { continue }
  let b = r.boundingBox
  print(Int(b.minX * W), Int((1 - b.maxY) * H), Int(b.width * W), Int(b.height * H), c.string)
}
