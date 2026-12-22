#property strict
#include "../../mql5/Include/AccountLedger.mqh"
// Artificial software fixtures only. No broker calls or orders.
void OnStart()
{
   int failures=0;
   for(int i=0;i<=2;i++)
      for(int k=0;k<=2;k++)
      {
         AccountMode mode=(AccountMode)i;
         bool expected=(mode==DEMO_AUTO && k==ACCOUNT_TRADE_MODE_DEMO) ||
                       (mode==LIVE_AUTO && k==ACCOUNT_TRADE_MODE_REAL);
         if(MatchesAccount(mode,k,7,7,"A","A","B","B",false)!=expected) failures++;
         if(MatchesAccount(mode,k,7,7,"A","A","B","B",true)) failures++;
         if(MatchesAccount(mode,k,7,8,"A","A","B","B",false)) failures++;
         if(MatchesAccount(mode,k,7,7,"A","C","B","B",false)) failures++;
         if(MatchesAccount(mode,k,7,7,"A","A","B","C",false)) failures++;
      }
   AccountRecord x={},y={};
   x.version=1;x.login=7;x.kind=ACCOUNT_TRADE_MODE_REAL;x.server=NameCheck("A");
   x.risk.Update(86400,10000);x.risk.Update(86500,9600);
   string name=StringFormat("edge_artificial_%I64u.bin",GetMicrosecondCount());
   if(FileIsExist(name)) return;
   int file=FileOpen(name,FILE_READ|FILE_WRITE|FILE_BIN);
   if(file==INVALID_HANDLE) { Print("Fixture I/O error");return; }
   if(!WriteRecord(file,x) || !ReadRecord(file,y) || !y.risk.halted ||
      !ValidRecord(y,7,x.kind,x.server) || ValidRecord(y,8,x.kind,x.server)) failures++;
   y.pending=1;
   if(ValidRecord(y,7,x.kind,x.server)) failures++;
   FileSeek(file,0,SEEK_SET);
   FileWriteInteger(file,0,INT_VALUE);FileFlush(file);
   if(ReadRecord(file,y)) failures++;
   FileClose(file);
   Print("Account ledger artificial failures=",failures);
}
