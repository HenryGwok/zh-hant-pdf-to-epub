// Nonpersistent offscreen WebKit preview; does not open or modify Apple Books.
import AppKit
import WebKit
let a=CommandLine.arguments
if a.count != 11 {fatalError("file selector png font width height theme root actions-json report-json")}
let file=URL(fileURLWithPath:a[1]);let selector=a[2];let output=a[3];let font=Double(a[4])!;let width=Double(a[5])!;let height=Double(a[6])!;let theme=a[7];let root=URL(fileURLWithPath:a[8]);let actions=try! String(contentsOfFile:a[9],encoding:.utf8);let report=a[10]
func quote(_ s:String)->String{String(data:try! JSONSerialization.data(withJSONObject:s,options:.fragmentsAllowed),encoding:.utf8)!}
let app=NSApplication.shared;app.setActivationPolicy(.prohibited)
let appearance=NSAppearance(named:theme=="dark" ? .darkAqua : .aqua)!
app.appearance=appearance
let window=NSWindow(contentRect:NSRect(x:0,y:0,width:width,height:height),styleMask:.borderless,backing:.buffered,defer:false);window.appearance=appearance
let cfg=WKWebViewConfiguration();cfg.websiteDataStore = .nonPersistent()
let web=WKWebView(frame:NSRect(x:0,y:0,width:width,height:height),configuration:cfg);web.appearance=appearance;window.contentView=web
class Renderer:NSObject,WKNavigationDelegate {
 func webView(_ w:WKWebView,didFinish navigation:WKNavigation!){
  let script="""
  (()=>{document.body.style.fontSize='\(font)px';document.documentElement.style.background='\(theme=="dark" ? "#202124" : "white")';document.body.style.color='\(theme=="dark" ? "#eee" : "#111")';
  const state=()=>Array.from(document.querySelectorAll('details')).map(n=>({id:n.id,open:n.open}));
  const result={before:state(),steps:[]};
  for(const selector of \(actions)){const n=document.querySelector(selector);if(!n)throw new Error('missing action '+selector);n.click();result.steps.push({selector,state:state()});}
  const el=document.querySelector(\(quote(selector)));if(!el)throw new Error('missing target');window.scrollTo(0,el.getBoundingClientRect().top+scrollY-30);
  result.after=state();result.target={tag:el.tagName,text:el.textContent.slice(0,300)};
  result.metrics={viewport:innerWidth,scrollWidth:document.documentElement.scrollWidth,darkMedia:matchMedia('(prefers-color-scheme:dark)').matches};
  result.headings=Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,.article-subtitle,.front-subtitle')).map(n=>({tag:n.tagName,id:n.id,class:n.className,font:parseFloat(getComputedStyle(n).fontSize),text:n.textContent.slice(0,100)}));
  result.part=Array.from(document.querySelectorAll('.part-page')).map(n=>({breakBefore:getComputedStyle(n).breakBefore,breakAfter:getComputedStyle(n).breakAfter}));
  result.summaryMarkers=Array.from(document.querySelectorAll('summary')).map(n=>({content:getComputedStyle(n,'::before').content,parent:n.parentElement.id}));
  return JSON.stringify(result);})()
  """
  w.evaluateJavaScript(script){value,error in
   if let error=error{fputs("JS \(error)\n",stderr);exit(2)}
   do{try (value as! String).write(toFile:report,atomically:true,encoding:.utf8)}catch{fatalError("report write")}
   DispatchQueue.main.asyncAfter(deadline:.now()+0.4){let c=WKSnapshotConfiguration();c.rect=w.bounds
    w.takeSnapshot(with:c){image,error in
     guard let image=image,let tiff=image.tiffRepresentation,let rep=NSBitmapImageRep(data:tiff),let png=rep.representation(using:.png,properties:[:]) else{fputs("snapshot failed \(String(describing:error))\n",stderr);exit(3)}
     do{try png.write(to:URL(fileURLWithPath:output));print(output);exit(0)}catch{fatalError("png write")}
    }
   }
  }
 }
 func webView(_ w:WKWebView,didFail navigation:WKNavigation!,withError error:Error){fputs("navigation \(error)\n",stderr);exit(4)}
}
let renderer=Renderer();web.navigationDelegate=renderer;web.loadFileURL(file,allowingReadAccessTo:root)
DispatchQueue.main.asyncAfter(deadline:.now()+20){fputs("preview timeout\n",stderr);exit(5)}
app.run()
