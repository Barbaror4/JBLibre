#pragma once
#include <stdint.h>
#include <string.h>
#include "Firmware.h"

// I confirmed both shell lines on my Flip 7 RS running 0.7.0.4.
// Pace shell input, check its entire echo, then separately send CR.
class ConsoleEntry {
 public:
  enum class Status { Waiting, CheckATS, Failed };
  Flip7Firmware firmware;

  void reset() {
    firmware.reset();
    for (auto &token : logs) token.pos = 0;
    factory.reset();
    sawLog = sawMarker = false;
  }

  // Remember only a bounded length, never a command to replay. Preserve it
  // across failed button actions until CR or a confirmed empty line.
  void probeEchoed() { pending = 13; }
  void verifiedATS() { pending = 0; }
  bool awaitingMarker() const { return stage == Stage::Enter; }

  // Only fresh activity after button release selects the normal shell.
  void observe(int c) {
    if (factory.feed(c)) sawMarker = true;
    for (auto &token : logs) if (token.feed(c)) sawLog = true;
  }
  bool normal() const { return sawLog && !sawMarker && !factory.matches(); }

  bool warning(int c) {
    if (c == ' ' || c == '\t' || c == ':') return false;
    if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    for (auto &token : warnings) if (token.feed(c)) return true;
    return false;
  }

  template<class Link>
  bool begin(uint32_t now, Link &port) {
    // On an empty line BS is silent. On a nonempty line RS emits 08 20 08.
    // On this dedicated lead a previous dongle boot may have left its
    // longest line behind. A known pending line gives a tighter limit.
    // A single missing probe can look like an empty editor.
    confirmBlank = true;
    if (!pending) pending = 18;
    retriedQuery = retriedKey = false;
    exactErase = false;
    blankRetries = 0;
    return send(now, port, Stage::Blank, "\b") == Status::Waiting;
  }

  template<class Link>
  Status poll(uint32_t now, Link &port) {
    const uint32_t limit = stage == Stage::Enter ? 4000U :
                           stage == Stage::Version ? 1500U :
                           stage == Stage::Interrupted || stage == Stage::Collision ? 1000U : 250U;
    if (now - started >= limit) return Status::Failed;
    for (unsigned i = 0; i < 64; ++i) {
      int c = port.read();
      if (c == -1) break;
      if (c <= 0 || warning(c)) return Status::Failed;
      received = now;
      if (stage == Stage::Enter) {
        if (factory.feed(c)) sawMarker = true;
      } else if (stage == Stage::Blank) {
        // A log can come immediately before or after the three-byte
        // response. Never join a torn erase response across a log.
        if (c == '\b' || used == 1 || used == 2) {
          if (lineLen || !pending || used >= 3 || c != "\b \b"[used])
            return Status::Failed;
          if (++used == 3) {
            --pending;
            confirmBlank = true;
          }
        } else {
          inLog = true;
          if (!lineByte(c, false)) return Status::Failed;
        }
      } else if (stage == Stage::Version) {
        // The real response ended in LF and was followed by TX:01 logs.
        // Match a complete version line, then wait for a fresh quiet gap.
        if (!lineByte(c, true)) return Status::Failed;
      } else if (stage == Stage::Interrupted) {
        if (!discardByte(c)) return Status::Failed;
      } else if (stage == Stage::Collision) {
        if (!lineByte(c, false)) return Status::Failed;
      } else if (!expected[used] || (!used && (lineLen || !strchr(expected, c)))) {
        // A complete RS log can precede or follow an exact echo without
        // a leading newline. Validate it and extend the quiet window.
        // Never stitch echo fragments around background output.
        inLog = true;
        if (!lineByte(c, false)) return Status::Failed;
      } else if (c != expected[used]) {
        if (!interruptLine(now) || !discardByte(c)) return Status::Failed;
      } else {
        ++used;
      }
    }
    if (collision && stage != Stage::Collision) {
      // Never submit a line after an unfamiliar diagnostic. Only the
      // read-only query can be resubmitted, never a committed key.
      bool &retried = stage == Stage::Key ? retriedKey : retriedQuery;
      if (retried) return Status::Failed;
      retried = confirmBlank = true;
      exactErase = true;
      stage = Stage::Collision;
      started = now;
      collision = false;
    }
    switch (stage) {
      case Stage::Blank:
        if (used == 1 || used == 2) break;
        if (inLog) {
          if (completeLog && !lineLen && now - received >= 45) {
            if (blankRetries >= 2) return Status::Failed;
            ++blankRetries;
            confirmBlank = true;
            return send(now, port, Stage::Blank, "\b");
          }
          break;
        }
        if (used == 3 && now - received >= 6) {
          return send(now, port, Stage::Blank, "\b");
        }
        if (used == 0 && now - received >= 20) {
          if (confirmBlank) {
            confirmBlank = false;
            return send(now, port, Stage::Blank, "\b");
          }
          if (exactErase && pending) return Status::Failed;
          exactErase = false;
          pending = 0;
          return send(now, port, Stage::Query, "user get_ver");
        }
        break;
      case Stage::Collision:
        if (!lineLen && now - received >= 80)
          return send(now, port, Stage::Blank, "\b");
        break;
      case Stage::Interrupted:
        if ((!inLog || completeLog) && !lineLen && now - received >= 80)
          return send(now, port, Stage::Blank, "\b");
        break;
      case Stage::Query:
      case Stage::Key:
        if (inLog && (!completeLog || lineLen)) break;
        if (expected[used] && now - received >= 80) {
          // Silent truncation, including a completely missing echo.
          if (!interruptLine(now)) return Status::Failed;
          return send(now, port, Stage::Blank, "\b");
        }
        if (!expected[used] && now - received >= (inLog ? 45U : 18U)) {
          versionOK = false;
          factory.reset();
          return send(now, port, stage == Stage::Query ? Stage::Version : Stage::Enter, "\r");
        }
        break;
      case Stage::Version:
        if (versionOK && pendingPrompt() && now - received >= (retriedQuery || retriedKey ? 80U : 45U))
          return send(now, port, Stage::Key, "app input 0x40001f");
        break;
      case Stage::Enter:
        // The marker precedes UART handoff. Only a fresh ATS version
        // reply can advance to any DSP commands in the control build.
        if ((sawMarker || factory.matches()) && now - received >= 250) return Status::CheckATS;
        break;
    }
    return Status::Waiting;
  }

 private:
  struct Match {
    const char *pattern;
    uint8_t pos = 0;
    Match(const char *s) : pattern(s) {}
    bool feed(int c) {
      pos = c == pattern[pos] ? pos + 1 : (c == pattern[0] ? 1 : 0);
      if (pattern[pos]) return false;
      pos = 0;
      return true;
    }
  };
  static int lower(int c) {
    return c >= 'A' && c <= 'Z' ? c + 'a' - 'A' : c;
  }
  static const char *spaces(const char *p) {
    while (*p == ' ' || *p == '\t') ++p;
    return p;
  }
  // Source line numbers change between builds. Keep the handler and
  // complete message fixed. Never accept a bare substring or a failure suffix.
  struct FactoryMarker {
    char buffer[96] = {};
    uint8_t length = 0;
    void reset() { length = 0; buffer[0] = 0; }
    bool matches() const {
      constexpr char prefix[] = "[main_input_event_handle";
      if (strncmp(buffer, prefix, sizeof(prefix)-1)) return false;
      const char *p = spaces(buffer + sizeof(prefix)-1);
      if (*p != ':') return false;
      p = spaces(p+1);
      const char *digits = p;
      while (*p >= '0' && *p <= '9') ++p;
      if (p == digits || p-digits > 5) return false;
      constexpr char suffix[] = "] factory ats mode";
      p = spaces(p);
      return !strncmp(p, suffix, sizeof(suffix)-1) && !*spaces(p+sizeof(suffix)-1);
    }
    bool feed(int c) {
      if (c == '\r' || c == '\n') {
        bool ok = matches();
        reset();
        return ok;
      }
      if (c == '[') reset();
      else if (!length) return false;
      if (c == '\t') c = ' ';
      if (length >= sizeof(buffer)-1 || c < 32 || c > 126) { reset(); return false; }
      if (c == ' ' && length && buffer[length-1] == ' ') return false;
      buffer[length++] = static_cast<char>(lower(c));
      buffer[length] = 0;
      return false;
    }
  } factory;
  Match logs[8] = {"TX:01 ", "RX:04 ", "[battery:", "logic_mcu", "sgm41513",
                   "ls8a10049t", "hm_flip7", "shell> "};
  Match warnings[7] = {"waterleak", "usbwaterstatusis1", "warningactiveis1",
                       "wanringactiveis1", "dfumode", "otarunning", "keydisableinota"};
  enum class Stage { Blank, Query, Interrupted, Version, Key, Collision, Enter };
  Stage stage = Stage::Blank;
  uint32_t started = 0, received = 0;
  uint8_t used = 0, pending = 0;
  bool sawLog = false, sawMarker = false, versionOK = false;
  bool retriedQuery = false, retriedKey = false, confirmBlank = false;
  bool collision = false, exactErase = false;
  char line[192] = {};
  uint8_t lineLen = 0, blankRetries = 0;
  bool inLog = false, completeLog = false, boundary = false;
  const char *expected = "";

  const char *skipPrompt(const char *p) const {
    p = spaces(p);
    if (!strncmp(p, "shell>", 6)) return spaces(p+6);
    if (!strncmp(p, "uart:~$", 7)) return spaces(p+7);
    return p;
  }
  bool pendingPrompt() {
    line[lineLen] = 0;
    return !*skipPrompt(line);
  }

  // Only the two echo states can reach this point. Never retry a key
  // after its CR. Recovery always starts over at the blank-line check
  // and must obtain a new version before typing another key.
  bool interruptLine(uint32_t now) {
    bool &retried = stage == Stage::Query ? retriedQuery : retriedKey;
    if (retried) return false;
    retried = confirmBlank = true;
    stage = Stage::Interrupted;
    started = now;
    return true;
  }

  // Lost characters or a log can split the echo. Only discard bytes
  // from the remaining text in order, or recognized complete log lines.
  // This state has no transition to CR, even if the suffix matches.
  bool discardByte(int c) {
    if (!lineLen) {
      const char *match = strchr(expected + used, c);
      if (match) {
        used = static_cast<uint8_t>(match - expected + 1);
        return true;
      }
    }
    inLog = true;
    return lineByte(c, false);
  }

  // A complete RS log may precede the version. Embedded or malformed
  // version strings, unsolicited edits and incomplete records never qualify.
  bool lineByte(int c, bool allowVersion) {
    if (c != '\r' && c != '\n') {
      if (c == '\t') c = ' ';
      if (c < 32 || c > 126 || lineLen >= sizeof(line)-1) return false;
      line[lineLen++] = static_cast<char>(lower(c));
      return true;
    }
    const bool hadBoundary = boundary;
    boundary = true;
    if (!lineLen) return true;
    line[lineLen] = 0;
    lineLen = 0;
    const char *p = allowVersion ? skipPrompt(line) : spaces(line);
    if (allowVersion && hadBoundary && !strncmp(p, "ver", 3)) {
      p = spaces(p+3);
      if (versionOK || *p != '=') return false;
      p = spaces(p+1);
      if (strspn(p, "0123456789abcdef") != 8 || *spaces(p+8) || !firmware.accept(p)) return false;
      versionOK = true;
      return true;
    }
    if (allowVersion && !*p) return true;
    static const char *const prefixes[] = {
      "tx:01 ", "rx:04 ", "[battery:", "[logic_mcu", "[_logic_mcu",
      "[ls8a10049t:", "[hm_flip7", "sgm41513 ", "[sgm41513",
      "<ct-i>", "<md>pcm:", "<md>playback:", "ntc_adc=", "=>  v_ntc2=", "le_afh_map: "
    };
    if (strstr(p,"shell>") || strstr(p,"uart:~$") || strstr(p,"user get_ver") ||
        strstr(p,"app input") || strstr(p,"tl_") || strstr(p,"factory ats") ||
        strstr(p,"fail") || strstr(p,"error") || strstr(p,"warning") || strstr(p,"drop key"))
      return false;
    for (const char *v = strstr(p,"ver"); v; v = strstr(v+3,"ver"))
      if (*spaces(v+3) == '=') return false;
    for (const char *prefix : prefixes) {
      const size_t n = strlen(prefix);
      if (!strncmp(p, prefix, n)) {
        if (!p[n]) return false;
        completeLog = true;
        return true;
      }
    }
    // A complete printable telemetry-like line can trigger cleanup, but
    // cannot count as recognized traffic, a command echo or a version.
    const bool echoed = (stage == Stage::Query || stage == Stage::Key) && !expected[used];
    if ((echoed || (stage == Stage::Version && versionOK) || stage == Stage::Collision)
        && strpbrk(p,"0123456789") && strpbrk(p," :=") && strlen(p) >= 6) {
      if (stage != Stage::Collision) collision = true;
      return true;
    }
    return false;
  }

  template<class Link>
  Status send(uint32_t now, Link &port, Stage next, const char *bytes) {
    collision = false;
    stage = next;
    started = received = now;
    used = 0;
    lineLen = 0;
    inLog = completeLog = boundary = false;
    expected = bytes;
    const bool typing = stage == Stage::Query || stage == Stage::Key;
    if (typing) pending = strlen(bytes);
    if (!port.send(bytes, typing)) return Status::Failed;
    if (stage == Stage::Version || stage == Stage::Enter) pending = 0;
    return Status::Waiting;
  }
};
