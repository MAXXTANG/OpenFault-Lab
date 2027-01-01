// SPDX-License-Identifier: MIT
import Foundation

// An independent wire format. Do not insert these lossy samples into USB journals.
struct Monitor {
    var last: UInt16?
    var segment = 0
    var valid = 0, invalid = 0, duplicates = 0, missing = 0

    mutating func begin() {
        segment += 1
        last = nil
    }

    mutating func accept(_ bytes: [UInt8]) -> [String: Any] {
        guard var fields = Self.decode(bytes) else {
            invalid += 1
            return ["type":"invalid", "bytes":bytes.count]
        }
        let seq = UInt16(bytes[2]) | UInt16(bytes[3]) << 8
        if let prior = last {
            let delta = seq &- prior
            if delta == 0 {
                duplicates += 1
                return ["type":"duplicate", "seq16":Int(seq)]
            }
            if delta >= 32768 {
                // A restart or reordered data is not evidence of a huge loss.
                begin()
                fields["discontinuity"] = true
            } else {
                fields["gap"] = Int(delta)-1
                missing += Int(delta)-1
            }
        }
        last = seq
        valid += 1
        fields["seq16"] = Int(seq)
        fields["segment"] = segment
        return fields
    }

    var summary: [String:Any] {
        ["type":"summary", "received":valid, "invalid":invalid, "duplicates":duplicates,
         "missingWithinSegments":missing, "segments":segment]
    }

    static func decode(_ b: [UInt8]) -> [String: Any]? {
        guard b.count == 19, b[0] == 0xd3 else { return nil }
        var crc: UInt8 = 0
        for byte in b.dropLast() {
            crc ^= byte
            for _ in 0..<8 { crc = (crc << 1) ^ (crc & 128 == 0 ? 0 : 7) }
        }
        let phases = ["startup","idle","transition","learning","checking","running",
                      "uncertain","signal_loss","cooldown"]
        let states = ["calibrating","normal","anomaly"]
        let phase = Int(b[1] & 15), state = Int((b[1] >> 4) & 3)
        let failed = b[1] & 64 != 0
        let score = Int(b[5]) + 256*Int(b[6])
        guard crc == b[18], b[4] <= 160, b[16] <= 100, phase < phases.count,
              state < states.count, (state != 0) == [1,5,7].contains(phase),
              !failed || phase == 0, phase != 7 || (state == 2 && score == 3000),
              state != 0 || score == 0 else { return nil }
        var bands: [Int] = []
        for offset in stride(from:7, to:16, by:3) {
            let word = Int(b[offset]) | (Int(b[offset+1]) << 8) | (Int(b[offset+2]) << 16)
            for j in 0..<4 { bands.append(-2 * ((word >> (6*j)) & 63)) }
        }
        return ["type":"of_ble_v1", "phase":phases[phase], "state":states[state],
                "led":failed ? "LD2/LD3" : ["LD3","LD1","LD2"][state],
                "cal_failed":failed, "clipped":b[1] & 128 != 0,
                "boot_cal_pct":Int(b[16]), "rms_dbfs":(-Int(b[4])), "bands_dbfs":bands,
                "score_milli":score, "score_at_limit":score == 65535, "skipped_mod256":Int(b[17])]
    }
}
