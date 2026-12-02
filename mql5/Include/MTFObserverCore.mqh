#ifndef MTF_OBSERVER_CORE
#define MTF_OBSERVER_CORE
#define OBSERVER_CONTRACT "mtf-observer-v1"

// Pure calculations. Chronological arrays, normalized UTC whole seconds.
// No account access, no order API, no predictive model.
bool ObserverFrame(MqlRates &r[], const int seconds, const datetime asof,
                   const bool base, int &mask, int &bias, int &gaps,
                   datetime &available, string &reason)
{
   mask=0; bias=0; gaps=0; available=0; reason="";
   if(seconds!=60 && seconds!=300 && seconds!=900 && seconds!=1800 &&
      seconds!=3600 && seconds!=14400 && seconds!=86400)
   { reason="unsupported_timeframe"; return false; }
   int count=ArraySize(r), visible=0;
   if(asof<=0) { reason="invalid_asof"; return false; }
   for(int j=0;j<count;j++)
   {
      if(r[j].time<=0 || (j>0 && r[j].time-r[j-1].time<seconds))
      { reason="unordered_or_overlapping"; return false; }
      if(r[j].time+seconds>asof) break; // do not read unclosed OHLC
      if(!MathIsValidNumber(r[j].open) || !MathIsValidNumber(r[j].high) ||
         !MathIsValidNumber(r[j].low) || !MathIsValidNumber(r[j].close) ||
         r[j].low<=0 || r[j].low>MathMin(r[j].open,r[j].close) ||
         r[j].high<MathMax(r[j].open,r[j].close) || r[j].tick_volume<0 || r[j].spread<0)
      { reason="invalid_bar"; return false; }
      visible++;
   }
   int required=base?21:20;
   if(visible<required) { reason="insufficient_closed_bars"; return false; }
   int i=visible-1;
   available=r[i].time+seconds;
   if(asof-available>=seconds || (base && available!=asof))
   { reason="stale_frame"; return false; }
   for(int j=i-required+2;j<=i;j++)
      if(r[j].time-r[j-1].time!=seconds) gaps++;
   if(base && gaps>0) { reason="base_history_gap"; return false; }
   double s10=0,s20=0,high_sum=0;
   for(int j=i-19;j<=i;j++) { s20+=r[j].close; if(j>=i-9) s10+=r[j].close; }
   if(!MathIsValidNumber(s10) || !MathIsValidNumber(s20))
   { reason="nonfinite_mean"; return false; }
   bias=(s10/10>s20/20)?1:((s10/10<s20/20)?-1:0);
   if(!base) return true;
   for(int j=i-20;j<=i;j++) high_sum+=r[j].high;
   if(!MathIsValidNumber(high_sum)) { reason="nonfinite_range"; return false; }
   MqlRates a=r[i-2],b=r[i-1],c=r[i];
   double body=MathAbs(c.close-c.open),span=c.high-c.low,atr=0;
   for(int j=i-13;j<=i;j++)
      atr+=MathMax(r[j].high-r[j].low,MathMax(MathAbs(r[j].high-r[j-1].close),MathAbs(r[j].low-r[j-1].close)));
   atr/=14;
   double hi=r[i-20].high,lo=r[i-20].low,hi5=r[i-5].high,lo5=r[i-5].low;
   double avg10=0,avg20=0,recent=0,earlier=0;
   for(int j=i-20;j<i;j++)
   {
      hi=MathMax(hi,r[j].high); lo=MathMin(lo,r[j].low); avg20+=r[j].close;
      if(j>=i-10) avg10+=r[j].close;
      if(j>=i-5) { hi5=MathMax(hi5,r[j].high); lo5=MathMin(lo5,r[j].low); recent+=r[j].high-r[j].low; }
      else earlier+=r[j].high-r[j].low;
   }
   avg10/=10; avg20/=20; recent/=5; earlier/=15;
   if(b.close<b.open && c.close>c.open && c.open<=b.close && c.close>=b.open) mask|=1<<0;
   if(b.close>b.open && c.close<c.open && c.open>=b.close && c.close<=b.open) mask|=1<<1;
   if(span>0 && body<=0.35*span)
   {
      double lower=MathMin(c.open,c.close)-c.low,upper=c.high-MathMax(c.open,c.close);
      if(lower>=MathMax(2*body,0.5*span) && c.close>c.low+0.5*span) mask|=1<<2;
      if(upper>=MathMax(2*body,0.5*span) && c.close<c.low+0.5*span) mask|=1<<3;
   }
   if(b.high<a.high && b.low>a.low)
   { if(c.close>a.high) mask|=1<<4; if(c.close<a.low) mask|=1<<5; }
   if(c.high>b.high && c.low<b.low && span>0)
   {
      if(b.close<b.open && c.close>=c.low+(2.0/3.0)*span) mask|=1<<6;
      if(b.close>b.open && c.close<=c.low+span/3) mask|=1<<7;
   }
   if(c.close>hi && b.close<=hi) mask|=1<<8;
   if(c.close<lo && b.close>=lo) mask|=1<<9;
   if(c.high>hi && c.close<hi && c.close<c.open) mask|=1<<11;
   if(c.low<lo && c.close>lo && c.close>c.open) mask|=1<<10;
   if(atr>0 && body>=0.5*atr)
   {
      if(c.low<lo5 && c.close>lo5 && c.close>c.open) mask|=1<<12;
      if(c.high>hi5 && c.close<hi5 && c.close<c.open) mask|=1<<13;
   }
   if(avg10>avg20 && b.close<b.open && c.close>b.high) mask|=1<<14;
   if(avg10<avg20 && b.close>b.open && c.close<b.low) mask|=1<<15;
   if(earlier>0 && recent<=0.65*earlier)
   { if(c.close>hi5) mask|=1<<16; if(c.close<lo5) mask|=1<<17; }
   if(atr>0 && body>=0.8*atr)
   { if(c.low>a.high && c.close>c.open) mask|=1<<18; if(c.high<a.low && c.close<c.open) mask|=1<<19; }
   return true;
}
#endif
