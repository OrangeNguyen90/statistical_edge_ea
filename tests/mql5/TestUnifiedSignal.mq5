#property strict
#include "../../mql5/Include/UnifiedSignalCore.mqh"
#include "../../mql5/Include/EdgeStop.mqh"

// ARTIFICIAL UNIT FIXTURES ONLY. No market observations or performance evidence.
int checks=0,failures=0;
void Check(bool result,string label)
{
   checks++;
   if(!result) { failures++;Print("FAIL ",label); }
}
void Fixture(int d,CZFrame &tiers[],CZZone &zones[],MqlRates &bar,datetime now)
{
   ArrayResize(tiers,3);ArrayResize(zones,0);ZeroMemory(bar);
   for(int k=0;k<3;k++)
   {
      ZeroMemory(tiers[k]);tiers[k].available=now;tiers[k].atr=1;
      tiers[k].direction=d;tiers[k].structure.valid=true;tiers[k].structure.direction=d;
      tiers[k].structure.high.price=d==1?4:9;tiers[k].structure.low.price=d==1?1:6;
      tiers[k].structure.high.confirmed=now-172800;tiers[k].structure.low.confirmed=now-172800;
   }
   CZZone ob=CZNew("H1","OB",d,d==1?1.5:7,d==1?3:8.5,now-259200,now-86400,3600,"H1");
   CZZone fvg=CZNew("D1","FVG",d,d==1?2:6.5,d==1?3.5:8,now-259200,now-86400,86400,"D1");
   CZAppend(zones,ob);CZAppend(zones,fvg);
   bar.time=now-300;bar.open=d==1?2.3:7.7;bar.high=d==1?2.9:7.8;
   bar.low=d==1?2.2:7.1;bar.close=d==1?2.8:7.2;bar.tick_volume=1;bar.spread=1;
}
void OnStart()
{
   MqlRates r[3];
   ZeroMemory(r);
   for(int i=0;i<3;i++)
   {
      r[i].time=300*(i+1);r[i].open=100;r[i].close=100;
      r[i].low=98;r[i].high=102;r[i].spread=2;
   }
   Check(EdgeReference(r,1200,300,1,5,1,1,0)==97,"long proxy");
   Check(EdgeReference(r,1200,300,-1,5,1,1,0)==105,"short proxy");
   Check(EdgeReference(r,1200,300,1,5,1,1,6)==94,"broker floor");
   r[2].spread=0;
   Check(EdgeReference(r,1200,300,-1,5,1,1,0)==0,"unknown ask");
   r[1].time++;
   Check(EdgeReference(r,1200,300,1,5,1,1,0)==0,"gap");
   string output="unified_artificial_unit_tests.csv";
   if(FileIsExist(output)) { Print("Existing unit output refused");return; }
   datetime now=D'2026.01.04 00:00:00';
   for(int d=-1;d<=1;d+=2)
   {
      CZFrame tiers[];CZZone zones[];MqlRates bar;UnifiedSignal s;
      Fixture(d,tiers,zones,bar,now);
      Check(UnifiedSelect(tiers,zones,bar,300,now,s),"valid fixture");
      Check(s.state==(d==1?"FILTERED_BUY":"FILTERED_SELL"),"symmetric filtered");
      Check(s.target_reference==(d==1?4:6),"target reference");
      zones[0].confirmed=now;
      UnifiedSelect(tiers,zones,bar,300,now,s);
      Check(s.state==(d==1?"WATCH_BUY":"WATCH_SELL"),"formation bar veto");
      Fixture(d,tiers,zones,bar,now);
      if(d==1) tiers[2].high_taken=true;else tiers[2].low_taken=true;
      UnifiedSelect(tiers,zones,bar,300,now,s);
      Check(s.reason=="target_taken_or_not_ahead" && s.target_reference==0,"taken target veto");
      Fixture(d,tiers,zones,bar,now);
      tiers[1].direction=-d;
      UnifiedSelect(tiers,zones,bar,300,now,s);
      Check(s.state=="NO_TRADE","context conflict");
      Check(!UnifiedReaction(bar,now+1,300,d,2,3,now-86400,now-86400),"exact close veto");
   }
   int handle=FileOpen(output,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
   if(handle==INVALID_HANDLE) { Print("Unit output failure");return; }
   FileWrite(handle,"scope","checks","failures");
   FileWrite(handle,"artificial_software_fixtures_only",checks,failures);
   FileFlush(handle);FileClose(handle);
   PrintFormat("UNIFIED ARTIFICIAL UNIT TESTS checks=%d failures=%d",checks,failures);
}
