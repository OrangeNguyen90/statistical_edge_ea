#property strict
#property version "1.00"
#property description "Closed-bar MTF research observer. NO VALIDATED EDGE. No orders."
#include "../Include/MTFObserverCore.mqh"

enum ObserverMode { SIGNAL_ONLY=0, DEMO_AUTO_UNAVAILABLE=1, LIVE_AUTO_UNAVAILABLE=2 };
input ObserverMode InpMode=SIGNAL_ONLY;
input ENUM_TIMEFRAMES InpBase=PERIOD_M5;
input ENUM_TIMEFRAMES InpContext1=PERIOD_M15;
input ENUM_TIMEFRAMES InpContext2=PERIOD_H1;
input ENUM_TIMEFRAMES InpContext3=PERIOD_H4;
input ENUM_TIMEFRAMES InpContext4=PERIOD_D1;
input bool InpServerUTCOffsetVerified=false;
input int InpServerUTCOffsetMinutes=0;
input int InpMaxDelaySeconds=120;

ENUM_TIMEFRAMES frames[5];
datetime last_observed=0;
int journal=INVALID_HANDLE;
bool journal_failed=false;

string UTCText(datetime at) { return TimeToString(at,TIME_DATE|TIME_SECONDS)+"Z"; }
bool Supported(int s) { return s==60 || s==300 || s==900 || s==1800 || s==3600 || s==14400 || s==86400; }

void Block(const string reason)
{
   Comment("ICT MTF OBSERVER | SIGNAL ONLY\nNO VALIDATED EDGE / NO TRADE\nBLOCKED: ",reason);
}

int OnInit()
{
   if(InpMode!=SIGNAL_ONLY) { Print("Auto modes unavailable: evidence gates not satisfied"); return INIT_PARAMETERS_INCORRECT; }
   frames[0]=InpBase; frames[1]=InpContext1; frames[2]=InpContext2; frames[3]=InpContext3; frames[4]=InpContext4;
   for(int k=0;k<5;k++)
      if(!Supported(PeriodSeconds(frames[k])) || (k>0 && PeriodSeconds(frames[k])<=PeriodSeconds(frames[k-1])))
         return INIT_PARAMETERS_INCORRECT;
   if(InpMaxDelaySeconds<=0 || InpMaxDelaySeconds>=PeriodSeconds(InpBase) ||
      InpServerUTCOffsetMinutes < -720 || InpServerUTCOffsetMinutes > 840)
      return INIT_PARAMETERS_INCORRECT;
   string name=StringFormat("ICT_observer_%I64d_%I64u.csv",ChartID(),GetMicrosecondCount());
   if(FileIsExist(name)) { Print("Existing journal refused"); return INIT_FAILED; }
   journal=FileOpen(name,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
   if(journal==INVALID_HANDLE) return INIT_FAILED;
   if(FileWrite(journal,"contract","symbol","base","signal_utc","observed_utc","status","reason",
      "candidate_mask","context1","close1_utc","bias1","gaps1","context2","close2_utc","bias2","gaps2",
      "context3","close3_utc","bias3","gaps3","context4","close4_utc","bias4","gaps4","offset_minutes")==0)
   { FileClose(journal); journal=INVALID_HANDLE; return INIT_FAILED; }
   FileFlush(journal);
   Print("Observer journal: MQL5/Files/",name,"; contract=",OBSERVER_CONTRACT);
   if(!EventSetTimer(2)) { FileClose(journal); journal=INVALID_HANDLE; return INIT_FAILED; }
   Block("waiting_for_verified_closed_data");
   return INIT_SUCCEEDED;
}

bool ReadFrame(int k,datetime signal_utc,MqlRates &rates[],string &reason)
{
   if(!SeriesInfoInteger(_Symbol,frames[k],SERIES_SYNCHRONIZED))
   { reason="history_not_synchronized"; return false; }
   int n=(k==0)?21:20,seconds=PeriodSeconds(frames[k]);
   // Explicit last allowable OPEN, in server wall time; never use shift zero.
   datetime stop=signal_utc+InpServerUTCOffsetMinutes*60-seconds;
   ArraySetAsSeries(rates,false);
   if(CopyRates(_Symbol,frames[k],stop,n,rates)!=n)
   { reason="missing_closed_history"; return false; }
   for(int j=0;j<n;j++) rates[j].time-=InpServerUTCOffsetMinutes*60;
   return true;
}

void Observe()
{
   if(journal_failed) { Block("journal_failed_restart_and_review_required"); return; }
   if(!InpServerUTCOffsetVerified) { Block("server_UTC_offset_not_verified"); return; }
   if(!TerminalInfoInteger(TERMINAL_CONNECTED)) { Block("terminal_disconnected"); return; }
   // Tester clocks emulate server time; require separate UTC-normalized golden script.
   if(MQLInfoInteger(MQL_TESTER)) { Block("use_UTC_golden_script_for_engineering_parity"); return; }
   MqlTick tick;
   datetime now=TimeGMT();
   if(!SymbolInfoTick(_Symbol,tick) || tick.time<=0 || !MathIsValidNumber(tick.bid) ||
      !MathIsValidNumber(tick.ask) || tick.bid<=0 || tick.ask<tick.bid)
   { Block("invalid_tick"); return; }
   datetime tick_utc=tick.time-InpServerUTCOffsetMinutes*60;
   if(tick_utc>now+2 || now-tick_utc>InpMaxDelaySeconds)
   { Block("stale_tick_or_UTC_offset_mismatch"); return; }
   if(!SeriesInfoInteger(_Symbol,InpBase,SERIES_SYNCHRONIZED)) { Block("base_not_synchronized"); return; }
   datetime current=iTime(_Symbol,InpBase,0);
   datetime signal=current-InpServerUTCOffsetMinutes*60;
   if(current<=0 || signal>now || now-signal>InpMaxDelaySeconds)
   { Block("base_close_missing_or_observation_delayed"); return; }
   if(signal==last_observed) return;
   if(signal<last_observed) { Block("clock_moved_backwards"); return; }
   int masks[5],bias[5],gaps[5]; datetime available[5];
   ArrayInitialize(masks,0); ArrayInitialize(bias,0); ArrayInitialize(gaps,0); ArrayInitialize(available,0);
   string reason="",status="OBSERVED";
   for(int k=0;k<5;k++)
   {
      MqlRates rates[];
      if(!ReadFrame(k,signal,rates,reason) ||
         !ObserverFrame(rates,PeriodSeconds(frames[k]),signal,k==0,masks[k],bias[k],gaps[k],available[k],reason))
      { status="BLOCKED"; reason=EnumToString(frames[k])+":"+reason; break; }
   }
   ResetLastError();
   uint written=FileWrite(journal,OBSERVER_CONTRACT,_Symbol,EnumToString(InpBase),UTCText(signal),UTCText(now),status,reason,
      masks[0],EnumToString(frames[1]),UTCText(available[1]),bias[1],gaps[1],
      EnumToString(frames[2]),UTCText(available[2]),bias[2],gaps[2],
      EnumToString(frames[3]),UTCText(available[3]),bias[3],gaps[3],
      EnumToString(frames[4]),UTCText(available[4]),bias[4],gaps[4],InpServerUTCOffsetMinutes);
   FileFlush(journal);
   if(written==0 || GetLastError()!=0) { journal_failed=true; Block("journal_write_failed"); return; }
   last_observed=signal; // once per close in this process, including blocked decisions
   if(status=="BLOCKED") { Block(reason); return; }
   Comment("ICT MTF OBSERVER | SIGNAL ONLY\nNO VALIDATED EDGE / NO TRADE\n",_Symbol," ",EnumToString(InpBase),
      " close ",UTCText(signal),"\nCandidate mask: ",masks[0]," (research only)\n",
      EnumToString(frames[1])," ",bias[1]," | ",EnumToString(frames[2])," ",bias[2]," | ",
      EnumToString(frames[3])," ",bias[3]," | ",EnumToString(frames[4])," ",bias[4],
      "\nHistorical context gaps: ",gaps[1],",",gaps[2],",",gaps[3],",",gaps[4]);
}

void OnTick() { Observe(); }
void OnTimer() { Observe(); }
void OnDeinit(const int reason)
{
   EventKillTimer();
   if(journal!=INVALID_HANDLE) { FileFlush(journal); FileClose(journal); }
   Comment("");
}
