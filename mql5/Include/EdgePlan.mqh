#ifndef EDGE_PLAN_MQH
#define EDGE_PLAN_MQH
#include "UnifiedSignalCore.mqh"
#include "EdgeStop.mqh"
#include "TesterRisk.mqh"

// Read closed candles only; no trade authorization or sending here.
bool Analyze(datetime utc,int offsetMinutes,UnifiedSignal &s,double &stop)
{
   ENUM_TIMEFRAMES frames[3]={PERIOD_M5,PERIOD_H1,PERIOD_D1};
   CZFrame f[3]; CZZone all[]; MqlRates base[];
   for(int k=0;k<3;k++)
   {
      MqlRates bars[]; CZZone zones[]; string reason;
      int seconds=PeriodSeconds(frames[k]);
      datetime end=utc+offsetMinutes*60-seconds;
      if(CopyRates(_Symbol,frames[k],end,CZ_LOOKBACK,bars)!=CZ_LOOKBACK ||
         !SeriesInfoInteger(_Symbol,frames[k],SERIES_SYNCHRONIZED)) return false;
      for(int i=0;i<CZ_LOOKBACK;i++) bars[i].time-=offsetMinutes*60;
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

bool BuildPlan(UnifiedSignal &s,double stop,MqlTick &q,double equity,int maxSpread,double cost,MqlTradeRequest &r)
{
   int d=s.direction;
   long points; double tick;
   if((d!=1 && d!=-1) || !Positive(q.bid) || !Positive(q.ask) || q.ask<q.bid ||
      !Positive(stop) || !Positive(s.target_reference) || !Positive(_Point) ||
      q.ask-q.bid>maxSpread*_Point ||
      !SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,points) || points<0 ||
      !SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE,tick) || !Positive(tick)) return false;
   r.type=d>0?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   r.price=d>0?q.ask:q.bid;
   double opposite=d>0?q.bid:q.ask;
   r.sl=stop;
   double units=s.target_reference/tick;
   r.tp=(d>0?MathFloor(units):MathCeil(units))*tick;
   double distance=MathMax(tick,points*_Point);
   if(!Positive(r.tp) || d*(opposite-stop)<distance || d*(r.tp-opposite)<distance ||
      d*(r.tp-r.price)<=0) return false;
   double loss,gain;
   if(!OrderCalcProfit(r.type,_Symbol,1,r.price,stop,loss) ||
      !OrderCalcProfit(r.type,_Symbol,1,r.price,r.tp,gain)) return false;
   r.volume=BudgetLots(equity,-loss,gain,cost,
      SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN),SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX),
      SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP));
   return Positive(r.volume);
}
#endif
