// Only on the native DMA test include path. No OS serial or USB access.
#pragma once
#include <cstdint>
#define ARDUINO_BLUEPILL_F103CB
struct F1Registers {
  uint32_t CRH=0, IDR=0, CFGR=0, ISR=0, IFCR=0, BRR=0, DR=0, SR=0;
  uint32_t CR1=0, CR2=0, CR3=0, CCR=0, CNDTR=0;
  uintptr_t CPAR=0, CMAR=0;
};
inline F1Registers gpio, clockReg, dma, channel, usart;
inline auto GPIOA=&gpio, RCC=&clockReg, DMA1=&dma, DMA1_Channel5=&channel, USART1=&usart;
inline void __HAL_RCC_GPIOA_CLK_ENABLE() {}
inline void __HAL_RCC_AFIO_CLK_ENABLE() {}
inline void __HAL_AFIO_REMAP_USART1_DISABLE() {}
inline void __HAL_RCC_DMA1_CLK_ENABLE() {}
inline void __HAL_RCC_USART1_CLK_ENABLE() {}
inline void __HAL_RCC_USART1_FORCE_RESET() {}
inline void __HAL_RCC_USART1_RELEASE_RESET() {}
inline void __DMB() {}
inline unsigned delayedUs=0;
inline void delayMicroseconds(unsigned us) { delayedUs+=us; }
inline uint32_t micros() { static uint32_t m=0; return ++m; }
inline uint32_t HAL_RCC_GetPCLK2Freq() { return 72000000; }
constexpr uint32_t RCC_CFGR_SWS=12, RCC_CFGR_SWS_PLL=8, RCC_CFGR_PLLSRC=65536;
constexpr uint32_t USART_CR3_DMAR=64, USART_CR1_UE=8192, USART_CR1_TE=8, USART_CR1_RE=4;
constexpr uint32_t USART_SR_PE=1, USART_SR_FE=2, USART_SR_NE=4, USART_SR_ORE=8, USART_SR_TC=64, USART_SR_TXE=128;
constexpr uint32_t DMA_ISR_HTIF5=4<<16, DMA_ISR_TCIF5=2<<16, DMA_ISR_TEIF5=8<<16, DMA_IFCR_CGIF5=1<<16;
constexpr uint32_t DMA_CCR_MINC=128, DMA_CCR_CIRC=32, DMA_CCR_PL_1=8192, DMA_CCR_EN=1;
constexpr uint32_t GPIO_PIN_10=1024;
