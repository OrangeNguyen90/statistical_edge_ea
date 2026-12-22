#property strict
#property version "1.00"
#property description "Research only. Orders confined to Strategy Tester. No validated edge."
#include "../Include/UnifiedSignalCore.mqh"
#include "../Include/EdgeStop.mqh"
#include "../Include/TesterRisk.mqh"

enum RunMode { SIGNAL_ONLY, TESTER_AUTO };
input RunMode Mode=SIGNAL_ONLY;
input bool VerifiedFixedUTCOffset=false;
input int ServerMinusUTCMinutes=0;
input double RoundTripCostPerLot=0; // deposit currency, commission + slippage reserve
input int MaxSpreadPoints=0;
input ulong DeviationPoints=0;
const ulong Magic=221226501;
EquityGuard guard;
datetime lastBar=0,deadline=0;
string previous="";
ENUM_TIMEFRAMES frames[3]={PERIOD_M5,PERIOD_H1,PERIOD_D1};

bool Simulation()
{
   return Mode==TESTER_AUTO && MQLInfoInteger(MQL_TESTER) && !MQLInfoInteger(MQL_OPTIMIZATION);
}

int OnInit()
{
   if(Mode!=SIGNAL_ONLY && !Simulation()) return INIT_FAILED;
   if(!VerifiedFixedUTCOffset || ServerMinusUTCMinutes< -720 || ServerMinusUTCMinutes>840 ||
      (Simulation() && (!Positive(RoundTripCostPerLot) || MaxSpreadPoints<=0 ||
       DeviationPoints==0 || DeviationPoints>100000 || PositionsTotal()!=0 || OrdersTotal()!=0)))
   {
      Print("Verify constant server UTC offset; simulation requires costs, spread, deviation and flat account.");
      return INIT_PARAMETERS_INCORRECT;
   }
   return INIT_SUCCEEDED;
}

bool Analyze(datetime utc,UnifiedSignal &s,double &stop)
{
   CZFrame f[3]; CZZone all[]; MqlRates base[];
   for(int k=0;k<3;k++)
   {
      MqlRates bars[]; CZZone zones[]; string reason;
      int seconds=PeriodSeconds(frames[k]);
      datetime end=utc+ServerMinusUTCMinutes*60-seconds;
      if(CopyRates(_Symbol,frames[k],end,CZ_LOOKBACK,bars)!=CZ_LOOKBACK ||
         !SeriesInfoInteger(_Symbol,frames[k],SERIES_SYNCHRONIZED)) return false;
      for(int i=0;i<CZ_LOOKBACK;i++) bars[i].time-=ServerMinusUTCMinutes*60;
      if(!CZScan(bars,seconds,utc,f[k],zones,reason)) return false;
      if(k==0 && ArrayCopy(base,bars)!=CZ_LOOKBACK) return false;
      for(int j=0;j<ArraySize(zones);j++) CZAppend(all,zones[j]);
   }
   if(!UnifiedSelect(f,all,base[CZ_LOOKBACK-1],300,utc,s)) return false;
   long floorPoints; double tick;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,floorPoints) ||
      !SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE,tick)) return false;
   stop=EdgeReference(base,utc,300,s.direction,f[0].atr,tick,_Point,floorPoints);
   return true;
}

// No pending orders. Unknown or partial outcomes latch the run off; reconcile on next tick.
bool Deal(MqlTradeRequest &r)
{
   if(!Simulation() || (guard.halted && r.position==0)) return false;
   long filling;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_FILLING_MODE,filling)) return false;
   if((filling & SYMBOL_FILLING_FOK)!=0) r.type_filling=ORDER_FILLING_FOK;
   else if((filling & SYMBOL_FILLING_IOC)!=0) r.type_filling=ORDER_FILLING_IOC;
   else return false;
   r.action=TRADE_ACTION_DEAL;r.magic=Magic;r.symbol=_Symbol;r.deviation=DeviationPoints;
   MqlTradeCheckResult check={}; MqlTradeResult result={};
   if(!OrderCheck(r,check)) { Print("Check rejected ",check.retcode," ",check.comment);return false; }
   bool sent=OrderSend(r,result);
   Print("Tester deal ",result.retcode," ",result.comment," volume=",result.volume," price=",result.price);
   if(!sent || result.retcode!=TRADE_RETCODE_DONE || result.deal==0)
   { guard.halted=true;return false; }
   return true;
}

void Enter(UnifiedSignal &s,double stop,MqlTick &q,double equity,datetime bar)
{
   int d=s.direction;
   long points; double tick;
   if(!Simulation() || guard.frozen || guard.halted || OrdersTotal() || PositionsTotal() ||
      !Positive(stop) || !Positive(s.target_reference) || !Positive(_Point) ||
      q.ask-q.bid>MaxSpreadPoints*_Point ||
      !SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,points) || points<0 ||
      !SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE,tick) || !Positive(tick)) return;
   MqlTradeRequest r={};
   r.type=d>0?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   r.price=d>0?q.ask:q.bid;
   double opposite=d>0?q.bid:q.ask;
   r.sl=stop;
   double units=s.target_reference/tick;
   r.tp=(d>0?MathFloor(units):MathCeil(units))*tick;
   double distance=MathMax(tick,points*_Point);
   if(!Positive(r.tp) || d*(opposite-stop)<distance || d*(r.tp-opposite)<distance ||
      d*(r.tp-r.price)<=0) return;
   double loss,gain;
   if(!OrderCalcProfit(r.type,_Symbol,1,r.price,stop,loss) ||
      !OrderCalcProfit(r.type,_Symbol,1,r.price,r.tp,gain)) return;
   r.volume=BudgetLots(equity,-loss,gain,RoundTripCostPerLot,
      SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN),SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX),
      SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP));
   if(r.volume<=0) return;
   if(!Deal(r)) { if(guard.halted) Manage(q,false);return; }
   deadline=bar+3600;
   // Recalculate from the actual tester fill. A breach forces liquidation.
   if(!PositionSelect(_Symbol) || PositionGetInteger(POSITION_MAGIC)!=Magic ||
      !OrderCalcProfit(r.type,_Symbol,PositionGetDouble(POSITION_VOLUME),
         PositionGetDouble(POSITION_PRICE_OPEN),PositionGetDouble(POSITION_SL),loss) ||
      !MathIsValidNumber(loss) || loss>=0 ||
      -loss+RoundTripCostPerLot*PositionGetDouble(POSITION_VOLUME)>equity*0.0025)
   {
      guard.halted=true;
      Print("Fill risk unavailable or above budget; exit requested");
      Manage(q,false);
   }
}

void Manage(MqlTick &q,bool allowed)
{
   if(OrdersTotal()>0 || PositionsTotal()>1) guard.halted=true;
   if(!PositionsTotal()) { deadline=0;return; }
   ulong ticket=PositionGetTicket(0);
   if(!ticket || PositionGetString(POSITION_SYMBOL)!=_Symbol || PositionGetInteger(POSITION_MAGIC)!=Magic)
   { guard.halted=true;return; }
   if(!Positive(PositionGetDouble(POSITION_SL)) || !Positive(PositionGetDouble(POSITION_TP)) ||
      deadline==0) guard.halted=true;
   if(allowed && !guard.halted && q.time<deadline) return;
   MqlTradeRequest r={};
   r.position=ticket;r.volume=PositionGetDouble(POSITION_VOLUME);
   bool buy=PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_SELL;
   r.type=buy?ORDER_TYPE_BUY:ORDER_TYPE_SELL;r.price=buy?q.ask:q.bid;
   if(!Deal(r)) { guard.halted=true;Print("EXIT NOT CONFIRMED"); }
}

void OnTick()
{
   MqlTick q;
   if(!SymbolInfoTick(_Symbol,q) || !Positive(q.bid) || !Positive(q.ask) || q.ask<q.bid || q.time<=0) return;
   double equity=AccountInfoDouble(ACCOUNT_EQUITY);
   bool allowed=true;
   if(Simulation())
   {
      allowed=guard.Update(q.time-ServerMinusUTCMinutes*60,equity);
      bool occupied=PositionsTotal()>0;
      Manage(q,allowed);
      allowed=allowed && !occupied && !guard.halted;
   }
   datetime bar=iTime(_Symbol,PERIOD_M5,0);
   if(bar<=lastBar || bar>q.time) return;
   lastBar=bar;
   UnifiedSignal s;double stop=0;
   if(q.time-bar>60 || !Analyze(bar-ServerMinusUTCMinutes*60,s,stop))
   { Comment("BLOCKED: delayed or incomplete history");return; }
   bool fresh=s.state!=previous;
   previous=s.state;
   Comment(EnumToString(Mode)," | ",s.state," | ",s.reason," | risk lock=",!allowed);
   if(fresh) Print("TESTER-001 UTC ",bar-ServerMinusUTCMinutes*60," ",s.state," ",s.reason);
   if(allowed && fresh && (s.state=="FILTERED_BUY" || s.state=="FILTERED_SELL"))
      Enter(s,stop,q,equity,bar);
}

