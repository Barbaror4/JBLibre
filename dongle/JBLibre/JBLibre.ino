// JBLibre v5.3 / Flip 7 RS / Blue Pill F103CB, 8 MHz HSE / STM32duino
// Firmware is detected on each gesture. Only 0.7.0.4 is hardware-tested.
// Optional Any version: hold PB0 at board power-up, release while lit (2-5 s).
// Five quick idle flashes confirm this setting. Reset without PB0 to return.
// PA10 <- speaker TX. PA9 -> 1k -> speaker RX. Common GND only.
// PB0 button to GND. PB1 -> 1k -> external LED anode, cathode to GND.
// Also mirror status to the physical Blue Pill PC13 LED (active low).
// Power the board separately. Disconnect the speaker before programming.
#include "BluePillLink.h"
#include "Control.h"

// Button-triggered entry only. Set false for the original manual ATS workflow.
constexpr bool autoEnterATS = true;
// Set true to stop after ATS verification. No DSP command in that build.
// With autoEnterATS enabled, this test can still switch the JBL into ATS.
constexpr bool versionOnly = false;
constexpr uint32_t buttonPin = PB0;

BluePillLink speaker;
Flip7Control control(versionOnly, autoEnterATS);
bool ready = false;

void showLed(bool on) {
  // Atomic writes affect only PB1 and PC13. Release the onboard LED to turn off.
  GPIOB->BSRR = on ? GPIO_PIN_1 : (uint32_t(GPIO_PIN_1) << 16);
  GPIOC->BSRR = on ? (uint32_t(GPIO_PIN_13) << 16) : GPIO_PIN_13;
}

void setup() {
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_GPIOC_CLK_ENABLE();
  showLed(true);
  // F103 output modes at 2 MHz. PB1 push-pull, PC13 open drain.
  GPIOB->CRL = (GPIOB->CRL & ~(0xfUL << 4)) | (0x2UL << 4);
  GPIOC->CRH = (GPIOC->CRH & ~(0xfUL << 20)) | (0x6UL << 20);
  pinMode(buttonPin, INPUT_PULLUP);
  // Poll immediately. The first idle pulse doubles as the lamp test.
  ready = speaker.begin();
}

void loop() {
  const uint32_t now = millis();
  if (ready) {
    control.tick(now, digitalRead(buttonPin) == LOW, speaker);
  }
  const bool light = ready ? control.led(now) : Flip7Control::errorLed(now);
  showLed(light);
}
