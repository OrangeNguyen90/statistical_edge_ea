// Adapted locally from ict_engine_ea Include/ICTEarlyStop.mqh; see ENGINE-REF-001.
#include "ConfluenceZoneCore.mqh"
#ifndef EDGE_STOP_MQH
#define EDGE_STOP_MQH
// Advisory only. Closed Bid bars, recorded spread as an Ask proxy for shorts.
// Exact sweep-to-signal window for Reclaim; last three bars for consensus.
double EdgeStopPrice(const MqlRates &bars[],const int first,const int last,const int side,
                         const double atr,const double tick,const double point,
                         const double buffer_ticks,const double atr_fraction,const double min_distance)
  {
   if(first<0 || first>last || last>=ArraySize(bars) || (side!=1 && side!=-1) ||
      !MathIsValidNumber(atr) || atr<=0 || !MathIsValidNumber(tick) || tick<=0 ||
      !MathIsValidNumber(point) || point<=0 || !MathIsValidNumber(buffer_ticks) || buffer_ticks<1 ||
      !MathIsValidNumber(atr_fraction) || atr_fraction<0 || !MathIsValidNumber(min_distance) ||
      min_distance<0 || bars[last].spread<0) return 0;
   double extreme=bars[first].close;
   for(int j=first;j<=last;j++)
     {
      if(!CZValidBar(bars[j]) || (j>first && bars[j].time<=bars[j-1].time)) return 0;
      extreme=side>0 ? MathMin(extreme,bars[j].low) : MathMax(extreme,bars[j].high);
     }
   double pad=MathMax(buffer_ticks*tick,atr_fraction*atr);
   double spread=bars[last].spread*point;
   double close=bars[last].close;
   double raw=side>0 ? MathMin(extreme-pad,close-min_distance) :
                       MathMax(extreme+pad,close+min_distance)+spread;
   if(!MathIsValidNumber(raw) || raw<=0) return 0;
   double units=raw/tick;
   double rounded=MathRound(units);
   if(side*(rounded-units)>1e-8) rounded-=side;
   double sl=rounded*tick;
   if(!MathIsValidNumber(sl) || sl<=0 || side*(extreme-sl)<=0) return 0;
   return sl;
  }

double EdgeReference(const MqlRates &bars[],datetime asof,int seconds,int side,double atr,
                     double tick,double point,long stops)
{
   int n=ArraySize(bars);
   if(n<3 || ArrayGetAsSeries(bars) || (seconds!=300 && seconds!=900) || stops<0 ||
      (side==-1 && bars[n-1].spread<=0)) return 0;
   for(int i=n-3;i<n;i++)
      if(bars[i].time!=asof-(n-i)*seconds) return 0;
   double price=EdgeStopPrice(bars,n-3,n-1,side,atr,tick,point,1,0.20,stops*point);
   return price;
}
#endif
