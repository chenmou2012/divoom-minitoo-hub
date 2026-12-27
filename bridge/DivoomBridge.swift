import Foundation
import IOBluetooth

final class BridgeDelegate: NSObject, IOBluetoothRFCOMMChannelDelegate {
    func rfcommChannelData(_ rfcommChannel: IOBluetoothRFCOMMChannel!, data dataPointer: UnsafeMutableRawPointer!, length dataLength: Int) {
        let d = Data(bytes: dataPointer, count: dataLength)
        let hex = d.map { String(format: "%02x", $0) }.joined()
        print("RX \(hex)")
        fflush(stdout)
    }

    func rfcommChannelOpenComplete(_ rfcommChannel: IOBluetoothRFCOMMChannel!, status error: IOReturn) {
        print("EVENT OPEN_COMPLETE 0x\(String(error, radix: 16))")
        fflush(stdout)
    }

    func rfcommChannelClosed(_ rfcommChannel: IOBluetoothRFCOMMChannel!) {
        print("EVENT CLOSED")
        fflush(stdout)
        exit(0)
    }

    func rfcommChannelWriteComplete(_ rfcommChannel: IOBluetoothRFCOMMChannel!, refcon: UnsafeMutableRawPointer!, status error: IOReturn, bytesWritten length: Int) {
        if error != kIOReturnSuccess {
            print("EVENT WRITE_ERR 0x\(String(error, radix: 16)) \(length)")
            fflush(stdout)
        }
    }
}

func hexToData(_ hex: String) -> Data? {
    let clean = hex.trimmingCharacters(in: .whitespacesAndNewlines)
    guard clean.count % 2 == 0 else { return nil }
    var data = Data(capacity: clean.count / 2)
    var idx = clean.startIndex
    while idx < clean.endIndex {
        let next = clean.index(idx, offsetBy: 2)
        guard let b = UInt8(clean[idx..<next], radix: 16) else { return nil }
        data.append(b)
        idx = next
    }
    return data
}

func normalizeAddr(_ raw: String) -> String {
    return raw.replacingOccurrences(of: "-", with: ":").uppercased()
}

func discoverPairedDivoomDevices() -> [IOBluetoothDevice] {
    guard let paired = IOBluetoothDevice.pairedDevices() as? [IOBluetoothDevice] else {
        return []
    }
    let matches = paired.filter { dev in
        let n = (dev.name ?? "").lowercased()
        return n.contains("minitoo") || n.contains("divoom")
    }
    return matches.sorted { a, b in
        let aMini = (a.name ?? "").lowercased().contains("minitoo")
        let bMini = (b.name ?? "").lowercased().contains("minitoo")
        if aMini != bMini { return aMini }
        if a.isConnected() != b.isConnected() { return a.isConnected() }
        return (a.name ?? "") < (b.name ?? "")
    }
}

func resolveDevice(_ target: String) -> IOBluetoothDevice? {
    let trimmed = target.trimmingCharacters(in: .whitespacesAndNewlines)
    if trimmed.isEmpty || trimmed.lowercased() == "auto" {
        return discoverPairedDivoomDevices().first
    }
    if let byAddr = IOBluetoothDevice(addressString: trimmed) {
        return byAddr
    }
    // Fallback: match by partial name among paired devices
    if let paired = IOBluetoothDevice.pairedDevices() as? [IOBluetoothDevice] {
        let needle = trimmed.lowercased()
        return paired.first { ($0.name ?? "").lowercased().contains(needle) }
    }
    return nil
}

let args = CommandLine.arguments
if args.count > 1 && args[1] == "--discover" {
    for dev in discoverPairedDivoomDevices() {
        let addr = normalizeAddr(dev.addressString ?? "")
        let name = dev.name ?? "Unknown"
        print("DEVICE \(addr) connected=\(dev.isConnected()) name=\(name)")
    }
    exit(0)
}

let targetArg = args.count > 1 ? args[1] : "auto"
let channelID = BluetoothRFCOMMChannelID(args.count > 2 ? (UInt8(args[2]) ?? 1) : 1)

guard let dev = resolveDevice(targetArg) else {
    fputs("ERR device not found for target '\(targetArg)'. Pair your Divoom MiniToo in macOS Bluetooth Settings first.\n", stderr)
    exit(1)
}

let resolvedAddr = normalizeAddr(dev.addressString ?? targetArg)
let delegate = BridgeDelegate()
var ch: IOBluetoothRFCOMMChannel?
let ret = dev.openRFCOMMChannelSync(&ch, withChannelID: channelID, delegate: delegate)
guard ret == kIOReturnSuccess, let channel = ch else {
    fputs("ERR openRFCOMMChannelSync(\(resolvedAddr) ch=\(channelID)) ret=0x\(String(ret, radix: 16))\n", stderr)
    exit(2)
}

print("READY \(dev.name ?? "Divoom MiniToo") \(resolvedAddr) ch=\(channelID)")
fflush(stdout)

// Read commands on background thread, dispatch writes onto main thread (IOBluetooth RunLoop)
DispatchQueue.global(qos: .userInteractive).async {
    while let line = readLine() {
        let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.isEmpty { continue }
        if trimmed == "QUIT" {
            DispatchQueue.main.async {
                channel.close()
                exit(0)
            }
            return
        }
        if trimmed.hasPrefix("TX ") {
            let hex = String(trimmed.dropFirst(3))
            guard var payload = hexToData(hex) else {
                print("TXERR bad_hex")
                fflush(stdout)
                continue
            }
            DispatchQueue.main.sync {
                let len = UInt16(payload.count)
                let w = payload.withUnsafeMutableBytes { ptr in
                    channel.writeSync(ptr.baseAddress, length: len)
                }
                if w == kIOReturnSuccess {
                    print("TXOK \(len)")
                } else {
                    print("TXERR 0x\(String(w, radix: 16))")
                }
                fflush(stdout)
            }
        }
    }
    DispatchQueue.main.async {
        channel.close()
        exit(0)
    }
}

RunLoop.main.run()
