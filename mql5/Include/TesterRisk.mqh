#ifndef TESTER_RISK_MQH
#define TESTER_RISK_MQH
bool Positive(double x) { return MathIsValidNumber(x) && x>0; }

// All cash amounts in deposit currency. Never round up to the broker minimum.
double BudgetLots(double equity,double loss,double gain,double fee,double minimum,double maximum,double step)
{
   if(!Positive(equity) || !Positive(loss) || !Positive(gain) || !Positive(fee) ||
      !Positive(minimum) || !Positive(maximum) || !Positive(step) || maximum<minimum ||
      !Positive(loss+fee) || gain-fee<loss+fee) return 0;
   double budget=equity*0.0025;
   double limit=MathMin(maximum,budget/(loss+fee));
   if(limit<minimum) return 0;
   double lots=NormalizeDouble(minimum+MathFloor((limit-minimum)/step)*step,8);
   if(!Positive(lots) || lots<minimum || lots>maximum || lots*(loss+fee)>budget) return 0;
   return lots;
}

struct EquityGuard
{
   long day;
   double peak,start;
   bool frozen,halted;
   bool Update(datetime utc,double equity)
   {
      long today=(long)utc/86400;
      if(utc<=0 || !Positive(equity) || today<day) halted=true;
      if(halted) return false;
      if(today!=day || start==0) { start=equity;day=today;frozen=false; }
      peak=MathMax(peak,equity);
      if(equity<=peak*0.97) halted=true;
      if(equity<=start*0.99) frozen=true;
      return !halted && !frozen;
   }
};
#endif
