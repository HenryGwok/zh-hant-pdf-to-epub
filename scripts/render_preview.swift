// Offscreen WebKit rendering of this project's XHTML only. Not an Apple Books test.
import AppKit
import WebKit
let args=CommandLine.arguments
if args.count != 9 { fatalError("file selector output font width height theme root") }
let file=URL(fileURLWithPath:args[1]);let selector=args[2];let output=args[3];let font=Double(args[4])!;let width=Double(args[5])!;let height=Double(args[6])!;let theme=args[7];let root=URL(fileURLWithPath:args[8])
let app=NSApplication.shared;app.setActivationPolicy(.prohibited)
let window=NSWindow(contentRect:NSRect(x:0,y:0,width:width,height:height),styleMask:.borderless,backing:.buffered,defer:false)
let browserConfig=WKWebViewConfiguration();browserConfig.websiteDataStore = .nonPersistent()
let web=WKWebView(frame:NSRect(x:0,y:0,width:width,height:height),configuration:browserConfig);window.contentView=web
class Renderer:NSObject,WKNavigationDelegate {
 func webView(_ webView:WKWebView,didFinish navigation:WKNavigation!) {
  let quoted=String(data:try! JSONSerialization.data(withJSONObject:selector,options:.fragmentsAllowed),encoding:.utf8)!
  let colors=theme=="dark" ? "document.documentElement.style.background='#202124';document.body.style.color='#eeeeee';document.body.style.background='#202124';" : "document.documentElement.style.background='white';document.body.style.color='#111111';"
  let script="document.body.style.fontSize='\(font)px';"+colors+"let el=document.querySelector(\(quoted)); if(el){let prev=el.previousElementSibling; window.scrollTo(0,(prev||el).getBoundingClientRect().top+window.scrollY-30);}"
  webView.evaluateJavaScript(script){_,error in
   if let error=error{fputs("JS: \(error)\n",stderr);exit(2)}
   DispatchQueue.main.asyncAfter(deadline:.now()+0.4){
    let config=WKSnapshotConfiguration();config.rect=webView.bounds
    webView.takeSnapshot(with:config){image,error in
     guard let image=image,let tiff=image.tiffRepresentation,let rep=NSBitmapImageRep(data:tiff),let png=rep.representation(using:.png,properties:[:]) else{fputs("snapshot failed \(String(describing:error))\n",stderr);exit(3)}
     do{try png.write(to:URL(fileURLWithPath:output));print(output);exit(0)}catch{fputs("write failed \(error)\n",stderr);exit(4)}
    }
   }
  }
 }
 func webView(_ webView:WKWebView,didFail navigation:WKNavigation!,withError error:Error){fputs("navigation failed \(error)\n",stderr);exit(5)}
}
let renderer=Renderer();web.navigationDelegate=renderer;web.loadFileURL(file,allowingReadAccessTo:root)
DispatchQueue.main.asyncAfter(deadline:.now()+20){fputs("render timeout\n",stderr);exit(6)}
app.run()
