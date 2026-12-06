#ifndef CONFLUENCE_ZONE_CORE
#define CONFLUENCE_ZONE_CORE
#define CZ_CONTRACT "cz-engine-v1"
#define CZ_LOOKBACK 240
#define CZ_LIFETIME 60

// Operational OHLC proxies. No account, risk or order API in this core.
struct CZSwing { double price; datetime opened,confirmed; };
struct CZStructure { bool valid; int direction,bos; CZSwing high,low,prior_high,prior_low; };
struct CZZone
{
   string id,tf,kind,event_group,parents,state;
   int direction,touches;
   double lower,upper,depth;
   datetime created,confirmed,updated,expires,touched,filled,invalidated;
   bool last_overlap;
};
struct CZGeometry { string kind; double lower,upper,iou,coefficient,separation_atr,width_atr; bool intersection; };
struct CZFrame { int direction,gaps; double atr; datetime available; CZStructure structure; bool high_taken,low_taken; };

string CZTimeframe(int seconds)
{
   if(seconds==300) return "M5"; if(seconds==900) return "M15";
   if(seconds==3600) return "H1"; if(seconds==14400) return "H4";
   if(seconds==86400) return "D1"; return "";
}
bool CZActive(const CZZone &z) { return z.state=="WAITING_RETEST" || z.state=="TOUCHED" || z.state=="PARTIALLY_MITIGATED"; }
bool CZValidBar(const MqlRates &b)
{
   return b.time>0 && MathIsValidNumber(b.open) && MathIsValidNumber(b.high) &&
      MathIsValidNumber(b.low) && MathIsValidNumber(b.close) && b.low>0 &&
      b.low<=MathMin(b.open,b.close) && b.high>=MathMax(b.open,b.close) && b.tick_volume>=0 && b.spread>=0;
}
bool CZStructureAt(const MqlRates &r[],int first,int end,int seconds,CZStructure &s)
{
   ZeroMemory(s); int highs=0,lows=0;
   for(int i=first+2;i<end-2;i++)
   {
      bool hi=true,lo=true;
      for(int j=i-2;j<=i+2;j++) if(j!=i)
      { if(r[i].high<=r[j].high) hi=false; if(r[i].low>=r[j].low) lo=false; }
      if(hi) { s.prior_high=s.high; s.high.price=r[i].high; s.high.opened=r[i].time; s.high.confirmed=r[i+2].time+seconds; highs++; }
      if(lo) { s.prior_low=s.low; s.low.price=r[i].low; s.low.opened=r[i].time; s.low.confirmed=r[i+2].time+seconds; lows++; }
   }
   if(highs<2 || lows<2 || s.high.price<=s.low.price) return false;
   s.valid=true;
   if(s.high.price>s.prior_high.price && s.low.price>s.prior_low.price) s.direction=1;
   else if(s.high.price<s.prior_high.price && s.low.price<s.prior_low.price) s.direction=-1;
   if(r[end-1].close>s.high.price && r[end-2].close<=s.high.price) s.bos=1;
   else if(r[end-1].close<s.low.price && r[end-2].close>=s.low.price) s.bos=-1;
   return true;
}
bool CZATR(const MqlRates &r[],int end,double &atr)
{
   atr=0;
   for(int j=end-14;j<end;j++) atr+=MathMax(r[j].high-r[j].low,
      MathMax(MathAbs(r[j].high-r[j-1].close),MathAbs(r[j].low-r[j-1].close)));
   atr/=14;
   return MathIsValidNumber(atr) && atr>0;
}
CZZone CZNew(string tf,string kind,int d,double lower,double upper,datetime origin,datetime confirmed,int seconds,string group,string parents="")
{
   CZZone z; ZeroMemory(z); z.tf=tf; z.kind=kind; z.direction=d; z.lower=lower; z.upper=upper;
   z.created=origin; z.confirmed=confirmed; z.updated=confirmed; z.expires=confirmed+seconds*CZ_LIFETIME;
   z.event_group=group; z.parents=parents; z.state="WAITING_RETEST";
   z.id=tf+"/"+kind+"/"+IntegerToString(d)+"/"+IntegerToString((long)origin)+"/"+IntegerToString((long)confirmed);
   if(parents!="") z.id+="|"+parents;
   return z;
}
void CZAppend(CZZone &zones[],const CZZone &z)
{
   for(int j=0;j<ArraySize(zones);j++) if(zones[j].id==z.id) return;
   int n=ArraySize(zones); ArrayResize(zones,n+1); zones[n]=z;
}
void CZAdvance(CZZone &z,const MqlRates &b,datetime now)
{
   if(z.state=="INVALIDATED" || z.state=="EXPIRED") return;
   if(now>=z.expires) { z.state="EXPIRED"; z.updated=z.expires; return; }
   bool overlap=b.low<=z.upper && b.high>=z.lower;
   bool invalid=z.direction==1 ? b.close<z.lower : b.close>z.upper;
   double raw=z.direction==1 ? (z.upper-b.low)/(z.upper-z.lower) : (b.high-z.lower)/(z.upper-z.lower);
   z.depth=MathMax(z.depth,MathMin(1.0,MathMax(0.0,raw)));
   if(overlap && z.touched==0) z.touched=now;
   if(overlap && !z.last_overlap && z.filled==0) z.touches++;
   if(z.depth>=1 && z.filled==0) z.filled=now;
   z.state=invalid?"INVALIDATED":z.filled>0?"FULLY_MITIGATED":z.depth>0?"PARTIALLY_MITIGATED":z.touched>0?"TOUCHED":"WAITING_RETEST";
   if(invalid) z.invalidated=now;
   z.updated=now; z.last_overlap=overlap;
}
bool CZScan(MqlRates &source[],int seconds,datetime asof,CZFrame &frame,CZZone &zones[],string &reason)
{
   ZeroMemory(frame); ArrayResize(zones,0); reason=""; string tf=CZTimeframe(seconds);
   if(tf=="" || asof<=0 || ArrayGetAsSeries(source)) { reason="invalid_frame_configuration"; return false; }
   int visible=0;
   for(int j=0;j<ArraySize(source);j++)
   {
      if(source[j].time<=0 || (j>0 && source[j].time-source[j-1].time<seconds)) { reason="unordered_or_overlapping_bars"; return false; }
      if(source[j].time+seconds>asof) break;
      if(!CZValidBar(source[j])) { reason="invalid_bar"; return false; }
      visible++;
   }
   if(visible<CZ_LOOKBACK) { reason="insufficient_closed_bars"; return false; }
   MqlRates r[]; ArrayResize(r,CZ_LOOKBACK); ArraySetAsSeries(r,false);
   for(int j=0;j<CZ_LOOKBACK;j++) r[j]=source[visible-CZ_LOOKBACK+j];
   frame.available=r[CZ_LOOKBACK-1].time+seconds;
   if(asof-frame.available>=seconds || (seconds==300 && frame.available!=asof)) { reason="stale_frame"; return false; }
   for(int j=1;j<CZ_LOOKBACK;j++) if(r[j].time-r[j-1].time!=seconds) frame.gaps++;
   if((seconds==300 || seconds==900) && frame.gaps>0) { reason="noncontiguous_frame"; return false; }
   for(int i=15;i<CZ_LOOKBACK;i++)
   {
      MqlRates b=r[i]; datetime now=b.time+seconds; double atr=0;
      if(!CZATR(r,i,atr)) { reason="invalid_lagged_ATR"; ArrayResize(zones,0); return false; }
      CZStructure prior; ZeroMemory(prior); int break_d=0;
      if(i>=120 && CZStructureAt(r,i-120,i,seconds,prior))
      {
         if(b.close>prior.high.price && r[i-1].close<=prior.high.price) break_d=1;
         else if(b.close<prior.low.price && r[i-1].close>=prior.low.price) break_d=-1;
      }
      CZZone added[]; string group=tf+"/"+IntegerToString((long)now);
      for(int j=0;j<ArraySize(zones);j++)
      {
         CZZone old=zones[j];
         if(old.state=="INVALIDATED" || old.state=="EXPIRED") continue;
         CZAdvance(zones[j],b,now);
         if(zones[j].state=="INVALIDATED")
         {
            string kind=old.kind=="FVG"?"IFVG":old.kind=="OB" && break_d==-old.direction?"BREAKER":"";
            if(kind!="") CZAppend(added,CZNew(tf,kind,-old.direction,old.lower,old.upper,old.created,now,seconds,group,old.id));
         }
      }
      int d=b.low-r[i-2].high>=.05*atr?1:r[i-2].low-b.high>=.05*atr?-1:0;
      if(d!=0)
      {
         double lower=d==1?r[i-2].high:b.high,upper=d==1?b.low:r[i-2].low;
         CZZone fvg=CZNew(tf,"FVG",d,lower,upper,r[i-2].time,now,seconds,group);
         for(int j=0;j<ArraySize(zones);j++)
         {
            CZZone old=zones[j];
            if(old.kind!="FVG" || old.direction==d || old.expires<=now) continue;
            double lo=MathMax(old.lower,lower),hi=MathMin(old.upper,upper);
            if(lo<hi) CZAppend(added,CZNew(tf,"BPR",d,lo,hi,old.created<fvg.created?old.created:fvg.created,now,seconds,group,old.id+";"+fvg.id));
         }
         CZAppend(added,fvg);
         double span=b.high-b.low,location=span>0?(d==1?(b.close-b.low)/span:(b.high-b.close)/span):0;
         if(break_d==d && d*(b.close-b.open)>=atr && location>=.75)
            for(int j=i-1;j>=MathMax(0,i-10);j--)
            {
               MqlRates ob=r[j]; if(d*(ob.close-ob.open)>=0) continue;
               bool valid=true;
               for(int k=j+1;k<i;k++) if(d==1?r[k].close<ob.low:r[k].close>ob.high) valid=false;
               if(valid) CZAppend(added,CZNew(tf,"OB",d,ob.low,ob.high,ob.time,now,seconds,group,fvg.id));
               break;
            }
      }
      CZStructure current;
      if(i>=119 && CZStructureAt(r,i-119,i+1,seconds,current) && current.direction!=0)
      {
         d=current.direction; CZSwing lo=current.low,hi=current.high;
         if((d==1 && lo.opened<hi.opened) || (d==-1 && hi.opened<lo.opened))
         {
            double range=hi.price-lo.price,lower=d==1?hi.price-.79*range:lo.price+.62*range;
            double upper=d==1?hi.price-.62*range:lo.price+.79*range;
            datetime confirmed=lo.confirmed>hi.confirmed?lo.confirmed:hi.confirmed;
            if(confirmed==now)
               CZAppend(added,CZNew(tf,"OTE",d,lower,upper,lo.opened<hi.opened?lo.opened:hi.opened,now,seconds,
                  tf+"/range/"+IntegerToString((long)lo.opened)+"/"+IntegerToString((long)hi.opened)));
         }
      }
      for(int j=0;j<ArraySize(added);j++) CZAppend(zones,added[j]);
   }
   for(int j=0;j<ArraySize(zones);j++)
      if(zones[j].state!="INVALIDATED" && zones[j].state!="EXPIRED" && asof>=zones[j].expires)
      { zones[j].state="EXPIRED"; zones[j].updated=zones[j].expires; }
   CZStructureAt(r,CZ_LOOKBACK-120,CZ_LOOKBACK,seconds,frame.structure);
   frame.direction=frame.structure.direction;
   if(frame.structure.valid)
      for(int j=0;j<CZ_LOOKBACK;j++)
      {
         if(r[j].time>=frame.structure.high.confirmed && r[j].high>frame.structure.high.price) frame.high_taken=true;
         if(r[j].time>=frame.structure.low.confirmed && r[j].low<frame.structure.low.price) frame.low_taken=true;
      }
   if(!CZATR(r,CZ_LOOKBACK,frame.atr)) { reason="invalid_ATR"; ArrayResize(zones,0); return false; }
   return true;
}
bool CZSpatial(double &lows[],double &highs[],double atr,CZGeometry &g)
{
   ZeroMemory(g); g.kind="NONE"; int n=ArraySize(lows);
   if(n<2 || n!=ArraySize(highs) || !MathIsValidNumber(atr) || atr<=0) return false;
   double lo=lows[0],hi=highs[0],smallest=highs[0]-lows[0];
   double a[],b[]; ArrayCopy(a,lows); ArrayCopy(b,highs);
   for(int j=0;j<n;j++)
   {
      if(!MathIsValidNumber(a[j]) || !MathIsValidNumber(b[j]) || a[j]<=0 || a[j]>b[j]) return false;
      lo=MathMax(lo,a[j]); hi=MathMin(hi,b[j]); smallest=MathMin(smallest,b[j]-a[j]);
      for(int k=j;k>0 && a[k]<a[k-1];k--) { double t=a[k];a[k]=a[k-1];a[k-1]=t; t=b[k];b[k]=b[k-1];b[k-1]=t; }
   }
   double start=a[0],end=b[0],united=0;
   for(int j=1;j<n;j++) { if(a[j]>end) { united+=end-start;start=a[j];end=b[j]; } else end=MathMax(end,b[j]); }
   united+=end-start; double width=MathMax(0.0,hi-lo); bool nested=false;
   for(int j=0;j<n;j++) { bool inside=true;for(int k=0;k<n;k++) if(a[k]>a[j] || b[k]<b[j]) inside=false; if(inside) nested=true; }
   g.intersection=hi>=lo; g.lower=g.intersection?lo:0; g.upper=g.intersection?hi:0;
   g.iou=united>0?width/united:0; g.coefficient=smallest>0?width/smallest:0;
   g.separation_atr=MathMax(0.0,lo-hi)/atr;g.width_atr=width/atr;
   g.kind=width>0?(nested?"NESTED":"EXACT"):lo==hi?"LEVEL":g.separation_atr<=.10?"PROXIMITY":"NONE";
   return MathIsValidNumber(g.iou) && MathIsValidNumber(g.coefficient) && MathIsValidNumber(g.separation_atr) && MathIsValidNumber(g.width_atr);
}
#endif
