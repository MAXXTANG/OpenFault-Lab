// SPDX-License-Identifier: MIT
import Foundation
import CoreBluetooth

let args = CommandLine.arguments
let clock = ISO8601DateFormatter()
clock.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
var stream = FileHandle.standardOutput

func emit(_ event: [String:Any]) {
    var data = event
    data["host_time_utc"] = clock.string(from:Date())
    do {
        var line = try JSONSerialization.data(withJSONObject:data, options:[.sortedKeys])
        line.append(10)
        try stream.write(contentsOf:line)
    } catch { exit(3) }
}

// This path must never instantiate a Bluetooth manager.
if args.count == 2 && args[1] == "decode" {
    var monitor = Monitor()
    monitor.begin()
    while let text = readLine() {
        if text == "-" { monitor.begin(); continue }
        emit(monitor.accept(Array(Data(base64Encoded:text) ?? Data())))
    }
    emit(monitor.summary)
    exit(0)
}

guard args.count == 4, let seconds = Int(args[2]), (1...86400).contains(seconds),
      args[1] == "scan" || UUID(uuidString:args[1]) != nil,
      let output = FileHandle(forWritingAtPath:args[3]) else { exit(2) }
stream = output
let target = UUID(uuidString:args[1])
let service = CBUUID(string:"B70C0001-686C-4036-BB28-B797AE6A8D3A")
let tx = CBUUID(string:"B70C0003-686C-4036-BB28-B797AE6A8D3A")

final class Receiver: NSObject, CBCentralManagerDelegate, CBPeripheralDelegate {
    var central: CBCentralManager!
    var peer: CBPeripheral?
    var monitor = Monitor()
    var devices = Set<UUID>()
    var subscribing = false
    var lastData: TimeInterval?
    var deadline: TimeInterval?
    var now: TimeInterval { ProcessInfo.processInfo.systemUptime }

    func start(_ duration: Int) {
        emit(["type":"start", "mode":target == nil ? "scan" : "receive"])
        central = CBCentralManager(delegate:self, queue:.main)
        DispatchQueue.main.asyncAfter(deadline:.now() + .seconds(duration)) { self.stop("end") }
        _ = Timer.scheduledTimer(withTimeInterval:1, repeats:true) { _ in
            if FileManager.default.fileExists(atPath:args[3]+".stop") { self.stop("stopped") }
            if let limit = self.deadline, self.now >= limit { self.cancel("connection_timeout") }
            if let last = self.lastData, self.now - last > 3 {
                emit(["type":"stale"])
                self.lastData = nil
            }
        }
    }

    func stop(_ reason: String) -> Never {
        if central.state == .poweredOn {
            central.stopScan()
            if let p = peer { central.cancelPeripheralConnection(p) }
        }
        emit(["type":"end", "reason":reason, "devices":devices.count])
        emit(monitor.summary)
        exit(0)
    }

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        switch central.state {
        case .poweredOn: scan()
        case .unauthorized: stop("bluetooth_permission_denied")
        case .unsupported: stop("bluetooth_unavailable")
        default:
            peer = nil
            deadline = nil
            lastData = nil
            subscribing = false
            emit(["type":"bluetooth_unavailable"])
        }
    }

    func scan() {
        guard central.state == .poweredOn, peer == nil else { return }
        emit(["type":"scanning"])
        central.scanForPeripherals(withServices:[service])
    }

    func centralManager(_ central: CBCentralManager, didDiscover p: CBPeripheral,
                        advertisementData: [String:Any], rssi RSSI: NSNumber) {
        guard peer == nil else { return }
        if target == nil {
            if devices.insert(p.identifier).inserted {
                emit(["type":"device", "id":p.identifier.uuidString, "rssi":RSSI])
            }
            return
        }
        guard p.identifier == target else { return }
        central.stopScan()
        peer = p
        p.delegate = self
        deadline = now+20
        central.connect(p)
    }

    func centralManager(_ central: CBCentralManager, didConnect p: CBPeripheral) {
        guard peer === p else { return }
        p.discoverServices([service])
    }

    func cancel(_ why: String) {
        emit(["type":why])
        deadline = nil
        if let p = peer { central.cancelPeripheralConnection(p) }
    }

    func lost(_ p: CBPeripheral) {
        guard peer === p else { return }
        emit(["type":"disconnected"])
        peer = nil
        subscribing = false
        lastData = nil
        deadline = nil
        DispatchQueue.main.asyncAfter(deadline:.now()+2) { self.scan() }
    }

    func centralManager(_ central: CBCentralManager, didFailToConnect p: CBPeripheral, error: Error?) { lost(p) }
    func centralManager(_ central: CBCentralManager, didDisconnectPeripheral p: CBPeripheral, error: Error?) { lost(p) }

    func peripheral(_ p: CBPeripheral, didDiscoverServices error: Error?) {
        guard p === peer else { return }
        guard error == nil, let s = p.services?.first(where:{$0.uuid == service}) else {
            cancel("service_error"); return
        }
        p.discoverCharacteristics([tx], for:s)
    }

    func peripheral(_ p: CBPeripheral, didDiscoverCharacteristicsFor s: CBService, error: Error?) {
        guard p === peer, s.uuid == service else { return }
        guard error == nil, let c = s.characteristics?.first(where:{$0.uuid == tx}),
              c.properties.contains(.notify) || c.properties.contains(.indicate) else {
            cancel("characteristic_error"); return
        }
        p.setNotifyValue(true, for:c)
    }

    func peripheral(_ p: CBPeripheral, didUpdateNotificationStateFor c: CBCharacteristic, error: Error?) {
        guard p === peer, c.uuid == tx else { return }
        guard error == nil, c.isNotifying else { cancel("subscription_error"); return }
        deadline = nil
        subscribing = true
        monitor.begin()
        lastData = now
        emit(["type":"subscribed","segment":monitor.segment])
    }

    func peripheral(_ p: CBPeripheral, didUpdateValueFor c: CBCharacteristic, error: Error?) {
        guard p === peer, subscribing, c.uuid == tx, c.service?.uuid == service else { return }
        guard error == nil, let data = c.value else { cancel("notification_error"); return }
        let row = monitor.accept(Array(data))
        if row["type"] as? String == "of_ble_v1" { lastData = now }
        emit(row)
    }
}
let receiver = Receiver()
receiver.start(seconds)
RunLoop.main.run()
