#property strict
#include "../../mql5/Include/TesterRisk.mqh"
// Artificial software fixtures only. No market or execution evidence.
void OnStart()
{
   EquityGuard g={};
   int errors=0;
   if(BudgetLots(10000,90,110,10,0.01,10,0.01)!=0.25) errors++;
   if(BudgetLots(100,90,110,10,0.01,10,0.01)!=0) errors++;
   if(BudgetLots(10000,90,109,10,0.01,10,0.01)!=0) errors++;
   if(BudgetLots(10000,90,110,0,0.01,10,0.01)!=0) errors++;
   if(!g.Update(86400,10000) || g.Update(86500,9900) || g.Update(86600,10000)) errors++;
   if(!g.Update(172800,10000) || g.Update(172801,9700) || g.Update(259200,10000)) errors++;
   Print("TesterRisk artificial failures=",errors);
}
