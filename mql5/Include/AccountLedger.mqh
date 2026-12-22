#ifndef ACCOUNT_LEDGER_MQH
#define ACCOUNT_LEDGER_MQH
#include "TesterRisk.mqh"

enum AccountMode { SIGNAL_ONLY=0, DEMO_AUTO=1, LIVE_AUTO=2 };

bool MatchesAccount(AccountMode mode,long actual,long login,long expected,string server,string expectedServer,
                    string symbol,string expectedSymbol,bool tester)
{
   if(tester || expected<=0 || login!=expected || server=="" || server!=expectedServer ||
      symbol=="" || symbol!=expectedSymbol) return false;
   return (mode==DEMO_AUTO && actual==ACCOUNT_TRADE_MODE_DEMO) ||
          (mode==LIVE_AUTO && actual==ACCOUNT_TRADE_MODE_REAL);
}

// Accidental corruption detection only, not authentication.
uint ByteCheck(const uchar &bytes[])
{
   uint value=2166136261;
   for(int i=0;i<ArraySize(bytes);i++) value=(value^bytes[i])*16777619;
   return value;
}
uint NameCheck(string name)
{
   uchar data[];
   StringToCharArray(name,data,0,WHOLE_ARRAY,CP_UTF8);
   return ByteCheck(data);
}

struct AccountRecord
{
   int version;
   long login,kind;
   uint server,symbol;
   EquityGuard risk;
   long identifier;
   datetime deadline;
   double budget,volume,sl,tp;
   int side;
   int pending; // 1 entry, 2 exit. Never replay an uncertain send.
};

bool ValidRecord(const AccountRecord &x,long login,long kind,uint server)
{
   if(x.version!=1 || x.login!=login || x.kind!=kind || x.server!=server ||
      x.risk.day<=0 || !Positive(x.risk.peak) || !Positive(x.risk.start) ||
      x.risk.start>x.risk.peak || x.pending<0 || x.pending>2 || x.identifier<0) return false;
   if(x.identifier==0 && x.pending==0)
      return x.deadline==0 && x.budget==0 && x.volume==0 && x.sl==0 && x.tp==0 && x.side==0 && x.symbol==0;
   return (x.pending==1 ? x.identifier==0 : x.identifier>0) &&
      x.deadline>0 && Positive(x.budget) && Positive(x.volume) && Positive(x.sl) && Positive(x.tp) &&
      (x.side==1 || x.side==-1) && x.side*(x.tp-x.sl)>0;
}

void ClearExposure(AccountRecord &x)
{
   x.pending=0;x.identifier=0;x.deadline=0;x.symbol=0;
   x.budget=0;x.volume=0;x.sl=0;x.tp=0;x.side=0;
}

// Hold an exclusive common-file handle across charts and terminals on this PC.
bool ReadRecord(int file,AccountRecord &x)
{
   uchar bytes[];
   int count=sizeof(AccountRecord);
   if(ArrayResize(bytes,count)!=count || FileSize(file)!=count+4 || !FileSeek(file,0,SEEK_SET) ||
      FileReadArray(file,bytes,0,count)!=count) return false;
   ResetLastError();
   uint stored=(uint)FileReadInteger(file,INT_VALUE);
   return GetLastError()==0 && stored==ByteCheck(bytes) && CharArrayToStruct(x,bytes);
}

bool WriteRecord(int file,const AccountRecord &x)
{
   uchar bytes[];
   if(!StructToCharArray(x,bytes) || !FileSeek(file,0,SEEK_SET)) return false;
   uint checksum=ByteCheck(bytes);
   ResetLastError();
   if(FileWriteArray(file,bytes)!=sizeof(AccountRecord) ||
      FileWriteInteger(file,(int)checksum,INT_VALUE)!=4) return false;
   FileFlush(file);
   if(GetLastError()!=0) return false;
   AccountRecord check;
   uchar actual[];
   return ReadRecord(file,check) && StructToCharArray(check,actual) && ArrayCompare(bytes,actual)==0;
}
#endif
