#pragma once

#include <string.h>

// One selection per gesture, shared by the console, any retries and ATS.
// These are exact wire codes. Only 0.7.0.4 has been tested on a speaker.
class Flip7Firmware {
 public:
  void reset() { selected[0] = 0; rejected = false; }
  bool mismatch() const { return rejected; }
  bool anyVersion = false; // boot selection, never persisted

  // Call only after checking the surrounding frame and field length.
  bool accept(const char *code) {
    static constexpr char builds[][9] = {
        "00070004", "00070102", "00070200", "00070600", "00070801"
    };
    bool listed = false;
    for (const auto &build : builds) if (!strncmp(build, code, 8)) listed = true;
    if ((!listed && !anyVersion) || !strncmp(code, "00000000", 8) ||
        !strncmp(code, "ffffffff", 8) || (selected[0] && strncmp(selected, code, 8)))
      rejected = true;
    if (!rejected) memcpy(selected, code, 8);
    return !rejected;
  }

 private:
  char selected[9] = {};
  bool rejected = false;
};
