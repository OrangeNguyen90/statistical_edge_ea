#property strict
#property version "1.00"
#property description "Opt-in demo / live execution. No validated edge. Use a dedicated account."
#include "../Include/EdgePlan.mqh"
#include "../Include/AccountLedger.mqh"

input AccountMode Mode=SIGNAL_ONLY;
input long ExpectedLogin=0;
input string ExpectedServer="";
input string ExpectedSymbol="";
input bool InitializeRiskOnly=false; // One-time flat account setup in SIGNAL_ONLY
input bool VerifiedFixedUTCOffset=false;
input int ServerMinusUTCMinutes=0;
input double RoundTripCostPerLot=0; // commission + slippage reserve, deposit currency
input int MaxSpreadPoints=0;
input ulong DeviationPoints=0;

const ulong Magic=221226502;
int ledger=INVALID_HANDLE;
AccountRecord state;
datetime lastBar=0;
string previous="";
bool fault=false;
ulong awaitingDeal=0,awaitingSince=0;

bool Bound()
{
   if(!TerminalInfoInteger(TERMINAL_CONNECTED)) return false;
   ResetLastError();
   long kind=AccountInfoInteger(ACCOUNT_TRADE_MODE);
   long login=AccountInfoInteger(ACCOUNT_LOGIN);
   string server=AccountInfoString(ACCOUNT_SERVER);
   return GetLastError()==0 && MatchesAccount(Mode,kind,login,ExpectedLogin,server,ExpectedServer,
      _Symbol,ExpectedSymbol,MQLInfoInteger(MQL_TESTER)!=0);
}

bool Permitted()
{
   return !fault && ledger!=INVALID_HANDLE && Bound() &&
      TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED) &&
      AccountInfoInteger(ACCOUNT_TRADE_ALLOWED) && AccountInfoInteger(ACCOUNT_TRADE_EXPERT);
}

bool StopRun(string why)
{
   if(!fault) Print("BLOCKED: ",why,". Check account and open positions manually.");
   Comment("BLOCKED: ",why," | Check open positions manually");
   fault=true;
   return false;
}

bool Save()
{
   if(fault || ledger==INVALID_HANDLE) return false;
   if(!ValidRecord(state,ExpectedLogin,state.kind,NameCheck(ExpectedServer)) || !WriteRecord(ledger,state))
      return StopRun("Risk ledger write failed");
   return true;
}

int OnInit()
{
   ZeroMemory(state);fault=false;lastBar=0;previous="";ledger=INVALID_HANDLE;
   awaitingDeal=0;awaitingSince=0;
   if(MQLInfoInteger(MQL_TESTER) || !VerifiedFixedUTCOffset ||
      ServerMinusUTCMinutes< -720 || ServerMinusUTCMinutes>840)
   { Print("Use a chart and verify server offset first");return INIT_PARAMETERS_INCORRECT; }
   if(Mode==SIGNAL_ONLY && !InitializeRiskOnly) return INIT_SUCCEEDED;
   bool setup=Mode==SIGNAL_ONLY && InitializeRiskOnly;
   if(!setup && (InitializeRiskOnly || !Bound() || !Positive(RoundTripCostPerLot) ||
      MaxSpreadPoints<=0 || DeviationPoints==0 || DeviationPoints>100000))
   { Print("Invalid mode/account/symbol, setup flag or costs");return INIT_PARAMETERS_INCORRECT; }
   ResetLastError();
   long kind=AccountInfoInteger(ACCOUNT_TRADE_MODE);
   if(!TerminalInfoInteger(TERMINAL_CONNECTED) || ExpectedLogin<=0 || ExpectedServer=="" ||
      ExpectedLogin!=AccountInfoInteger(ACCOUNT_LOGIN) || ExpectedServer!=AccountInfoString(ACCOUNT_SERVER) ||
      ExpectedSymbol!=_Symbol || (kind!=ACCOUNT_TRADE_MODE_DEMO && kind!=ACCOUNT_TRADE_MODE_REAL) ||
      GetLastError()!=0) return INIT_FAILED;
   uint server=NameCheck(ExpectedServer);
   string name=StringFormat("ICT_Edge_v1_%u_%I64d_%I64d.bin",server,ExpectedLogin,kind);
   bool exists=FileIsExist(name,FILE_COMMON);
   if(setup==exists)
   { Print(setup?"Refusing to overwrite risk ledger":"Missing ledger: initialize in SIGNAL_ONLY first");return INIT_FAILED; }
   if(setup && (PositionsTotal()!=0 || OrdersTotal()!=0 || TimeCurrent()<=0 ||
      !state.risk.Update(TimeCurrent()-ServerMinusUTCMinutes*60,AccountInfoDouble(ACCOUNT_EQUITY))))
   { Print("Setup requires flat account, time and positive equity");return INIT_FAILED; }
   ledger=FileOpen(name,FILE_COMMON|FILE_READ|FILE_WRITE|FILE_BIN);
   if(ledger==INVALID_HANDLE) { Print("Ledger locked or inaccessible");return INIT_FAILED; }
   if(setup)
   {
      if(FileSize(ledger)!=0) return INIT_FAILED;
      state.version=1;state.login=ExpectedLogin;state.server=server;state.kind=kind;
      if(!Save()) return INIT_FAILED;
      FileClose(ledger);ledger=INVALID_HANDLE;
      Print("Risk ledger initialized. SIGNAL ONLY. Set InitializeRiskOnly=false before selecting auto.");
      return INIT_SUCCEEDED;
   }
   if(!ReadRecord(ledger,state) || !ValidRecord(state,ExpectedLogin,kind,server) ||
      state.pending!=0 || (state.identifier!=0 && state.symbol!=NameCheck(_Symbol)))
   { Print("Invalid ledger, unresolved request or wrong symbol. Reconcile manually.");return INIT_FAILED; }
   Print(EnumToString(Mode)," ready for ",_Symbol,". No validated edge. Permissions=",Permitted());
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(ledger!=INVALID_HANDLE) FileClose(ledger);
   Comment("");
}

bool Quote(MqlTick &q)
{
   return SymbolInfoTick(_Symbol,q) && q.time>0 && Positive(q.bid) && Positive(q.ask) && q.ask>=q.bid &&
      TimeCurrent()>=q.time && TimeCurrent()-q.time<=5;
}

// A netting position can contain manual deals. Never close a mixed position.
bool Owned(ulong ticket)
{
   if(!ticket || !PositionSelectByTicket(ticket) || PositionGetString(POSITION_SYMBOL)!=_Symbol ||
      PositionGetInteger(POSITION_MAGIC)!=Magic || PositionGetInteger(POSITION_IDENTIFIER)!=state.identifier ||
      PositionGetInteger(POSITION_TYPE)!=(state.side>0?POSITION_TYPE_BUY:POSITION_TYPE_SELL) ||
      !HistorySelectByPosition(state.identifier) || HistoryDealsTotal()==0) return false;
   for(int i=0;i<HistoryDealsTotal();i++)
   {
      ulong deal=HistoryDealGetTicket(i);
      if(!deal) return false;
      long entry=HistoryDealGetInteger(deal,DEAL_ENTRY);
      if((entry==DEAL_ENTRY_IN || entry==DEAL_ENTRY_INOUT) && HistoryDealGetInteger(deal,DEAL_MAGIC)!=Magic)
         return false;
   }
   return true;
}

bool ClosedByServer()
{
   if(!HistorySelectByPosition(state.identifier)) return false;
   double balance=0;
   bool exited=false;
   for(int i=0;i<HistoryDealsTotal();i++)
   {
      ulong deal=HistoryDealGetTicket(i);
      if(!deal) return false;
      long type=HistoryDealGetInteger(deal,DEAL_TYPE);
      if(type!=DEAL_TYPE_BUY && type!=DEAL_TYPE_SELL) continue;
      double volume=HistoryDealGetDouble(deal,DEAL_VOLUME);
      if(!Positive(volume)) return false;
      balance+=(type==DEAL_TYPE_BUY?volume:-volume);
      if(HistoryDealGetInteger(deal,DEAL_ENTRY)==DEAL_ENTRY_OUT) exited=true;
   }
   return exited && MathAbs(balance)<1e-9;
}

// A successful OrderSend can precede the arrival of account history.
// Only poll the returned deal, never repeat the request.
bool Reconcile()
{
   if(state.pending==0) return true;
   if(!awaitingDeal || GetTickCount64()-awaitingSince>30000)
      return StopRun("Deal confirmation timeout; manual reconciliation required");
   if(!HistoryDealSelect(awaitingDeal)) return false;
   long id=HistoryDealGetInteger(awaitingDeal,DEAL_POSITION_ID);
   long entry=HistoryDealGetInteger(awaitingDeal,DEAL_ENTRY);
   if(id<=0 || HistoryDealGetInteger(awaitingDeal,DEAL_MAGIC)!=Magic ||
      HistoryDealGetString(awaitingDeal,DEAL_SYMBOL)!=_Symbol)
      return StopRun("Deal identity mismatch");
   if(state.pending==1)
   {
      if(entry!=DEAL_ENTRY_IN || HistoryDealGetInteger(awaitingDeal,DEAL_TYPE)!=
         (state.side>0?DEAL_TYPE_BUY:DEAL_TYPE_SELL)) return StopRun("Unexpected entry");
      state.identifier=id;
   }
   else
   {
      if(id!=state.identifier || entry!=DEAL_ENTRY_OUT) return StopRun("Unexpected exit");
      if(!ClosedByServer()) return false;
      ClearExposure(state);
   }
   state.pending=0;awaitingDeal=0;
   return Save();
}

// Write intent before sending. Ambiguous results stay locked across restarts.
bool Submit(MqlTradeRequest &r,datetime bar,double equity)
{
   bool opening=(r.position==0);
   if(!Permitted() || state.pending!=0 || (opening && OrdersTotal()!=0)) return false;
   long filling;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_FILLING_MODE,filling)) return false;
   if((filling & SYMBOL_FILLING_FOK)!=0) r.type_filling=ORDER_FILLING_FOK;
   else if((filling & SYMBOL_FILLING_IOC)!=0) r.type_filling=ORDER_FILLING_IOC;
   else { Print("FOK/IOC unavailable");return false; }
   r.action=TRADE_ACTION_DEAL;r.magic=Magic;r.symbol=_Symbol;r.deviation=DeviationPoints;
   MqlTradeCheckResult check={};
   if(!OrderCheck(r,check)) { Print("OrderCheck blocked ",check.retcode," ",check.comment);return false; }
   if(opening)
   {
      if(state.risk.frozen || state.risk.halted || state.identifier!=0 || PositionsTotal()!=0 ||
         !Positive(r.sl) || !Positive(r.tp) || !Positive(equity)) return false;
      state.symbol=NameCheck(_Symbol);state.deadline=bar+3600;state.budget=equity*0.0025;
      state.volume=r.volume;state.sl=r.sl;state.tp=r.tp;state.side=r.type==ORDER_TYPE_BUY?1:-1;
   }
   state.pending=opening?1:2;
   if(!Save()) return false;
   MqlTick now;
   double currentEquity=AccountInfoDouble(ACCOUNT_EQUITY);
   if(!Permitted() || !Quote(now) || (opening && OrdersTotal()!=0) ||
      (opening && (PositionsTotal()!=0 || now.time<bar || now.time-bar>60 ||
       now.ask-now.bid>MaxSpreadPoints*_Point || !Positive(currentEquity) || currentEquity<equity ||
       (r.type==ORDER_TYPE_BUY?now.ask:now.bid)!=r.price)) ||
      (!opening && (!Owned(r.position) || PositionGetDouble(POSITION_VOLUME)!=r.volume)))
   {
      if(opening) ClearExposure(state); else state.pending=0;
      Save();return false;
   }
   MqlTradeResult result={};
   bool sent=OrderSend(r,result);
   Print(EnumToString(Mode)," retcode=",result.retcode," deal=",result.deal," ",result.comment);
   bool partial=result.retcode==TRADE_RETCODE_DONE_PARTIAL;
   if(!sent || (result.retcode!=TRADE_RETCODE_DONE && !partial) || !result.deal)
      return StopRun("Unconfirmed deal; no automatic replay");
   if(partial)
   {
      if(!opening) return StopRun("Partial exit; inspect remaining position");
      state.risk.halted=true;
   }
   awaitingDeal=result.deal;awaitingSince=GetTickCount64();
   return Reconcile();
}

void Manage(MqlTick &q)
{
   if(state.identifier==0) return;
   ulong ticket=0;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong current=PositionGetTicket(i);
      if(current && PositionGetInteger(POSITION_IDENTIFIER)==state.identifier) { ticket=current;break; }
   }
   if(!ticket)
   {
      if(ClosedByServer()) { ClearExposure(state);Save(); }
      else Comment("Awaiting position reconciliation; entries blocked");
      return;
   }
   if(!Owned(ticket)) { StopRun("Ownership conflict");return; }
   double volume=PositionGetDouble(POSITION_VOLUME),loss;
   ENUM_ORDER_TYPE side=state.side>0?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   double sl=PositionGetDouble(POSITION_SL),tp=PositionGetDouble(POSITION_TP);
   if(!Positive(volume) || volume>state.volume || !Positive(sl) || !Positive(tp) ||
      MathAbs(sl-state.sl)>_Point*0.1 ||
      MathAbs(tp-state.tp)>_Point*0.1 ||
      !OrderCalcProfit(side,_Symbol,volume,PositionGetDouble(POSITION_PRICE_OPEN),sl,loss) ||
      !MathIsValidNumber(loss) || loss>=0 || -loss+volume*RoundTripCostPerLot>state.budget)
   {
      if(!state.risk.halted) { state.risk.halted=true;if(!Save()) return; }
   }
   if(!state.risk.halted && !state.risk.frozen && q.time<state.deadline) return;
   MqlTradeRequest close={};
   close.position=ticket;close.volume=volume;
   close.type=state.side>0?ORDER_TYPE_SELL:ORDER_TYPE_BUY;
   close.price=state.side>0?q.bid:q.ask;
   if(!Submit(close,0,0) && awaitingDeal==0) Print("EXIT NOT CONFIRMED: check terminal and position");
}

void OnTick()
{
   if(fault) return;
   MqlTick q;
   if(!Quote(q)) return;
   bool autoMode=Mode!=SIGNAL_ONLY;
   double equity=AccountInfoDouble(ACCOUNT_EQUITY);
   bool ready=false;
   if(autoMode)
   {
      if(!Bound()) { StopRun("Account binding changed");return; }
      EquityGuard old=state.risk;
      bool allowed=state.risk.Update(q.time-ServerMinusUTCMinutes*60,equity);
      if((old.day!=state.risk.day || old.peak!=state.risk.peak || old.frozen!=state.risk.frozen ||
          old.halted!=state.risk.halted) && !Save()) return;
      if(!Reconcile()) return;
      bool occupied=state.identifier!=0 || PositionsTotal()!=0 || OrdersTotal()!=0;
      Manage(q);
      if(fault) return;
      ready=allowed && !occupied && Permitted();
   }
   datetime bar=iTime(_Symbol,PERIOD_M5,0);
   if(bar<=lastBar || bar>q.time) return;
   bool consecutive=lastBar>0 && bar-lastBar==300;
   lastBar=bar;
   UnifiedSignal s;double stop=0;
   if(q.time-bar>60 || !Analyze(bar-ServerMinusUTCMinutes*60,ServerMinusUTCMinutes,s,stop))
   { previous="";Comment("BLOCKED: incomplete or delayed data");return; }
   bool fresh=consecutive && previous!="" && previous!=s.state;
   previous=s.state;
   Comment(EnumToString(Mode)," | ",s.state," | entry checks enabled=",ready," | NO VALIDATED EDGE");
   if(!ready || !fresh || (s.state!="FILTERED_BUY" && s.state!="FILTERED_SELL")) return;
   MqlTradeRequest plan={};
   if(Quote(q) && BuildPlan(s,stop,q,equity,MaxSpreadPoints,RoundTripCostPerLot,plan) &&
      Submit(plan,bar,equity)) Manage(q);
}
