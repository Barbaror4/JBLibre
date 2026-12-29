#pragma once
#include <Arduino.h>

#if !defined(ARDUINO_BLUEPILL_F103CB) && !defined(ARDUINO_BLUEPILL_F103C8) && \
    !defined(ARDUINO_BLACKPILL_F103CB) && !defined(ARDUINO_BLACKPILL_F103C8)
#error "Select the matching F103CB or C8 BluePill/BlackPill under Generic STM32F1 series."
#endif

// Dedicated USART1. Do not also open Serial/Serial1 or use DMA1 channel 5.
class BluePillLink {
 public:
  bool begin() {
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_AFIO_CLK_ENABLE();
    __HAL_AFIO_REMAP_USART1_DISABLE();
    // PA10 and PA9 floating inputs. Do not apply a pull-up to the speaker.
    GPIOA->CRH = (GPIOA->CRH & ~0xff0UL) | 0x440UL;
    if (HAL_RCC_GetPCLK2Freq() != 72000000UL ||
        (RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_PLL ||
        !(RCC->CFGR & RCC_CFGR_PLLSRC)) return false;

    __HAL_RCC_DMA1_CLK_ENABLE();
    __HAL_RCC_USART1_CLK_ENABLE();
    __HAL_RCC_USART1_FORCE_RESET();
    __HAL_RCC_USART1_RELEASE_RESET();
    USART1->BRR = 72000000UL / 3000000UL;  // 0x18, oversampling by 16
    USART1->CR2 = 0;
    USART1->CR3 = USART_CR3_DMAR;
    startRx();
    USART1->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE;
    return true;
  }

  // -1 = no data, -2 = lost or invalid data. DMA runs even during a TX burst.
  int read() {
    const uint32_t flags = DMA1->ISR;
    constexpr uint32_t boundaries = DMA_ISR_HTIF5 | DMA_ISR_TCIF5;
    if ((USART1->SR & errors) || (flags & DMA_ISR_TEIF5) ||
        (flags & boundaries) == boundaries) {
      startRx();
      return -2;
    }
    if (flags & boundaries) DMA1->IFCR = flags & boundaries;
    const uint16_t head = (sizeof(rx) - DMA1_Channel5->CNDTR) & mask;
    // Track unread data even when the loop is polling often enough to
    // clear both DMA boundary flags separately. A wrapped head alone
    // cannot distinguish a full queue from an empty one.
    const uint16_t arrived = (head - lastHead) & mask;
    lastHead = head;
    unread += arrived;
    if (unread >= sizeof(rx)) {
      startRx();
      return -2;
    }
    if (!unread) return -1;
    __DMB();
    uint8_t value = rx[tail];
    tail = (tail + 1) & mask;
    --unread;
    return value;
  }

  bool send(const char *command, bool paceShell = false) {
    // A low RX line, unsolicited bytes and hardware errors all veto a send.
    if (!(GPIOA->IDR & GPIO_PIN_10) || read() != -1) return false;
    // USART already idles high. PA9 alternate-function push-pull, 50 MHz.
    GPIOA->CRH = (GPIOA->CRH & ~0xf0UL) | 0xb0UL;
    delayMicroseconds(4);
    bool ok = true;
    while (*command) {
      if (!waitFor(USART_SR_TXE)) {
        ok = false;
        break;
      }
      USART1->DR = static_cast<uint8_t>(*command++);
      // Give the interactive line editor time between characters. Keep
      // PA9 driven and RX DMA running. ATS frames stay contiguous.
      if (paceShell && *command) {
        if (!waitFor(USART_SR_TC)) {
          ok = false;
          break;
        }
        delayMicroseconds(80);
      }
    }
    // TC includes the final stop bit. Release TX even on a local timeout.
    ok = waitFor(USART_SR_TC) && ok;
    GPIOA->CRH = (GPIOA->CRH & ~0xf0UL) | 0x40UL;
    return ok;
  }

 private:
  static constexpr uint32_t errors = USART_SR_PE | USART_SR_FE | USART_SR_NE | USART_SR_ORE;
  // A single recorded factory-entry burst was 281 bytes. Allow several
  // such bursts while the parser checks the console and warning strings.
  static constexpr uint16_t capacity = 4096, mask = capacity - 1;
  static_assert((capacity & mask) == 0, "DMA size must be a power of two");
  volatile uint8_t rx[capacity] = {};
  uint16_t tail = 0, lastHead = 0, unread = 0;

  void startRx() {
    DMA1_Channel5->CCR = 0;
    (void)USART1->SR;
    (void)USART1->DR;
    DMA1->IFCR = DMA_IFCR_CGIF5;
    tail = lastHead = unread = 0;
    DMA1_Channel5->CPAR = reinterpret_cast<uintptr_t>(&USART1->DR);
    DMA1_Channel5->CMAR = reinterpret_cast<uintptr_t>(rx);
    DMA1_Channel5->CNDTR = sizeof(rx);
    DMA1_Channel5->CCR = DMA_CCR_MINC | DMA_CCR_CIRC | DMA_CCR_PL_1 | DMA_CCR_EN;
  }

  static bool waitFor(uint32_t flag) {
    const uint32_t start = micros();
    while (!(USART1->SR & flag)) {
      if (micros() - start >= 1000) return false;
    }
    return true;
  }
};
