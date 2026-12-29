// Exercise the actual BluePillLink code against a simulated DMA producer.
#include <cassert>
#include <cstring>
#include <iostream>
#include "BluePillLink.h"

static BluePillLink linkUnderTest;
static uint32_t cap;
static void clearFlags() {
  if (dma.IFCR & DMA_IFCR_CGIF5) dma.ISR=0;
  else dma.ISR &= ~dma.IFCR;
  dma.IFCR=0;
}
static int consume() {
  int v=linkUnderTest.read();
  clearFlags();
  return v;
}
static void put(unsigned length, unsigned first=0) {
  auto *buffer=reinterpret_cast<volatile uint8_t*>(channel.CMAR);
  for(unsigned i=0;i<length;++i) {
    // The v3 comparison needs only CNDTR and the flag state.
    if (cap>256) buffer[cap-channel.CNDTR]=uint8_t(first+i);
    --channel.CNDTR;
    if (channel.CNDTR==cap/2) dma.ISR|=DMA_ISR_HTIF5;
    if (!channel.CNDTR) {
      dma.ISR|=DMA_ISR_TCIF5;
      channel.CNDTR=cap;
    }
  }
}
int main() {
  assert(!linkUnderTest.begin()); // invalid clock
  clockReg.CFGR=RCC_CFGR_SWS_PLL|RCC_CFGR_PLLSRC;
  assert(linkUnderTest.begin());
  clearFlags();
  cap=channel.CNDTR;
  assert(usart.BRR==24 && consume()==-1);
  put(281);
  if (cap==256) {
    assert(consume()==-2);
    std::cout<<"v3 reproduced RX loss if unserviced for the whole 281-byte burst\n";
    return 0;
  }
  assert(cap==4096);
  for(unsigned i=0;i<281;++i) assert(consume()==(int)(i%256));
  assert(consume()==-1);
  for(unsigned n=0;n<400;++n) {
    unsigned length=(n*521)%2000+1;
    put(length,n);
    for(unsigned j=0;j<length;++j) assert(consume()==(int)((j+n)%256));
    assert(consume()==-1);
  }
  put(cap);
  assert(consume()==-2 && consume()==-1);
  // Overrun while polling often enough to clear each boundary separately.
  put(1800); assert(consume()==0);
  put(1800); assert(consume()==1);
  put(500); assert(consume()==-2 && consume()==-1);
  put(1,42); assert(consume()==42);
  dma.ISR=DMA_ISR_TEIF5; assert(consume()==-2);
  for(auto fault:{USART_SR_ORE,USART_SR_FE,USART_SR_NE,USART_SR_PE}){
    usart.SR=fault; assert(consume()==-2); usart.SR=0;
    assert(consume()==-1);
  }
  assert(!linkUnderTest.send("x")); // PA10 low
  gpio.IDR=GPIO_PIN_10;
  assert(!linkUnderTest.send("x") && (gpio.CRH&0xf0)==0x40); // timeout
  usart.SR=USART_SR_TXE|USART_SR_TC;
  assert(linkUnderTest.send("x") && usart.DR=='x' && (gpio.CRH&0xf0)==0x40);
  for (const char *cmd: {"user get_ver","app input 0x40001f","TL_DUT_SW_VER",
                         "TL_EXIT_SPK_BYPASS","TL_SPK_BYPASS","\b","\r"}) {
    const bool paced=cmd[0]=='u' || cmd[0]=='a';
    delayedUs=0;
    assert(linkUnderTest.send(cmd,paced));
    assert(delayedUs==4+(paced ? 80*(std::strlen(cmd)-1) : 0));
    assert((gpio.CRH&0xf0)==0x40);
  }
  usart.SR=USART_SR_TXE;
  assert(!linkUnderTest.send("user get_ver",true));
  assert(usart.DR=='u' && (gpio.CRH&0xf0)==0x40);
  std::cout<<"OK: shell pacing, uninterrupted ATS writes, TX release on pacing timeout\n";
  std::cout<<"OK: 281-byte burst, 400 variable bursts, DMA wrap, two overrun cases, RX errors and TX release\n";
}
