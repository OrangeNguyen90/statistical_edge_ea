#ifndef UNIFIED_SIGNAL_CORE
#define UNIFIED_SIGNAL_CORE
#include "ConfluenceZoneCore.mqh"
#define UNIFIED_CONTRACT "unified-signal-v1"

struct UnifiedSignal
{
   string state,reason,zone_id;
   int direction;
   double lower,upper,target_reference;
};

// Adapted ICTClosedZoneReaction from ict_engine_ea/Include/ICTSignalResult.mqh.
// Preserves strict distal rejection; adds exact supported candle close.
bool UnifiedReaction(const MqlRates &bar,datetime asof,int seconds,int direction,
                     double lower,double upper,datetime zone_at,datetime structure_at)
{
   if((seconds!=300 && seconds!=900) || (direction!=1 && direction!=-1) ||
      !CZValidBar(bar) || bar.time+seconds!=asof || zone_at<=0 || structure_at<=0 ||
      zone_at>bar.time || structure_at>bar.time || !MathIsValidNumber(lower) ||
      !MathIsValidNumber(upper) || lower<=0 || upper<=lower) return false;
   if(bar.low>upper || bar.high<lower || (bar.close-bar.open)*direction<=0) return false;
   double midpoint=lower+(upper-lower)/2.0;
   return direction>0 ? bar.low>lower && bar.close>midpoint : bar.high<upper && bar.close<midpoint;
}

void UnifiedConsider(CZZone &zones[],int &members[],double atr,const MqlRates &bar,
                     int direction,string &best_id,double &best_distance,
                     double &lower,double &upper,datetime &confirmed)
{
   int n=ArraySize(members); double lo[],hi[];ArrayResize(lo,n);ArrayResize(hi,n);
   string id="",first_tf=zones[members[0]].tf;bool cross_frame=false;datetime at=0;
   for(int k=0;k<n;k++)
   {
      CZZone z=zones[members[k]];
      if(!CZActive(z) || z.direction!=direction) return;
      lo[k]=z.lower;hi[k]=z.upper;
      if(k>0) id+="&"; id+=z.id;
      if(z.tf!=first_tf) cross_frame=true;
      if(z.confirmed>at) at=z.confirmed;
   }
   if(!cross_frame) return;
   CZGeometry g;
   if(!CZSpatial(lo,hi,atr,g) || (g.kind!="EXACT" && g.kind!="NESTED")) return;
   double distance=MathMax(0.0,MathMax(g.lower-bar.close,bar.close-g.upper));
   if(distance>.25*atr) return;
   if(best_id=="" || distance<best_distance || (distance==best_distance && StringCompare(id,best_id)<0))
   { best_id=id;best_distance=distance;lower=g.lower;upper=g.upper;confirmed=at; }
}

bool UnifiedSelect(CZFrame &tiers[],CZZone &zones[],const MqlRates &bar,
                   int seconds,datetime asof,UnifiedSignal &s)
{
   ZeroMemory(s);s.state="BLOCKED";s.reason="invalid_signal_inputs";
   if(ArraySize(tiers)!=3 || (seconds!=300 && seconds!=900) || !CZValidBar(bar) ||
      bar.time+seconds!=asof || tiers[0].available!=asof ||
      !MathIsValidNumber(tiers[0].atr) || tiers[0].atr<=0) return false;
   s.state="NO_TRADE";s.reason="unaligned_context";
   int d=tiers[2].direction;
   if(!tiers[1].structure.valid || !tiers[2].structure.valid || d==0 || d!=tiers[1].direction) return true;
   double best=0;datetime confirmed=0;
   for(int i=0;i<ArraySize(zones);i++)
   {
      if(!CZActive(zones[i]) || zones[i].direction!=d || zones[i].expires<=asof) continue;
      for(int j=i+1;j<ArraySize(zones);j++)
      {
         if(zones[j].expires<=asof || (zones[i].tf==zones[j].tf && zones[i].kind==zones[j].kind)) continue;
         int pair[2];pair[0]=i;pair[1]=j;
         UnifiedConsider(zones,pair,tiers[0].atr,bar,d,s.zone_id,best,s.lower,s.upper,confirmed);
      }
   }
   for(int i=0;i<ArraySize(zones);i++) if(zones[i].kind=="OB" && zones[i].expires>asof)
      for(int j=0;j<ArraySize(zones);j++) if(zones[j].kind=="FVG" && zones[j].expires>asof)
         for(int k=0;k<ArraySize(zones);k++) if(zones[k].kind=="OTE" && zones[k].expires>asof)
         {
            int triple[3];triple[0]=i;triple[1]=j;triple[2]=k;
            UnifiedConsider(zones,triple,tiers[0].atr,bar,d,s.zone_id,best,s.lower,s.upper,confirmed);
         }
   if(s.zone_id=="") { s.reason="no_near_cross_frame_intersection";return true; }
   datetime structure_at=0;
   for(int k=1;k<3;k++)
   {
      if(tiers[k].structure.high.confirmed>structure_at) structure_at=tiers[k].structure.high.confirmed;
      if(tiers[k].structure.low.confirmed>structure_at) structure_at=tiers[k].structure.low.confirmed;
   }
   double target_price=d==1?tiers[2].structure.high.price:tiers[2].structure.low.price;
   bool target_free=d==1?!tiers[2].high_taken:!tiers[2].low_taken;
   bool reaction=UnifiedReaction(bar,asof,seconds,d,s.lower,s.upper,confirmed,structure_at);
   bool ltf=tiers[0].structure.valid && tiers[0].direction==d;
   bool filtered=reaction && ltf && target_free && d*(target_price-bar.close)>0;
   s.direction=d;s.state=(filtered?"FILTERED_":"WATCH_")+(d==1?"BUY":"SELL");
   s.reason=filtered?"technical_reaction_only_cost_risk_model_unavailable":!reaction?"awaiting_closed_reaction":
      !ltf?"awaiting_ltf_alignment":"target_taken_or_not_ahead";
   if(target_free && d*(target_price-bar.close)>0) s.target_reference=target_price;
   return true;
}
#endif
