// Native replay of the Arduino control logic, no COM port or GPIO access.
// Fixed protocol fixtures only. No private captures are needed.
#include "../../dongle/JBLibre/Control.h"
#include <algorithm>
#include <cassert>
#include <deque>
#include <iostream>
#include <string>
#include <vector>

using Result = Flip7Control::Result;
using Fault = Flip7Control::Fault;
using Frames = std::vector<std::string>;
const std::string ver = "TL_DUT_SW_VER", normal = "TL_EXIT_SPK_BYPASS", toggle = "TL_SPK_BYPASS";
std::string versionReply, normalReply, toggleReply;

struct Rig {
  uint32_t now = 0;
  Flip7Control control;
  std::deque<int> rx;
  Frames sent;
  int failAt = 0;

  explicit Rig(bool versionOnly = false, bool automatic = false) : control(versionOnly, automatic) {}
  int read() {
    if (rx.empty()) return -1;
    int c = rx.front();
    rx.pop_front();
    return c;
  }
  bool send(const char *cmd, bool paceShell = false) {
    sent.emplace_back(cmd);
    assert(paceShell == (sent.back()=="user get_ver" || sent.back()=="app input 0x40001f"));
    return static_cast<int>(sent.size()) != failAt;
  }
  void step(uint32_t ms, bool down = false) {
    now += ms;
    control.tick(now, down, *this);
  }
  void time(uint32_t ms, bool down = false) {
    while (ms--) step(1, down);
  }
  void feed(const std::string &bytes) {
    for (unsigned char c : bytes) rx.push_back(c);
    step(1);
  }
  void press(bool hold = true) {
    time(650);
    time(hold ? 1800 : 100, true);
    time(31);
    assert(control.busy());
    time(249);
  }
  void request(bool hold = true) {
    const size_t before = sent.size();
    press(hold);
    assert(sent.size() == before);
    step(1);
    assert(sent.size() == before+1 && sent.back() == ver);
  }
  void answer(const std::string &data) {
    const auto n = sent.size();
    time(30);
    feed(data);
    time(69);
    assert(sent.size() == n && control.busy());
    step(1);
  }
  void expectPulses(int expected) const {
    assert(!control.busy());
    int count = 0;
    bool previous = false;
    for (uint32_t t = 0; t < 2000; ++t) {
      const bool on = control.led(t);
      if (on && !previous) ++count;
      assert(on == control.led(t+2000));
      previous = on;
    }
    assert(!previous && count == expected);
  }
  void error(const Frames &expected) {
    time(5000);
    assert(sent == expected && control.result() == Result::Error && !control.busy());
    const auto code = control.fault();
    int fast = 0, slow = 0;
    bool old = false;
    for (uint32_t t = 0; t < 4000; ++t) {
      bool on = Flip7Control::errorLed(t,code);
      if (on && !old) ++(t < 1000 ? fast : slow);
      old = on;
      assert(control.led(now+t) == control.led(now+t+4000));
    }
    assert(fast == 3 && slow == static_cast<int>(code));
  }
};

// 0.7.0.4 framing follows the observed session. Other replies are synthetic.
const std::string query = "user get_ver", key = "app input 0x40001f";
const Frames codes{"00070004", "00070102", "00070200", "00070600", "00070801"};
std::string code, factory, shellVersion;
const std::string normalLog = "TX:01 03 14 02 00 0\n";

void startConsole(Rig &r, bool bypass = true) {
  size_t count = r.sent.size();
  r.press(bypass);
  r.feed(normalLog);
  r.time(44);
  assert(r.sent.size()==count);
  r.step(1);
  assert(r.sent.size()==count+1 && r.sent.back()=="\b");
}

void echoLine(Rig &r, const std::string &s) {
  assert(r.sent.back() == s);
  size_t count = r.sent.size();
  r.feed(s);
  r.time(17);
  assert(r.sent.size() == count);
  r.step(1);
  assert(r.sent.back() == "\r");
}

void identify(Rig &r, bool bypass = true) {
  startConsole(r,bypass);
  r.time(40);
  echoLine(r, query);
}

void shellReply(Rig &r, const std::string &response = shellVersion) {
  for (char c : response) r.feed(std::string(1,c));
  r.time(44);
  assert(r.sent.back() == "\r");
  r.step(1);
  assert(r.sent.back() == key);
}

void expectStop(Rig &r) {
  const Frames before = r.sent;
  r.error(before);
}

// A received BS-space-BS only proves that one buffered character was
// erased. Demand silence at the end and never transmit a cleanup CR.
void clean(Rig &r, size_t count) {
  for (size_t i=0; i<count; ++i) {
    const size_t n=r.sent.size();
    assert(r.sent.back() == "\b");
    r.feed("\b"); r.feed(" "); r.feed("\b"); r.time(5);
    assert(r.sent.size()==n);
    r.step(1);
    assert(r.sent.size()==n+1 && r.sent.back()=="\b");
  }
  const auto before = r.sent.size();
  r.time(20);
  assert(r.sent.size()==before+1 && r.sent.back()=="\b");
  r.time(19);
  assert(r.sent.back() == "\b");
  r.step(1);
  assert(r.sent.back() == query);
}

void recovery() {
  for (size_t count = 0; count<query.size(); ++count) {
    Rig r(false,true);
    startConsole(r); r.time(40);
    r.feed(query.substr(0,count)+normalLog);
    r.time(79); assert(r.sent.back()==query);
    r.step(1);
    clean(r,count);
    echoLine(r,query);
    r.feed(shellVersion); r.time(79);
    assert(r.sent.back()=="\r"); r.step(1);
    echoLine(r,key); r.feed(factory); r.time(250);
    r.answer(versionReply); r.answer(normalReply); r.answer(toggleReply);
    assert(r.control.result() == Result::BypassAck);
    assert(std::count(r.sent.begin(),r.sent.end(),key)==1);
    assert(std::count(r.sent.begin(),r.sent.end(),toggle)==1);
  }
  {
    Rig r(false,true); startConsole(r); r.time(40);
    r.feed(query.substr(0,6)+normalLog+query.substr(6)); r.time(80); clean(r,12);
    r.feed(query.substr(0,6)+normalLog); expectStop(r); // never retry indefinitely
    assert(r.control.fault()==Fault::Shell);
  }
  {
    Rig r(false,true); startConsole(r); r.time(40);
    r.feed(query.substr(0,6)+normalLog); r.time(80);
    for (int i=0; i<12; ++i) {r.feed("\b \b"); r.time(6);}
    r.feed("\b \b"); expectStop(r);
    assert(std::count(r.sent.begin(),r.sent.end(),"\r")==0);
  }
  {
    Rig r(false,true); identify(r); shellReply(r);
    r.feed(key.substr(0,13)+normalLog); r.time(80);
    clean(r,13);
    assert(std::count(r.sent.begin(),r.sent.end(),"\r")==1);
    echoLine(r,query);
    r.feed(shellVersion); r.time(80); echoLine(r,key); r.feed(factory); r.time(250);
    r.answer(versionReply); r.answer(normalReply); r.answer(toggleReply);
    assert(r.control.result()==Result::BypassAck);
    assert(std::count(r.sent.begin(),r.sent.end(),toggle)==1);
    assert(std::count(r.sent.begin(),r.sent.end(),"\r")==3);
  }
  for (unsigned delay : {0U,200U}) {
    Rig r(true,true); r.press(); r.time(651);
    assert(r.sent==Frames{ver});
    r.feed(ver); r.time(delay); r.feed(normalLog);
    r.time(45); clean(r,13);
    echoLine(r,query); shellReply(r); echoLine(r,key);
    r.feed(factory); r.time(250);
    r.answer(versionReply);
    assert(r.control.result()==Result::VersionOK);
    assert(std::count(r.sent.begin(),r.sent.end(),key)==1);
  }
  {
    Rig r(false,true); r.press(); r.time(651); r.feed(ver);
    r.time(5000);
    assert(r.sent==Frames{ver} && r.control.fault()==Fault::ATS);
  }
  {
    Rig r(false,true); r.press(); r.rx.push_back(-2); r.step(1);
    r.time(1100); assert(r.sent.empty());
    r.feed(normalLog); r.time(45); assert(r.sent==Frames{"\b"});
    r.rx.push_back(-2); r.step(1); r.error({"\b"});
  }
  {
    Rig r(false,true); r.press(); r.time(651); r.answer(versionReply);
    r.answer(normalReply); r.answer(toggleReply);
    r.request(false); // fast, freshly confirmed ATS
    r.answer(versionReply); r.answer(normalReply);
    r.time(16000); r.press(false); r.time(650);
    assert(r.sent.back()==normal); r.step(1); assert(r.sent.back()==ver);
  }
  for (const auto &warn : Frames{"USB water status is:  1","water   leak","WARNING active is 1","ota running","key disable in ota"}) {
    Rig r(false,true); r.press(); r.feed(warn); r.error({});
    assert(r.control.fault()==Fault::Link);
  }
  std::cout << "OK: interrupted lines, bounded cleanup, late logs, fast restore, warnings and stage LEDs\n";
}

// Model the console's actual editable string separately from what the
// dongle hears. Every CR below must submit one complete, intended line.
enum class Loss { Tail, EchoTail, Middle, EchoMiddle, Split, OldLine };
void firstGesture(bool only, bool hold, const std::string &target, size_t cut, Loss loss, unsigned interval=0) {
  Rig r(only,true);
  std::string line = loss==Loss::OldLine ? key.substr(0,cut) : "";
  unsigned erases=0, commits=0, verified=0;
  bool injected=false, missedBS=false;
  size_t tx=0;
  r.press(hold);
  r.feed(normalLog);
  for (unsigned ms=0; ms<3600 && r.control.busy(); ++ms) {
    if (interval && ms && ms%interval==0 && !commits)
      for (unsigned char c:normalLog) r.rx.push_back(c);
    if (tx==r.sent.size()) { r.step(1); continue; }
    std::string cmd=r.sent[tx++];
    if (cmd=="\b") {
      assert(!commits);
      if (line.empty()) { r.step(1); continue; }
      // One silent probe during erasure must not pass for "line empty".
      if (erases==(loss==Loss::OldLine ? 0U : 3U) && !missedBS) {
        missedBS=true; r.step(1); continue;
      }
      line.pop_back();
      ++erases;
      std::string reply="\b \b";
      if (erases==6) reply = hold ? reply+normalLog : normalLog+reply;
      r.feed(reply);
    } else if (cmd==query || cmd==key) {
      assert(line.empty() && !commits);
      if (cmd==key) assert(verified>0);
      line=cmd;
      std::string echo=cmd;
      if (cmd==target && !injected && loss!=Loss::OldLine) {
        injected=true;
        if (loss==Loss::Tail || loss==Loss::EchoTail) echo.resize(cut);
        if (loss==Loss::Middle || loss==Loss::EchoMiddle) echo.erase(cut,1);
        if (loss==Loss::Tail || loss==Loss::Middle) line=echo;
        if (loss==Loss::Split) echo.insert(cut,normalLog);
      }
      r.feed(echo);
    } else if (cmd=="\r") {
      assert(line==query || line==key);
      if (line==query) {
        ++verified;
        r.feed(shellVersion);
      } else {
        assert(++commits==1 && verified>0);
        r.feed(factory+std::string(295-factory.size(),'\n'));
      }
      line.clear();
    } else {
      assert(commits==1 && line.empty());
      if (cmd==ver) r.feed(versionReply);
      else if (cmd==normal && !only) r.feed(normalReply);
      else if (cmd==toggle && hold && !only) r.feed(toggleReply);
      else assert(false);
    }
  }
  assert(injected || loss==Loss::OldLine);
  if (!commits || r.control.result()==Result::Error) {
    std::cerr<<"Failure at "<<target<<" cut="<<cut<<" loss="<<int(loss)
             <<" period="<<interval<<" erases="<<erases<<" verified="<<verified
             <<" key CR="<<commits<<" fault="<<int(r.control.fault())<<"\n";
  }
  const bool precedingLog = loss==Loss::Split && !cut;
  assert(verified==(target==key && injected && !precedingLog ? 2U : 1U));
  assert(commits==1 && !r.control.busy());
  assert(std::count(r.sent.begin(),r.sent.end(),ver)==1);
  assert(std::count(r.sent.begin(),r.sent.end(),normal)==int(!only));
  assert(std::count(r.sent.begin(),r.sent.end(),toggle)==int(!only && hold));
  assert(r.control.result()==(only ? Result::VersionOK : hold ? Result::BypassAck : Result::NormalAck));
}

void firstGestureTests() {
  int cases=0;
  for (bool only:{false,true}) for (bool hold:{false,true}) {
    for (const auto &cmd:{query,key}) for (size_t n=0;n<cmd.size();++n)
      for (Loss loss:{Loss::Tail,Loss::EchoTail,Loss::Middle,Loss::EchoMiddle,Loss::Split}) {
        firstGesture(only,hold,cmd,n,loss);
        ++cases;
      }
    for (size_t n=1;n<=key.size();++n) {
      firstGesture(only,hold,key,n,Loss::OldLine);
      ++cases;
    }
  }
  // Sweep through and around the four observed normal log periods.
  for (unsigned interval=250;interval<=550;++interval) {
    for (const auto &cmd:{query,key}) for (size_t n=0;n<cmd.size();++n) {
      firstGesture(false,true,cmd,n,Loss::Tail,interval);
      firstGesture(false,true,cmd,n,Loss::EchoTail,interval);
      cases+=2;
    }
  }
  {
    Rig r(false,true); startConsole(r);
    for (size_t i=0;i<key.size();++i) { r.feed("\b \b"); r.time(6); }
    r.feed("\b \b"); expectStop(r);
    assert(std::count(r.sent.begin(),r.sent.end(),"\r")==0);
  }
  for (const auto &bad: Frames{"\b"+normalLog+" \b","\b \bwater leak","\b x","unexpected\n"}) {
    Rig r(false,true); identify(r); shellReply(r);
    r.feed(key.substr(0,6)); r.time(80);
    assert(r.sent.back()=="\b"); r.feed(bad); expectStop(r);
    assert(std::count(r.sent.begin(),r.sent.end(),"\r")==1);
  }
  for (bool badVersion:{false,true}) {
    Rig r(false,true); identify(r); shellReply(r);
    r.time(80); clean(r,6); echoLine(r,query);
    if (badVersion) r.feed("\r\nshell> ver=00070005\n");
    else { r.feed(shellVersion); r.time(80); assert(r.sent.back()==key); r.feed(key.substr(0,6)); }
    expectStop(r);
    assert(std::count(r.sent.begin(),r.sent.end(),"\r")==2);
  }
  std::cout<<"OK: "<<cases<<" single gestures, independent line editor, dropped bytes, stale lines, sixth erase plus log, rejected unsafe CR\n";
}

void interleavedLogs() {
  for (unsigned gap: {0U,1U,3U,17U}) {
    Rig r(false,true); startConsole(r); r.time(40);
    for (const auto &cmd:{query,key}) {
      assert(r.sent.back()==cmd);
      if (!gap) r.feed(cmd+normalLog);
      else { r.feed(cmd); r.time(gap-1); r.feed(normalLog); }
      r.time(44); assert(r.sent.back()==cmd); r.step(1);
      assert(r.sent.back()=="\r");
      if (cmd==query) { r.feed(shellVersion); r.time(45); }
    }
    r.feed(factory); r.time(250);
    r.answer(versionReply); r.answer(normalReply); r.answer(toggleReply);
    assert(r.sent==Frames({"\b","\b",query,"\r",key,"\r",ver,normal,toggle}));
  }
  // Recreate the length of the observed entry burst, not its private bytes.
  const auto burst = std::string(225,'x') + factory +
                     std::string(281-225-factory.size(),'\n');
  const std::string battery = "[battery:360] APP:1\r\n";
  for (bool only : {false,true}) for (bool hold : {false,true}) {
    for (size_t split=0;split<=burst.size();++split) {
      Rig r(only,true);
      startConsole(r,hold);
      r.feed(normalLog);
      r.time(44);
      assert(r.sent==Frames{"\b"});
      r.step(1);
      assert(r.sent==Frames({"\b","\b"}));
      r.time(20);
      assert(r.sent==Frames({"\b","\b","\b"}));
      r.time(20);
      r.feed(query+"\r\n"+battery);
      r.time(44); assert(r.sent.back()==query);
      r.step(1); assert(r.sent.back()=="\r");
      r.feed("\r\nshell> "+normalLog+battery+normalLog+shellVersion);
      r.time(48);
      assert(r.sent.back()==key);
      r.feed(key+"\r\n"+normalLog);
      r.time(44); assert(r.sent.back()==key);
      r.step(1); assert(r.sent.back()=="\r");
      r.feed(burst.substr(0,split));
      r.feed(burst.substr(split));
      r.time(260);
      assert(r.sent==Frames({"\b","\b","\b",query,"\r",key,"\r",ver}));
      r.answer(versionReply);
      if (only) {
        assert(r.control.result()==Result::VersionOK && r.sent.back()==ver);
      } else {
        assert(r.sent.back()==normal); r.answer(normalReply);
        if (hold) {assert(r.sent.back()==toggle); r.answer(toggleReply);}
        assert(r.control.result()==(hold?Result::BypassAck:Result::NormalAck));
      }
      assert(std::count(r.sent.begin(),r.sent.end(),key)==1);
      assert(std::count(r.sent.begin(),r.sent.end(),toggle)==int(hold && !only));
    }
  }
  for (const auto &tail : Frames{"?", "\nTX:01 ", "\r\n"+normalLog+"x",
          "\r\n"+normalLog+"water leak", "\r\nshell> \n",
          "\nTX:01 04\b\r\n", "\r\nTX:01 ver=00070004\n",
          "\nTX:01 "+std::string(250,'1')+"\n"}) {
    Rig r(false,true); identify(r); shellReply(r);
    r.feed(key+tail); expectStop(r);
    assert(r.sent.back()==key); // Never submit an ambiguous key echo.
  }
  for (const auto &bad : Frames{"\r\nver=00070005\n", "\nTX:01 ver=00070004\n",
          "\nFAIL\n", "\r\nshell> ver=00070004x\n", "\r\nwater leak\n"}) {
    Rig r(false,true); identify(r);
    r.feed(battery+bad+shellVersion); expectStop(r);
    assert(r.sent==Frames({"\b","\b",query,"\r"}));
  }
  {
    Rig r(false,true); startConsole(r);
    for(int i=0;i<3;i++){r.feed(normalLog);r.time(45);}
    r.error({"\b","\b","\b"});
  }
  {
    Rig r(false,true);
    r.time(180); r.time(80,true); r.time(32);
    assert(r.control.busy() && r.sent.empty());
    r.time(900); r.answer(versionReply); r.answer(normalReply);
    assert(r.sent==Frames({ver,normal}));
  }
  std::cout << "OK: 1128 mixed-log exchanges, 281-byte handoff, prompt and early tap, fail-closed input\n";
}

void cadence(unsigned interval, unsigned phase) {
  Rig r(true,true);
  r.time(650); r.time(100,true); r.time(31);
  size_t processed = 0;
  bool active = false;
  for (unsigned t = 0; t < 4800 && r.control.busy(); ++t) {
    std::string input;
    if (!active && t % interval == phase) input = normalLog;
    if (processed < r.sent.size()) {
      const auto &cmd = r.sent.at(processed++);
      if (cmd == query || cmd == key) input += cmd;
      else if (cmd == "\r" && r.sent[processed-2] == query) input += shellVersion;
      else if (cmd == "\r" && r.sent[processed-2] == key) {
        input += factory;
        active = true;
      } else if (cmd == ver && active) input += versionReply;
      else assert(cmd == "\b");
    }
    r.feed(input);
  }
  assert(r.sent == Frames({"\b","\b",query,"\r",key,"\r",ver}));
  assert(r.control.result() == Result::VersionOK);
}

void autoEntry() {
  for (const auto &line : Frames{"1", "455", "464", "99999"}) {
    for (const auto &prompt : Frames{"", "SHELL>", "shell>    ", "uart:~$ "}) {
      Rig r(false,true); identify(r);
      shellReply(r,"\n"+prompt+" VER\t= "+code+"  \r\n");
      echoLine(r,key);
      r.feed("[main_input_event_handle : "+line+" ]\tFactory  ATS mode \r\n");
      r.time(250);
      assert(r.sent.back()==ver);
      r.answer(versionReply); r.answer(normalReply); r.answer(toggleReply);
      assert(r.control.result()==Result::BypassAck);
    }
  }
  for (const auto &bad : Frames{shellVersion+shellVersion, "\nshell> ver = "+code+"x\n",
                                "\nTX:01 ver = "+code+"\n", "\nother>ver="+code+"\n"}) {
    Rig r(false,true); identify(r); r.feed(bad); expectStop(r);
  }
  for (unsigned interval : {273U,437U,467U,508U})
    for (unsigned phase = 0; phase < interval; ++phase) cadence(interval,phase);
  for (bool only : {true,false}) for (bool bypass : {true,false}) {
    Rig r(only,true);
    r.now = UINT32_MAX - (bypass ? 2750U : 1090U);
    identify(r,bypass);
    shellReply(r,bypass ? shellVersion+normalLog : "\r\r\nver="+code+"\r\nshell> ");
    echoLine(r,key);
    r.feed("\r\nshell> [main_input:70] key 0x40001f\n");
    for (char c : factory) r.feed(std::string(1,c));
    r.feed("\r\n");
    r.time(249);
    assert(r.sent.back() == "\r");
    r.step(1);
    assert(r.sent == Frames({"\b","\b",query,"\r",key,"\r",ver}));
    r.answer(versionReply);
    if (only) {
      assert(r.sent.back() == ver && r.control.result() == Result::VersionOK);
      r.expectPulses(4);
    } else {
      assert(r.sent.back() == normal);
      r.answer(normalReply);
      if (bypass) {
        assert(r.sent.back() == toggle);
        r.answer(toggleReply);
        assert(r.control.result() == Result::BypassAck);
      } else assert(r.control.result() == Result::NormalAck);
    }
  }
  for (bool marker : {false,true}) {
    Rig r(false,true);
    r.press();
    if (marker) { r.feed("[battery:360] APP:1\r\n"); r.feed(factory); }
    r.time(marker ? 899 : 650);
    assert(r.sent.empty());
    r.step(1);
    assert(r.sent == Frames{ver});
    r.answer(versionReply);
    r.answer(normalReply);
    r.answer(toggleReply);
    assert(r.sent == Frames({ver,normal,toggle}));
  }
  for (const auto &warning : Frames{"water leak","usb water status is: 1","DFU mode",
                "warning active is: 1","wanring active is: 1","warning active is 1","wanring active is 1"}) {
    Rig r(false,true); r.press();
    for (char c : warning) r.feed(std::string(1,c));
    r.error({});
  }
  {
    Rig r(false,true); r.press();
    for(int i=0;i<44;++i){r.feed("log");r.time(100);}
    r.error({});
  }
  for (const auto &stale : Frames{"\b","\b ","\b \b\b","FAIL\r\n"}) {
    Rig r(false,true); startConsole(r); r.feed(stale); r.error({"\b"});
  }
  for (const auto &bad : Frames{"", "\r\nver=00070005\n", "\nver=000700040\n", "ver=00070004",
                                "\r\nver=00070004", "\npretend ver=00070004\n",
                                shellVersion+"water leak", "\nver=00070004junk\n", std::string(120,'A')}) {
    Rig r(false,true); identify(r); r.feed(bad); expectStop(r);
  }
  for (const auto &cmd : {query,key}) {
    for (size_t n=0; n<=cmd.size(); ++n) {
      Rig r(false,true);
      if (cmd == key) { identify(r); shellReply(r); }
      else { startConsole(r); r.time(40); }
      assert(r.sent.back() == cmd);
      r.feed(cmd.substr(0,n) + "?");
      expectStop(r);
    }
  }
  for (const auto &bad : Frames{"", "factory ats mode", factory+" water leak",
          "[main_input_event_handle:] factory ats mode",
          "[main_input_event_handle:45x] factory ats mode",
          "[main_input_event_handle:123456] factory ats mode",
          "[other_event_handle:455] factory ats mode",
          factory+" disabled",
                                factory+" DFU mode", factory+" usb water status is: 1"}) {
    Rig r(false,true); identify(r); shellReply(r); echoLine(r,key); r.feed(bad);
    expectStop(r);
  }
  for (const auto &bad : Frames{"", ver, "TL_DUT_SW_VER=BT:00070005\r\n", versionReply+"!"}) {
    Rig r(false,true); identify(r); shellReply(r); echoLine(r,key);
    r.feed(factory); r.time(250);
    assert(r.sent.back() == ver);
    r.feed(bad);
    expectStop(r);
  }
  std::cout << "OK: 1685 log timings, observed shell framing, echo checks, marker, version, fault stops\n";
}

// Recreate the lengths and host arrival gaps from the v5.2 normal-mode
// session. The payloads here are synthetic. Only the sizes were recorded.
enum class Window { QueryEcho, KeyEcho, AfterVersion };

void disturb(Rig &r, Window window, const std::string &prefix) {
  const unsigned length = window==Window::QueryEcho ? 84 : 24;
  const unsigned gap = window==Window::QueryEcho ? 4 : window==Window::KeyEcho ? 14 : 22;
  assert(prefix.size()+1 < length);
  r.time(gap-1);
  r.feed(prefix+std::string(length-1-prefix.size(),'1')+"\n");
  while (!r.rx.empty()) r.step(0);
}

void atWindow(Rig &r, Window window, bool hold) {
  startConsole(r,hold);
  r.time(40);
  if (window==Window::QueryEcho) { r.feed(query); return; }
  echoLine(r,query);
  if (window==Window::AfterVersion) { r.feed(shellVersion); return; }
  shellReply(r); r.feed(key);
}

void finishGesture(Rig &r, bool only, bool hold) {
  assert(r.sent.back()=="\r");
  r.feed(factory+"\n"); r.time(250);
  assert(r.sent.back()==ver);
  r.answer(versionReply);
  if (!only) {
    assert(r.sent.back()==normal); r.answer(normalReply);
    if (hold) { assert(r.sent.back()==toggle); r.answer(toggleReply); }
  }
  assert(r.control.result()==(only ? Result::VersionOK : hold ? Result::BypassAck : Result::NormalAck));
  assert(std::count(r.sent.begin(),r.sent.end(),ver)==1);
  assert(std::count(r.sent.begin(),r.sent.end(),normal)==int(!only));
  assert(std::count(r.sent.begin(),r.sent.end(),toggle)==int(!only && hold));
}

void backgroundBursts() {
  const Window windows[] = {Window::QueryEcho, Window::KeyEcho, Window::AfterVersion};
  for (auto w : windows) for (bool only : {false,true}) for (bool hold : {false,true}) {
    for (const auto &prefix : Frames{"<CT-I> CRC ", "<md>pcm:2 in:", "NTC_ADC=", "le_afh_map: "}) {
      Rig r(only,true); atWindow(r,w,hold);
      disturb(r,w,prefix);
      const auto n=r.sent.size();
      r.time(44); assert(r.sent.size()==n && r.control.busy());
      r.step(1);
      if (w==Window::QueryEcho) {assert(r.sent.back()=="\r"); shellReply(r);}
      if (w!=Window::KeyEcho) echoLine(r,key);
      finishGesture(r,only,hold);
      assert(std::count(r.sent.begin(),r.sent.end(),"\r")==2);
    }
    for (const auto &prefix : Frames{"other ", "[meter:721] value="}) {
      Rig r(only,true); atWindow(r,w,hold);
      disturb(r,w,prefix);
      const auto n=r.sent.size();
      r.time(79); assert(r.sent.size()==n && r.control.busy());
      r.step(1);
      assert(r.sent.back()=="\b");
      clean(r,w==Window::QueryEcho ? query.size() : w==Window::KeyEcho ? key.size() : 0);
      echoLine(r,query); r.feed(shellVersion); r.time(80);
      echoLine(r,key);
      finishGesture(r,only,hold);
      assert(std::count(r.sent.begin(),r.sent.end(),"\r")== (w==Window::QueryEcho ? 2 : 3));
    }
  }
  for (const auto &bad : Frames{"other 3 ver=00070004\n","[meter:3] shell> x\n",
      "[meter:3] water leak\n","other 3 app input 0x40001f\n","[meter:3] ERROR 6\n",
      "other 2\b \b\n","other 0","FAIL 1\n","junk\n","other 123\nver=00070004\n"}) {
    Rig r(false,true); atWindow(r,Window::KeyEcho,true);
    r.feed(bad); expectStop(r);
    assert(r.sent.back()==key);
  }
  {
    // A complete echoed line must actually be erased before retyping it.
    Rig r(false,true); atWindow(r,Window::KeyEcho,true);
    disturb(r,Window::KeyEcho,"other "); r.time(80);
    assert(r.sent.back()=="\b"); r.feed("\b \b"); r.time(6);
    r.time(60); expectStop(r);
    assert(std::count(r.sent.begin(),r.sent.end(),query)==1);
  }
  {
    Rig r(false,true); atWindow(r,Window::KeyEcho,true);
    disturb(r,Window::KeyEcho,"other "); r.time(80);
    clean(r,key.size()); echoLine(r,query);
    r.feed("\nver="+(code==codes.front()?codes.back():codes.front())+"\n");
    expectStop(r);
    assert(r.control.fault()==Fault::Firmware);
    assert(std::count(r.sent.begin(),r.sent.end(),key)==1);
  }
  {
    Rig r(false,true); atWindow(r,Window::AfterVersion,true);
    disturb(r,Window::AfterVersion,"other "); r.time(80);
    clean(r,0); echoLine(r,query); r.feed(shellVersion);
    disturb(r,Window::AfterVersion,"other "); expectStop(r);
    assert(r.sent.back()=="\r");
    assert(std::count(r.sent.begin(),r.sent.end(),query)==2);
  }
  std::cout<<"OK: 4/14/22 ms collisions, exact erasures, fresh version check, bounded retries and hard stops\n";
}

void replay() {
  shellVersion = "\r\nshell> ver="+code+"\n";
  const std::string line = code=="00070004" ? "455" : code=="00070200" ? "464" : "513";
  factory = "[main_input_event_handle:"+line+"] factory ats mode";
  versionReply="TL_DUT_SW_VER=BT:"+code+"\r\n";
  normalReply="TL_EXIT_SPK_BYPASS=SUCCESS\r\n";
  toggleReply="TL_SPK_BYPASS=SUCCESS\r\n";
  backgroundBursts();
  autoEntry();
  recovery();
  firstGestureTests();
  interleavedLogs();
  const Frames tap = {ver, normal}, hold = {ver, normal, toggle};
  for (uint32_t start : {0U, UINT32_MAX-2450U, UINT32_MAX-2730U}) {
    Rig r;
    r.now = start;
    r.expectPulses(1);
    r.request();
    for (char c : versionReply) r.feed(std::string(1, c));
    r.time(70);
    r.answer(normalReply);
    r.answer(toggleReply);
    assert(r.sent == hold && r.control.result() == Result::BypassAck);
    for (uint32_t t = 0; t < 2000; ++t) assert(r.control.led(t));
    r.request(false);
    r.answer(versionReply);
    r.answer(normalReply);
    assert(r.control.result() == Result::NormalAck);
    r.expectPulses(2);
    assert(r.sent == Frames({ver,normal,toggle,ver,normal}));
    r.feed("factory ats mode\n");
    assert(r.control.result() == Result::Unknown);
    r.expectPulses(1);
  }
  for (bool longPress : {true,false}) {
    Rig r(true);
    r.request(longPress);
    r.answer(versionReply);
    assert(r.control.result() == Result::VersionOK && r.sent == Frames{ver});
    r.expectPulses(4);
  }
  {
    Rig r;
    r.time(9000, true); r.time(900);
    for (int i=0; i<10; ++i) { r.time(12,true); r.time(7); }
    r.time(1000);
    assert(r.sent.empty());
    r.time(6500, true); r.time(35);
    r.error({});
  }
  {
    Rig r;
    r.press();
    r.feed("usb water status is: 1");
    r.error({});
  }
  for (const auto &bad : Frames{ver, "water leak", "DFU mode, wait", "TL_DUT_SW_VER=BT:00070005\r\n",
                               "TL_DUT_SW_VER=BT:00070004\n", versionReply+"!", versionReply+versionReply}) {
    Rig r;
    r.request(); r.feed(bad); r.error({ver});
  }
  for (int stage = 1; stage <= 3; ++stage) {
    for (int fault = 0; fault < 6; ++fault) {
      Rig r;
      if (fault == 0) r.failAt = stage;
      r.request();
      if (stage >= 2) r.answer(versionReply);
      if (stage >= 3) r.answer(normalReply);
      const std::string &reply = stage == 1 ? versionReply : stage == 2 ? normalReply : toggleReply;
      if (fault == 1) r.feed(reply.substr(0,reply.size()-1));
      if (fault == 2) { r.rx.push_back(-2); r.step(1); }
      if (fault == 3) { r.feed(reply); r.step(50); r.feed("unexpected"); }
      if (fault == 4) { r.step(2700); r.feed(reply); }
      if (fault == 5) r.feed("FAIL\r\n");
      r.error(Frames(hold.begin(), hold.begin()+stage));
      assert(r.control.fault()==(stage == 1 ? Fault::ATS : Fault::Audio));
    }
  }
  {
    Rig r;
    r.request(false);
    r.answer(versionReply);
    r.answer(normalReply);
    r.time(80); r.time(3000,true); r.time(800);
    assert(r.sent == tap && r.control.result() == Result::NormalAck);
  }
  {
    Rig r;
    r.request();
    r.answer(versionReply);
    r.answer(normalReply);
    r.time(4000,true); // missing toggle ACK, held during timeout
    r.time(900);
    r.error(hold);
    r.request(false); // explicit recovery, no second toggle
    r.answer(versionReply);
    r.answer(normalReply);
    assert(r.sent == Frames({ver,normal,toggle,ver,normal}));
    assert(r.control.result() == Result::NormalAck);
  }
  std::cout << "OK: recorded replies, LED patterns, tap/hold, version-only, rollover, debounce, silence, errors, no retries\n";
}

void bootSelection() {
  // Synthetic wire codes only. None is a statement about released firmware.
  for (const auto &sample:Frames{"00050600","01000100","001a0b2c","12345678"}) {
    Rig strict(true,true); identify(strict);
    strict.feed("\nver="+sample+"\n");
    expectStop(strict);
    assert(strict.control.fault()==Fault::Firmware);
    Rig opt(true,true); opt.time(2600,true); opt.time(240);
    identify(opt); shellReply(opt,"\nver="+sample+"\n"); echoLine(opt,key);
    opt.feed(factory); opt.time(250); opt.answer("TL_DUT_SW_VER=BT:"+sample+"\r\n");
    assert(opt.control.result()==Result::VersionOK);
    assert(opt.sent==Frames({"\b","\b",query,"\r",key,"\r",ver}));
  }
  for (uint32_t duration : {1U,1999U,2000U,3500U,4999U,5000U,9000U}) {
    Rig r;
    r.now=UINT32_MAX-1200;
    r.step(1,true); r.step(duration-1,true); r.step(1);
    const bool selected=duration>=2000 && duration<5000;
    assert(r.control.anyVersion()==selected);
    r.time(1000);
    assert(r.sent.empty());
    r.expectPulses(selected?5:1);
    r.request(false);
    r.feed("TL_DUT_SW_VER=BT:0005090A\r\n"); r.time(70);
    if (!selected) {r.error({ver}); continue;}
    assert(r.sent==Frames({ver,normal}));
    r.answer(normalReply); r.request(false); r.answer("TL_DUT_SW_VER=BT:00080000\r\n");
    r.answer(normalReply);
    assert(r.control.result()==Result::NormalAck);
  }
  for (bool only:{true,false}) for (bool mismatch:{true,false}) {
    Rig r(only,true);
    r.time(2800,true); r.time(150);
    assert(r.sent.empty() && r.control.anyVersion());
    identify(r); shellReply(r,"\nver=0005090a\n");
    echoLine(r,key); r.feed(factory); r.time(250);
    assert(r.sent.back()==ver);
    r.feed(mismatch?"TL_DUT_SW_VER=BT:00070004\r\n":"TL_DUT_SW_VER=BT:0005090A\r\n");
    r.time(70);
    if (mismatch) {
      assert(r.control.fault()==Fault::Firmware); expectStop(r);
    } else if (only) assert(r.control.result()==Result::VersionOK);
    else {r.answer(normalReply); r.answer(toggleReply); assert(r.control.result()==Result::BypassAck);}
  }
  for (const auto &bad:Frames{"00000000","FFFFFFFF","0007000","??","0007000z","000000001","00080000\r\nx"}) {
    Rig r; r.time(2500,true); r.time(300); r.request();
    r.feed("TL_DUT_SW_VER=BT:"+bad+"\r\n"); r.error({ver});
  }
  Rig ordinary; ordinary.time(200); ordinary.time(6200,true); ordinary.time(300);
  assert(ordinary.sent.empty() && !ordinary.control.anyVersion());
  std::cout<<"OK: boot-only Any version selection, held-button lockout, frame and mismatch checks\n";
}

int main() {
  Rig shared(true, true);
  for (const auto &build : codes) {
    code = build;
    std::cout << "Replaying " << code << "\n";
    replay();
    // One board can move between builds without a reset, even on the fast path.
    shared.press(false);
    shared.time(shared.sent.empty() ? 651 : 1);
    assert(shared.sent.back() == ver);
    shared.answer(versionReply);
    assert(shared.control.result()==Result::VersionOK);
    for (const auto &other : codes) {
      if (other == code) continue;
      Rig r(false,true); identify(r); shellReply(r); echoLine(r,key);
      r.feed(factory); r.time(250);
      r.feed("TL_DUT_SW_VER=BT:"+other+"\r\n");
      r.error({"\b","\b",query,"\r",key,"\r",ver});
      assert(r.control.fault()==Fault::Firmware);
      Rig retry(false,true); identify(retry); shellReply(retry);
      retry.time(80); clean(retry,6); echoLine(retry,query);
      retry.feed("\nver="+other+"\n");
      expectStop(retry);
      assert(retry.control.fault()==Fault::Firmware);
      assert(std::count(retry.sent.begin(),retry.sent.end(),key)==1);
    }
  }
  assert(shared.sent == Frames(codes.size(), ver));
  for (const auto &bad : Frames{"00070005","0007000", "000700040", "########","00070X04"}) {
    Rig r;
    r.request(); r.feed("TL_DUT_SW_VER=BT:"+bad+"\r\n"); r.error({ver});
    Rig shell(false,true); identify(shell); shell.feed("\nver="+bad+"\n");
    shell.error({"\b","\b",query,"\r"});
  }
  bootSelection();
  std::cout << "OK: one controller, five listed builds, cross-version refusal and invalid version fields\n";
}
