#property strict
// Unattended startup uses the two explicit inputs or their defaults; no modal.
#include "../Include/UnifiedSignalCore.mqh"

// Offline UTC engineering vectors only. No orders, history, quotes or account API.
input string InpVectors="confluence_vectors.csv";
input string InpActual="confluence_actual.csv";
int target=INVALID_HANDLE;
bool failed=false;
string N(long n) { return IntegerToString(n); }
string D(double n) { return DoubleToString(n,16); }
void Record(string case_id,string record,string id,string kind="",string direction="",string lower="",string upper="",
            string created="",string confirmed="",string updated="",string expires="",string state="",string touches="",
            string depth="",string touched="",string filled="",string invalidated="",string event_group="",string parents="")
{
   if(FileWrite(target,case_id,record,id,kind,direction,lower,upper,created,confirmed,updated,expires,state,
      touches,depth,touched,filled,invalidated,event_group,parents)==0) failed=true;
}
void OnStart()
{
   if(InpVectors==InpActual || FileIsExist(InpActual)) { Print("Existing/aliased output refused");return; }
   int source=FileOpen(InpVectors,FILE_READ|FILE_CSV|FILE_ANSI,',');
   if(source==INVALID_HANDLE) { Print("Missing vectors");return; }
   target=FileOpen(InpActual,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
   if(target==INVALID_HANDLE) { FileClose(source);return; }
   ResetLastError();int cases=0;
   Record("case_id","record","id","kind","direction","lower","upper","created","confirmed","updated",
          "expires","state","touches","depth","touched","filled","invalidated","event_group","parents");
   while(!failed && !FileIsEnding(source))
   {
      string id=FileReadString(source);
      datetime asof=(datetime)(long)FileReadNumber(source);
      int base=(int)FileReadNumber(source);
      if(id=="" || asof<=0 || (base!=300 && base!=900) || !FileIsLineEnding(source)) { failed=true;break; }
      CZFrame frames[3];CZZone all[];MqlRates trigger;ZeroMemory(trigger);bool valid=true;
      for(int k=0;k<3 && !failed;k++)
      {
         int seconds=(int)FileReadNumber(source),count=(int)FileReadNumber(source);
         if(count<0 || count>240 || CZTimeframe(seconds)=="" || !FileIsLineEnding(source)) { failed=true;break; }
         MqlRates rates[];ArrayResize(rates,count);ArraySetAsSeries(rates,false);
         for(int j=0;j<count;j++)
         {
            if(FileIsEnding(source)) { failed=true;break; }
            ZeroMemory(rates[j]);
            rates[j].time=(datetime)(long)FileReadNumber(source);
            rates[j].open=FileReadNumber(source);rates[j].high=FileReadNumber(source);
            rates[j].low=FileReadNumber(source);rates[j].close=FileReadNumber(source);
            rates[j].tick_volume=(long)FileReadNumber(source);rates[j].spread=(int)FileReadNumber(source);
            if(!FileIsLineEnding(source)) { failed=true;break; }
         }
         if(failed) break;
         string reason="";CZZone zones[];
         bool ready=CZScan(rates,seconds,asof,frames[k],zones,reason);
         if(!ready)
         { valid=false;Record(id,"FRAME",CZTimeframe(seconds),"","","","","","","","","BLOCKED"); }
         else
         {
            CZFrame f=frames[k];
            Record(id,"FRAME",CZTimeframe(seconds),"",N(f.direction),N(f.structure.valid?(int)f.high_taken:-1),
               N(f.structure.valid?(int)f.low_taken:-1),"",N((long)f.available),"","","VALID",N(f.gaps),D(f.atr));
            for(int j=0;j<ArraySize(zones);j++)
            {
               CZZone z=zones[j];CZAppend(all,z);
               Record(id,"ZONE",z.id,z.kind,N(z.direction),D(z.lower),D(z.upper),N((long)z.created),N((long)z.confirmed),
                  N((long)z.updated),N((long)z.expires),z.state,N(z.touches),D(z.depth),N((long)z.touched),
                  N((long)z.filled),N((long)z.invalidated),z.event_group,z.parents);
            }
         }
         if(k==0 && count>0) trigger=rates[count-1];
      }
      if(failed) break;
      UnifiedSignal signal;ZeroMemory(signal);signal.state="BLOCKED";signal.reason="data_unavailable";
      if(valid && !UnifiedSelect(frames,all,trigger,base,asof,signal)) { signal.state="BLOCKED";signal.reason="data_unavailable"; }
      Record(id,"SIGNAL",signal.zone_id,signal.reason,N(signal.direction),D(signal.lower),D(signal.upper),
             "","","","",signal.state,"",D(signal.target_reference));
      cases++;
   }
   FileFlush(target);
   if(GetLastError()!=0) failed=true;
   FileClose(source);FileClose(target);
   PrintFormat("%s cases=%d status=%s output=%s",UNIFIED_CONTRACT,cases,failed?"FAILED":"COMPLETED",InpActual);
}
