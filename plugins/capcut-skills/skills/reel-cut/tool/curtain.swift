import AppKit
// curtain <png>: shows a frozen screenshot over the whole screen (above everything, clicks pass through)
// until the process is killed. Used to hide CapCut's Home screen during a reload.
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let img = NSImage(contentsOfFile: CommandLine.arguments[1])!
let f = NSScreen.main!.frame
let w = NSWindow(contentRect: f, styleMask: .borderless, backing: .buffered, defer: false)
w.level = .screenSaver
w.ignoresMouseEvents = true
w.isOpaque = true
w.hasShadow = false
w.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle]
let v = NSImageView(frame: NSRect(origin: .zero, size: f.size))
v.image = img; v.imageScaling = .scaleAxesIndependently
w.contentView = v
w.orderFrontRegardless()
FileManager.default.createFile(atPath: "/tmp/capcut_curtain_up", contents: nil)
app.run()
