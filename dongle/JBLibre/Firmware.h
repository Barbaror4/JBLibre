#pragma once

// Choose ONE target before compiling. Use the four printed digits after 0x.
// 0x0704 = 0.7.0.4 (owner-tested). All other builds are experimental.
// 0x0712 = 0.7.1.2, 0x0720 = 0.7.2.0, 0x0760 = 0.7.6.0, 0x0781 = 0.7.8.1
#ifndef JBLIBRE_FW
#define JBLIBRE_FW 0x0704
#endif

#if JBLIBRE_FW == 0x0704
#define JBLIBRE_CODE "00070004"
#elif JBLIBRE_FW == 0x0712
#define JBLIBRE_CODE "00070102"
#elif JBLIBRE_FW == 0x0720
#define JBLIBRE_CODE "00070200"
#elif JBLIBRE_FW == 0x0760
#define JBLIBRE_CODE "00070600"
#elif JBLIBRE_FW == 0x0781
#define JBLIBRE_CODE "00070801"
#else
#error "Select a Flip 7 firmware listed in Firmware.h"
#endif
