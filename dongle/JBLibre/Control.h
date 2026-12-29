#pragma once
#include <stdint.h>
#include "ConsoleEntry.h"

// No stored DSP state. All timing uses unsigned differences for millis() wrap.
class Flip7Control {
 public:
  enum class Result { Unknown, VersionOK, NormalAck, BypassAck, Error };
  enum class Fault : uint8_t { Link = 1, Shell, ATS, Audio, Firmware };
  explicit Flip7Control(bool onlyCheck = false, bool automatic = false)
      : checkOnly(onlyCheck), autoEnter(automatic) {}

  Result result() const { return last; }
  Fault fault() const { return reason; }
  bool busy() const { return phase != Phase::Idle; }
  bool anyVersion() const { return console.firmware.anyVersion; }

  template<class Link>
  void tick(uint32_t now, bool down, Link &port) {
    // Only a hold already in progress at power-up can opt in. Consume the
    // release so selecting a policy never requests ATS or changes audio.
    if (firstSample) {
      firstSample = false;
      bootHold = down;
      bootAt = now;
    }
    if (phase == Phase::Console) {
      const auto state = console.poll(now, port);
      if (state == ConsoleEntry::Status::Failed) finish(now, Result::Error);
      if (state == ConsoleEntry::Status::CheckATS) issue(now, Phase::Version, port);
      return;
    }
    if (busy() && phase != Phase::Quiet && reply[pos] &&
        now - started >= (phase == Phase::Version ? 1500U : 2500U))
      finish(now, Result::Error);

    // Keep draining normal console traffic without starving the button.
    for (int i = 0; i < 64; ++i) {
      const int c = port.read();
      if (c == -1) break;
      if (autoEnter && console.warning(c)) {
        finish(now, Result::Error);
      } else if (!busy()) {
        if (last != Result::Error) last = Result::Unknown;
      } else if (phase == Phase::Quiet && autoEnter) {
        // A startup overrun invalidates recognition. Only before the first
        // write may we discard a bad burst and wait for fresh evidence.
        if (c < 0) {
          if (probeSent) { finish(now, Result::Error); continue; }
          console.reset();
          needLog = true;
        } else console.observe(c);
        received = now;
      } else if (canReclassify() && c >= 0 && c != '=') {
        // A quiet normal console sometimes echoes TL_DUT_SW_VER. A bare
        // echo alone never authorizes a CR, key event or sound command.
        waitForLogs(now);
        console.observe(c);
      } else if (phase == Phase::Quiet || c < 0 || !reply[pos] || !matchByte(c)) {
        // Includes hardware errors, malformed frames and trailing bytes.
        finish(now, Result::Error);
      } else {
        ++pos;
        received = now;
      }
    }

    if (busy()) {
      if (phase == Phase::Quiet) {
        if (now - started >= 4000) finish(now, Result::Error);
        else if (autoEnter && console.normal()) {
          // The normal console emits logs about every 0.5 s on this unit.
          // Use a gap in those logs instead of leaving an ATS probe on the line.
          if (now - received >= 45) {
            phase = Phase::Console;
            mayReclassify = false;
            if (!console.begin(now, port)) finish(now, Result::Error);
          }
        } else if (!needLog && now - received >= quietMs) {
          probeSent = true;
          mayReclassify = autoEnter;
          issue(now, Phase::Version, port);
        }
      } else if (canReclassify() && now - received >= 150) {
        waitForLogs(now);
      } else if (!reply[pos] && now - received >= 70) {
        // The speaker polls every 20 ms. Never combine two requests.
        if (phase == Phase::Version) {
          if (atsLength != sizeof(atsCode)-1 || !console.firmware.accept(atsCode)) {
            finish(now, Result::Error);
            return;
          }
          console.verifiedATS();
          if (checkOnly) finish(now, Result::VersionOK);
          else issue(now, Phase::Restore, port);
        } else if (phase == Phase::Restore && wantBypass) {
          issue(now, Phase::Toggle, port);
        } else {
          finish(now, phase == Phase::Restore ? Result::NormalAck : Result::BypassAck);
        }
      }
      return;
    }

    // A held button at boot or across a transaction cannot start another one.
    if (bootHold) {
      if (down) {
        if (now - bootAt >= 5000) bootExpired = true;
        return;
      }
      bootHold = false;
      console.firmware.anyVersion = !bootExpired && now - bootAt >= 2000 && now - bootAt < 5000;
      raw = false;
      changed = ended = now;
      return;
    }
    if (down != raw) {
      raw = down;
      changed = now;
    }
    if (now - changed < 30) return;
    if (!armed) {
      // Sample the released button before accepting any press. Keep a
      // short lockout after transactions, never a multi-second boot delay.
      if (!down && now - ended >= 120) armed = true;
      return;
    }
    if (down && !pressed) {
      pressed = true;
      pressedAt = now;
    } else if (!down && pressed) {
      pressed = false;
      armed = false;
      const uint32_t duration = now - pressedAt;
      if (duration >= 6000) {
        finish(now, Result::Error);  // stuck button or cancelled hold
        return;
      }
      wantBypass = duration >= holdMs;
      console.reset();
      // A recent clean ATS transaction makes the next tap faster. Fresh
      // traffic or a stale indication returns us to normal detection.
      const bool recent = (last == Result::NormalAck || last == Result::BypassAck ||
                           last == Result::VersionOK) && now - ended < 15000;
      quietMs = !autoEnter || recent ? 250U : 900U;
      mayReclassify = needLog = probeSent = false;
      phase = Phase::Quiet;
      started = received = now;
    }
  }

  // Preserve the three short error flashes. Follow with a slower stage code.
  static bool errorLed(uint32_t elapsed, Fault code = Fault::Link) {
    const uint32_t t = elapsed % 4000;
    if (t < 1000) return pulses(t, 3);
    const uint32_t detail = t - 1000;
    return detail < static_cast<uint32_t>(code) * 500 && detail % 500 < 280;
  }
  bool led(uint32_t now) const {
    if (busy()) return now % 160 < 80;
    if (bootHold && last != Result::Error)
      return !bootExpired && now - bootAt >= 2000 && now - bootAt < 5000;
    if (pressed) {
      const uint32_t held = now - pressedAt;
      if (held >= 6000) return errorLed(now);
      return held < holdMs || now % 300 < 150;
    }
    switch (last) {
      case Result::BypassAck: return true;
      case Result::NormalAck: return pulses(now, 2);
      case Result::VersionOK: return pulses(now, 4);
      case Result::Error: return errorLed(now - ended, reason);
      default: return anyVersion() ? pulses(now, 5) : now % 2000 < 350;
    }
  }

 private:
  enum class Phase { Idle, Quiet, Version, Console, Restore, Toggle };
  static constexpr uint32_t holdMs = 1500;
  const bool checkOnly, autoEnter;
  ConsoleEntry console;
  bool raw = true, armed = false, pressed = false, wantBypass = false;
  bool firstSample = true, bootHold = false, bootExpired = false;
  uint32_t bootAt = 0;
  uint32_t changed = 0, pressedAt = 0, started = 0, received = 0, ended = 0;
  Phase phase = Phase::Idle;
  Result last = Result::Unknown;
  Fault reason = Fault::Link;
  uint32_t quietMs = 900;
  bool needLog = false, probeSent = false, mayReclassify = false;
  const char *reply = "";
  uint8_t pos = 0;
  char atsCode[9] = {};
  uint8_t atsLength = 0;

  bool matchByte(int c) {
    if (phase != Phase::Version || reply[pos] != '#') return c == reply[pos];
    if (c >= 'A' && c <= 'F') c += 'a' - 'A';
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')) || atsLength >= sizeof(atsCode)-1)
      return false;
    atsCode[atsLength++] = static_cast<char>(c);
    return true;
  }

  bool canReclassify() const {
    return phase == Phase::Version && mayReclassify && pos == 13;
  }

  void waitForLogs(uint32_t now) {
    mayReclassify = false;
    needLog = true;
    console.reset();
    console.probeEchoed();
    phase = Phase::Quiet;
    started = received = now;
  }

  static bool pulses(uint32_t now, uint32_t count) {
    const uint32_t t = now % 2000;
    return t < count * 220 && t % 220 < 95;
  }

  void finish(uint32_t now, Result result) {
    if (result == Result::Error) {
      if ((phase == Phase::Console || phase == Phase::Version) && console.firmware.mismatch())
        reason = Fault::Firmware;
      else if (phase == Phase::Restore || phase == Phase::Toggle) reason = Fault::Audio;
      else if (phase == Phase::Console) reason = console.awaitingMarker() ? Fault::ATS : Fault::Shell;
      else if (phase == Phase::Version || (phase == Phase::Quiet && probeSent)) reason = Fault::ATS;
      else reason = Fault::Link;
    }
    last = result;
    phase = Phase::Idle;
    ended = now;
    raw = true;
    armed = pressed = false;
  }

  template<class Link>
  void issue(uint32_t now, Phase next, Link &port) {
    const char *cmd;
    switch (next) {
      case Phase::Version:
        atsLength = 0;
        cmd = "TL_DUT_SW_VER";
        reply = "TL_DUT_SW_VER=BT:########\r\n";
        break;
      case Phase::Restore:
        cmd = "TL_EXIT_SPK_BYPASS";
        reply = "TL_EXIT_SPK_BYPASS=SUCCESS\r\n";
        break;
      case Phase::Toggle:
        cmd = "TL_SPK_BYPASS";
        reply = "TL_SPK_BYPASS=SUCCESS\r\n";
        break;
      default: finish(now, Result::Error); return;
    }
    phase = next;
    started = now;
    pos = 0;
    if (!port.send(cmd)) finish(now, Result::Error);
  }
};
