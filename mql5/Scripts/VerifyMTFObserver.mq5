#property strict
#property script_show_inputs
#include "../Include/MTFObserverCore.mqh"

// Engineering only: input already normalized to UTC. No broker or account API.
input string InpVectors="vectors.csv";
input string InpActual="actual_mql.csv";

void OnStart()
{
   if(InpVectors==InpActual || FileIsExist(InpActual))
   { Print("Output already exists or aliases input; refused"); return; }
   int source=FileOpen(InpVectors,FILE_READ|FILE_CSV|FILE_ANSI,',');
   if(source==INVALID_HANDLE) { Print("Missing vectors: ",GetLastError()); return; }
   int target=FileOpen(InpActual,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
   if(target==INVALID_HANDLE) { FileClose(source); return; }
   bool failed=false; int cases=0;
   if(FileWrite(target,"case_id","valid","mask","bias","gaps","available_epoch")==0) failed=true;
   while(!failed && !FileIsEnding(source))
   {
      string id=FileReadString(source);
      int seconds=(int)FileReadNumber(source);
      datetime asof=(datetime)(long)FileReadNumber(source);
      int base=(int)FileReadNumber(source),count=(int)FileReadNumber(source);
      if(id=="" || count<1 || count>1000 || (base!=0 && base!=1) || !FileIsLineEnding(source))
      { failed=true; break; }
      MqlRates rates[]; ArrayResize(rates,count); ArraySetAsSeries(rates,false);
      for(int j=0;j<count;j++)
      {
         if(FileIsEnding(source)) { failed=true; break; }
         rates[j].time=(datetime)(long)FileReadNumber(source);
         rates[j].open=FileReadNumber(source); rates[j].high=FileReadNumber(source);
         rates[j].low=FileReadNumber(source); rates[j].close=FileReadNumber(source);
         rates[j].tick_volume=(long)FileReadNumber(source); rates[j].spread=(int)FileReadNumber(source);
         if(!FileIsLineEnding(source)) { failed=true; break; }
      }
      if(failed) break;
      int mask=0,bias=0,gaps=0; datetime available=0; string reason="";
      bool valid=ObserverFrame(rates,seconds,asof,base==1,mask,bias,gaps,available,reason);
      if(!valid) { mask=0; bias=0; gaps=0; available=0; }
      if(FileWrite(target,id,(int)valid,mask,bias,gaps,(long)available)==0) failed=true;
      cases++;
   }
   FileFlush(target); FileClose(target); FileClose(source);
   PrintFormat("%s cases=%d status=%s file=%s",OBSERVER_CONTRACT,cases,failed?"FAILED":"COMPLETED",InpActual);
}
