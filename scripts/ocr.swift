import Foundation
import Vision
import ImageIO
import Darwin
func fail(_ text:String)->Never { fputs(text+"\n",stderr);exit(2) }
let args=CommandLine.arguments
if args.count < 5 {fail("usage: ocr image output.json zh-Hant en-US [other-language...]")}
let languages=Array(args.dropFirst(3))
if languages.first != "zh-Hant" || !languages.contains("en-US") {fail("OCR requires explicitly configured zh-Hant plus en-US")}
do {
 let request=VNRecognizeTextRequest()
 request.recognitionLevel = .accurate
 let supported=try request.supportedRecognitionLanguages()
 if languages.contains(where:{!supported.contains($0)}) {fail("OCR language is not supported by this engine")}
 request.recognitionLanguages=languages
 request.usesLanguageCorrection=false
 let handler=VNImageRequestHandler(url:URL(fileURLWithPath:args[1]),options:[:])
 try handler.perform([request])
 let lines=(request.results ?? []).enumerated().compactMap { index,item -> [String:Any]? in
  guard let candidate=item.topCandidates(1).first else{return nil}
  let b=item.boundingBox
  return ["observation_index":index,"text":candidate.string,"confidence":candidate.confidence,"bbox_normalized_bottom_left":[b.minX,b.minY,b.maxX,b.maxY]]
 }
 let result:[String:Any]=["engine":"Apple Vision VNRecognizeTextRequest","revision":request.revision,"languages":request.recognitionLanguages,"language_correction":false,"recognition_level":"accurate","image":args[1],"lines":lines]
 let data=try JSONSerialization.data(withJSONObject:result,options:[.prettyPrinted,.sortedKeys,.withoutEscapingSlashes])
 try data.write(to:URL(fileURLWithPath:args[2]),options:.atomic)
} catch {
 let error=error as NSError
 fail("Apple Vision OCR failed: \(error.domain) code \(error.code). \(error.localizedDescription) Check the image and execution environment; restricted sandbox execution may prevent Vision initialization. No source verification was performed.")
}
