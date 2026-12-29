#pragma once

#include <string.h>

// One selection per gesture, shared by the console, any retries and ATS.
// These are exact wire codes. Only 0.7.0.4 has been tested on a speaker.
class Flip7Firmware {
 public:
  void reset() { selected = nullptr; rejected = false; }
  bool mismatch() const { return rejected; }

  // Call only after checking the surrounding frame and field length.
  bool accept(const char *code) {
    static constexpr char builds[][9] = {
        "00070004", "00070102", "00070200", "00070600", "00070801"
    };
    for (const auto &build : builds) {
      if (!strncmp(build, code, 8) && (!selected || selected == build)) {
        selected = build;
        return true;
      }
    }
    rejected = true;
    return false;
  }

 private:
  const char *selected = nullptr;
  bool rejected = false;
};
