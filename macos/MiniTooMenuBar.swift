import AppKit
import Foundation

private func resolveProjectDir() -> String {
    if let envDir = ProcessInfo.processInfo.environment["MINITOO_HUB_DIR"], !envDir.isEmpty {
        return envDir
    }
    if let plistDir = Bundle.main.object(forInfoDictionaryKey: "MiniTooHubProjectDir") as? String, !plistDir.isEmpty {
        return plistDir
    }
    // Fallback when running from <repo>/build/MiniToo Hub.app
    return Bundle.main.bundleURL
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .path
}

private let projectDir = resolveProjectDir()
private let pythonBin = "\(projectDir)/.venv/bin/python"
private let serverBaseURL = "http://127.0.0.1:8765"

@MainActor
final class MiniTooMenuBarDelegate: NSObject, NSApplicationDelegate {
    private var statusItem: NSStatusItem!
    private var serverStatusMenuItem: NSMenuItem!
    private var ownedProcess: Process?
    private var healthTimer: Timer?
    private var serverHealthy = false
    private var btConnected = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        updateStatusTitle()
        statusItem.menu = buildMenu()

        ensureServerRunning()
        pollHealth()

        healthTimer = Timer.scheduledTimer(withTimeInterval: 3.0, repeats: true) { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.pollHealth()
            }
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        healthTimer?.invalidate()
        stopOwnedServer()
    }

    // MARK: - Menu Construction

    private func buildMenu() -> NSMenu {
        let menu = NSMenu()
        menu.autoenablesItems = false

        serverStatusMenuItem = NSMenuItem(title: "服务检查中…", action: nil, keyEquivalent: "")
        serverStatusMenuItem.isEnabled = false
        menu.addItem(serverStatusMenuItem)

        let openItem = makeItem("打开 Web 控制台 (127.0.0.1:8765)", action: #selector(openDashboardWeb))
        menu.addItem(openItem)

        menu.addItem(.separator())

        // Submenu: Dashboard
        let dashMenu = NSMenu()
        dashMenu.addItem(makeItem("启动 (自动)", action: #selector(startDashboardAuto)))
        dashMenu.addItem(makeItem("启动 (系统总览)", action: #selector(startDashboardOverview)))
        dashMenu.addItem(makeItem("启动 (大字时钟)", action: #selector(startDashboardClock)))
        dashMenu.addItem(makeItem("启动 (音乐封面)", action: #selector(startDashboardNowPlaying)))
        dashMenu.addItem(.separator())
        dashMenu.addItem(makeItem("推送一帧快照", action: #selector(pushDashboardSnapshot)))
        dashMenu.addItem(makeItem("停止仪表盘", action: #selector(stopDashboard)))
        let dashRoot = NSMenuItem(title: "桌面副屏仪表盘", action: nil, keyEquivalent: "")
        dashRoot.submenu = dashMenu
        menu.addItem(dashRoot)

        // Submenu: AI Companion
        let aiMenu = NSMenu()
        aiMenu.addItem(makeItem("待机 (idle)", action: #selector(setAgentIdle)))
        aiMenu.addItem(makeItem("思考中 (thinking)", action: #selector(setAgentThinking)))
        aiMenu.addItem(makeItem("写代码中 (coding)", action: #selector(setAgentCoding)))
        aiMenu.addItem(makeItem("运行中 (running)", action: #selector(setAgentRunning)))
        aiMenu.addItem(makeItem("等待确认 (waiting)", action: #selector(setAgentWaiting)))
        aiMenu.addItem(makeItem("完成提醒 (success)", action: #selector(setAgentSuccess)))
        aiMenu.addItem(makeItem("报错提醒 (error)", action: #selector(setAgentError)))
        let aiRoot = NSMenuItem(title: "AI 助手状态", action: nil, keyEquivalent: "")
        aiRoot.submenu = aiMenu
        menu.addItem(aiRoot)

        // Submenu: Quick Control
        let ctrlMenu = NSMenu()
        ctrlMenu.addItem(makeItem("亮屏", action: #selector(screenOn)))
        ctrlMenu.addItem(makeItem("息屏", action: #selector(screenOff)))
        ctrlMenu.addItem(.separator())
        ctrlMenu.addItem(makeItem("亮度 25%", action: #selector(brightness25)))
        ctrlMenu.addItem(makeItem("亮度 50%", action: #selector(brightness50)))
        ctrlMenu.addItem(makeItem("亮度 75%", action: #selector(brightness75)))
        ctrlMenu.addItem(makeItem("亮度 100%", action: #selector(brightness100)))
        ctrlMenu.addItem(.separator())
        ctrlMenu.addItem(makeItem("同步系统时间", action: #selector(syncTime)))
        ctrlMenu.addItem(makeItem("连接蓝牙", action: #selector(connectBluetooth)))
        ctrlMenu.addItem(makeItem("断开蓝牙", action: #selector(disconnectBluetooth)))
        let ctrlRoot = NSMenuItem(title: "快捷控制", action: nil, keyEquivalent: "")
        ctrlRoot.submenu = ctrlMenu
        menu.addItem(ctrlRoot)

        menu.addItem(.separator())
        menu.addItem(makeItem("重启后台服务", action: #selector(restartServer)))
        menu.addItem(makeItem("退出 MiniToo Hub", action: #selector(quitApp), key: "q"))

        return menu
    }

    private func makeItem(_ title: String, action: Selector, key: String = "") -> NSMenuItem {
        let item = NSMenuItem(title: title, action: action, keyEquivalent: key)
        item.target = self
        return item
    }

    private func updateStatusTitle() {
        guard let button = statusItem?.button else { return }
        button.title = serverHealthy ? "◈ MiniToo" : "◇ MiniToo"
        if let item = serverStatusMenuItem {
            if !serverHealthy {
                item.title = "后台服务未就绪"
            } else if btConnected {
                item.title = "服务运行中 · 蓝牙已连接"
            } else {
                item.title = "服务运行中 · 蓝牙未连接"
            }
        }
    }

    // MARK: - Server Supervision

    private func ensureServerRunning() {
        checkHealthOnce { [weak self] healthy, connected in
            Task { @MainActor [weak self] in
                guard let self else { return }
                self.serverHealthy = healthy
                self.btConnected = connected
                self.updateStatusTitle()
                if !healthy {
                    self.spawnServerProcess()
                }
            }
        }
    }

    private func spawnServerProcess() {
        if let existing = ownedProcess, existing.isRunning {
            return
        }
        guard FileManager.default.isExecutableFile(atPath: pythonBin) else {
            return
        }
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pythonBin)
        proc.arguments = ["-m", "minitoo.server", "--port", "8765"]
        proc.currentDirectoryURL = URL(fileURLWithPath: projectDir)
        proc.standardOutput = FileHandle.nullDevice
        proc.standardError = FileHandle.nullDevice
        proc.terminationHandler = { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.ownedProcess = nil
                self?.pollHealth()
            }
        }
        do {
            try proc.run()
            ownedProcess = proc
        } catch {
            ownedProcess = nil
        }
    }

    private func stopOwnedServer() {
        guard let proc = ownedProcess else { return }
        ownedProcess = nil
        if proc.isRunning {
            proc.terminate()
            let deadline = Date().addingTimeInterval(2.0)
            while proc.isRunning && Date() < deadline {
                Thread.sleep(forTimeInterval: 0.05)
            }
            if proc.isRunning {
                kill(proc.processIdentifier, SIGKILL)
            }
        }
    }

    private func pollHealth() {
        checkHealthOnce { [weak self] healthy, connected in
            Task { @MainActor [weak self] in
                guard let self else { return }
                self.serverHealthy = healthy
                self.btConnected = connected
                self.updateStatusTitle()
            }
        }
    }

    private func checkHealthOnce(completion: @escaping @Sendable (Bool, Bool) -> Void) {
        guard let url = URL(string: "\(serverBaseURL)/api/status") else {
            completion(false, false)
            return
        }
        var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 1.5)
        req.httpMethod = "GET"
        URLSession.shared.dataTask(with: req) { data, response, error in
            guard error == nil,
                  let http = response as? HTTPURLResponse,
                  (200..<300).contains(http.statusCode),
                  let data else {
                completion(false, false)
                return
            }
            let obj = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
            let connected = (obj?["connected"] as? Bool) ?? false
            completion(true, connected)
        }.resume()
    }

    private func postJSON(_ path: String, body: [String: Any] = [:]) {
        guard let url = URL(string: "\(serverBaseURL)\(path)") else { return }
        var req = URLRequest(url: url, timeoutInterval: 10.0)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: body)
        URLSession.shared.dataTask(with: req) { [weak self] _, _, _ in
            Task { @MainActor [weak self] in
                self?.pollHealth()
            }
        }.resume()
    }

    // MARK: - Actions

    @objc private func openDashboardWeb() {
        if let url = URL(string: serverBaseURL) {
            NSWorkspace.shared.open(url)
        }
    }

    @objc private func startDashboardAuto() {
        postJSON("/api/dashboard/start", body: ["mode": "auto", "interval": 3.0])
    }

    @objc private func startDashboardOverview() {
        postJSON("/api/dashboard/start", body: ["mode": "overview", "interval": 3.0])
    }

    @objc private func startDashboardClock() {
        postJSON("/api/dashboard/start", body: ["mode": "clock", "interval": 3.0])
    }

    @objc private func startDashboardNowPlaying() {
        postJSON("/api/dashboard/start", body: ["mode": "now_playing", "interval": 3.0])
    }

    @objc private func pushDashboardSnapshot() {
        postJSON("/api/dashboard/snapshot", body: ["mode": "auto"])
    }

    @objc private func stopDashboard() {
        postJSON("/api/dashboard/stop")
    }

    @objc private func setAgentIdle() {
        postJSON("/api/agent/state", body: ["state": "idle", "message": "", "notify": false])
    }

    @objc private func setAgentThinking() {
        postJSON("/api/agent/state", body: ["state": "thinking", "message": "思考中", "notify": false])
    }

    @objc private func setAgentCoding() {
        postJSON("/api/agent/state", body: ["state": "coding", "message": "编写代码中", "notify": false])
    }

    @objc private func setAgentRunning() {
        postJSON("/api/agent/state", body: ["state": "running", "message": "运行任务中", "notify": false])
    }

    @objc private func setAgentWaiting() {
        postJSON("/api/agent/state", body: ["state": "waiting", "message": "等待你的确认", "notify": true, "icon": 13])
    }

    @objc private func setAgentSuccess() {
        postJSON("/api/agent/state", body: ["state": "success", "message": "任务已完成", "notify": true, "icon": 13])
    }

    @objc private func setAgentError() {
        postJSON("/api/agent/state", body: ["state": "error", "message": "发生错误", "notify": true, "icon": 13])
    }

    @objc private func screenOn() {
        postJSON("/api/settings/screen", body: ["on": true])
    }

    @objc private func screenOff() {
        postJSON("/api/settings/screen", body: ["on": false])
    }

    @objc private func brightness25() {
        postJSON("/api/settings/brightness", body: ["level": 25])
    }

    @objc private func brightness50() {
        postJSON("/api/settings/brightness", body: ["level": 50])
    }

    @objc private func brightness75() {
        postJSON("/api/settings/brightness", body: ["level": 75])
    }

    @objc private func brightness100() {
        postJSON("/api/settings/brightness", body: ["level": 100])
    }

    @objc private func syncTime() {
        postJSON("/api/settings/sync-time")
    }

    @objc private func connectBluetooth() {
        postJSON("/api/connect")
    }

    @objc private func disconnectBluetooth() {
        postJSON("/api/disconnect")
    }

    @objc private func restartServer() {
        stopOwnedServer()
        spawnServerProcess()
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) { [weak self] in
            self?.pollHealth()
        }
    }

    @objc private func quitApp() {
        stopOwnedServer()
        NSApplication.shared.terminate(nil)
    }
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    let delegate = MiniTooMenuBarDelegate()
    app.setActivationPolicy(.accessory)
    app.delegate = delegate
    app.run()
}
