// Apple Vision OCR (macOS). Built and called by extract_ocr_pdf.py and extract_ocr_images.py.
// Usage: ocr_vision <image>... ; one JSON line per image: {"file", "obs": [[x, y, w, h, confidence, text]]},
// box in page fractions, origin top-left. An image that cannot be read gives "obs": [] and "error".
// Env: OCR_LANGS (comma list, default ru-RU,en-US), OCR_NOCORRECT=1 turns off language correction.
import Foundation
import Vision
import AppKit

let env = ProcessInfo.processInfo.environment
let langs = (env["OCR_LANGS"] ?? "ru-RU,en-US").split(separator: ",").map(String.init)
for path in CommandLine.arguments.dropFirst() {
    var obs: [[Any]] = []
    var out: [String: Any] = ["file": path]
    if let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        let req = VNRecognizeTextRequest()
        req.recognitionLevel = .accurate
        req.recognitionLanguages = langs
        req.usesLanguageCorrection = env["OCR_NOCORRECT"] == nil
        do {
            try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
        } catch {
            out["error"] = "\(error)"
        }
        for o in req.results ?? [] {
            guard let c = o.topCandidates(1).first else { continue }
            let b = o.boundingBox
            obs.append([b.minX, 1 - b.maxY, b.width, b.height, c.confidence, c.string])
        }
    } else {
        out["error"] = "cannot read image"
    }
    out["obs"] = obs
    let d = try! JSONSerialization.data(withJSONObject: out)
    print(String(data: d, encoding: .utf8)!)
    fflush(stdout)
}
