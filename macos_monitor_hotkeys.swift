// Background agent that binds Cmd+Shift+0 to `macos_monitors.zsh --toggle`,
// switching between the LG and the Samsung with only one of them on. It turns
// every display back on when it starts and stops, so a display left off doesn't
// carry over a logout, restart or shutdown.
//
// Carbon hotkeys don't need Accessibility permission. Build and install it as a
// LaunchAgent with macos_monitor_hotkeys.zsh.

import AppKit
import Carbon.HIToolbox

setvbuf(stdout, nil, _IOLBF, 0)

guard CommandLine.arguments.count == 2 else {
  print("Usage: \(CommandLine.arguments[0]) /path/to/macos_monitors.zsh")
  exit(2)
}
let switchScript = CommandLine.arguments[1]
var running: Process?

@discardableResult
func runSwitchScript(_ option: String) -> Process? {
  // Ignore repeated presses while a switch is still in progress.
  if let process = running, process.isRunning {
    return nil
  }
  let process = Process()
  process.executableURL = URL(fileURLWithPath: "/bin/zsh")
  process.arguments = [switchScript, option]
  do {
    try process.run()
    running = process
    return process
  } catch {
    print("Failed to run \(switchScript): \(error)")
    return nil
  }
}

// This process registers a single hotkey, so every press is the toggle.
let onHotKey: EventHandlerUPP = { _, _, _ in
  runSwitchScript("--toggle")
  return noErr
}

var pressed = EventTypeSpec(
  eventClass: OSType(kEventClassKeyboard),
  eventKind: UInt32(kEventHotKeyPressed))
InstallEventHandler(GetApplicationEventTarget(), onHotKey, 1, &pressed, nil, nil)

var hotKey: EventHotKeyRef?
let status = RegisterEventHotKey(
  UInt32(kVK_ANSI_0), UInt32(cmdKey | shiftKey),
  EventHotKeyID(signature: 0x6D6E_7472, id: 0),  // 'mntr'
  GetApplicationEventTarget(), 0, &hotKey)
if status != noErr {
  print("Failed to register Cmd+Shift+0: \(status)")
  exit(1)
}
print("Cmd+Shift+0 registered for \(switchScript)")

// launchd sends SIGTERM at logout, restart and shutdown. Let a switch in
// progress finish, then turn every display back on before exiting.
signal(SIGTERM, SIG_IGN)
let onTerminate = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main)
onTerminate.setEventHandler {
  running?.waitUntilExit()
  runSwitchScript("--restore")?.waitUntilExit()
  exit(0)
}
onTerminate.resume()

// Also turn them on at login, in case the Mac stopped without the above.
runSwitchScript("--restore")

// Run without a Dock icon or menu bar.
NSApplication.shared.setActivationPolicy(.prohibited)
NSApplication.shared.run()
