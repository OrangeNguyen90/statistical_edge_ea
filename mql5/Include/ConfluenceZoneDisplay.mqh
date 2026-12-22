#ifndef CONFLUENCE_ZONE_DISPLAY
#define CONFLUENCE_ZONE_DISPLAY
#include "ConfluenceZoneCore.mqh"
#include "UnifiedSignalCore.mqh"
#include "EdgeStop.mqh"

// Chart and append-only observation journal. No trade/risk/account operations.
int cz_journal=INVALID_HANDLE,cz_object_count=0,cz_object_limit=2000;
int unified_journal=INVALID_HANDLE;
bool cz_failed=false;
string cz_prefix="";
ENUM_TIMEFRAMES cz_frames[3];

bool CZInitialize(ENUM_TIMEFRAMES base,bool auto_map,ENUM_TIMEFRAMES middle,ENUM_TIMEFRAMES high,int object_limit)
{
   cz_frames[0]=base;
   cz_frames[1]=auto_map?(base==PERIOD_M5?PERIOD_H1:PERIOD_H4):middle;
   cz_frames[2]=auto_map?PERIOD_D1:high;
   if(object_limit<20 || object_limit>10000 || (auto_map && base!=PERIOD_M5 && base!=PERIOD_M15)) return false;
   for(int k=0;k<3;k++)
      if(CZTimeframe(PeriodSeconds(cz_frames[k]))=="" || (k>0 && PeriodSeconds(cz_frames[k])<=PeriodSeconds(cz_frames[k-1]))) return false;
   cz_object_limit=object_limit;
   string suffix=StringFormat("%I64d_%I64u",ChartID(),GetMicrosecondCount());
   cz_prefix="CZ_"+suffix+"_";
   string name="ICT_confluence_"+suffix+".csv";
   if(FileIsExist(name)) return false;
   cz_journal=FileOpen(name,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
   if(cz_journal==INVALID_HANDLE) return false;
   ResetLastError();
   uint n=FileWrite(cz_journal,"contract","symbol","signal_utc_epoch","record_type","id","timeframe","kind","direction",
      "lower","upper","origin_utc","confirmed_utc","updated_utc","expires_utc","state","touches","depth",
      "touched_utc","filled_utc","invalidated_utc","event_group","parents","iou","overlap_coefficient",
      "distance_atr","width_atr","reason","execution_allowed");
   FileFlush(cz_journal);
   if(n==0 || GetLastError()!=0) { FileClose(cz_journal);cz_journal=INVALID_HANDLE;return false; }
   Print("Confluence journal: MQL5/Files/",name," | ",CZ_CONTRACT," | SIGNAL ONLY");
   string signal_name="ICT_unified_"+suffix+".csv";
   if(FileIsExist(signal_name)) { CZClose();return false; }
   unified_journal=FileOpen(signal_name,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
   if(unified_journal==INVALID_HANDLE) { CZClose();return false; }
   ResetLastError();
   n=FileWrite(unified_journal,"contract","symbol","signal_utc_epoch","state","reason","direction",
      "zone_id","lower","upper","target_reference","decision","probability","execution_allowed");
   FileFlush(unified_journal);
   if(n==0 || GetLastError()!=0) { CZClose();return false; }
   Print("Unified signal journal: MQL5/Files/",signal_name);
   return true;
}
void CZClose()
{
   if(unified_journal!=INVALID_HANDLE) { FileFlush(unified_journal);FileClose(unified_journal);unified_journal=INVALID_HANDLE; }
   if(cz_journal!=INVALID_HANDLE) { FileFlush(cz_journal);FileClose(cz_journal);cz_journal=INVALID_HANDLE; }
   // Historical objects are retained on detach, never removed based on later outcomes.
}
string CZObjectName(string id)
{
   uint a=2166136261,b=2166136263;
   for(int j=0;j<StringLen(id);j++) { uint c=(uint)StringGetCharacter(id,j);a=(a^c)*16777619;b=(b^c)*16777619; }
   return cz_prefix+IntegerToString((long)a)+"_"+IntegerToString((long)b);
}
bool CZDraw(string id,datetime from,datetime to,double lower,double upper,color tint,string tooltip,int offset)
{
   string name=CZObjectName(id); bool exists=ObjectFind(0,name)>=0;
   if(!exists && cz_object_count>=cz_object_limit) return true; // journal/dashboard disclose capacity
   if(exists && ObjectGetString(0,name,OBJPROP_TEXT)!=id) return false; // hash collision, never overwrite
   datetime left=from+offset*60,right=to+offset*60;
   if(exists) left=(datetime)ObjectGetInteger(0,name,OBJPROP_TIME,0); // preserve first observation
   if(right<=left) right=left+1;
   if(!exists)
   {
      ENUM_OBJECT type=lower==upper?OBJ_TREND:OBJ_RECTANGLE;
      if(!ObjectCreate(0,name,type,0,left,lower,right,upper)) return false;
      if(!ObjectSetString(0,name,OBJPROP_TEXT,id)) return false;
      cz_object_count++;
   }
   if(!ObjectMove(0,name,0,left,lower) || !ObjectMove(0,name,1,right,upper)) return false;
   if(!ObjectSetInteger(0,name,OBJPROP_COLOR,tint) || !ObjectSetInteger(0,name,OBJPROP_BACK,true) ||
      !ObjectSetInteger(0,name,OBJPROP_SELECTABLE,false) || !ObjectSetInteger(0,name,OBJPROP_WIDTH,1) ||
      !ObjectSetString(0,name,OBJPROP_TOOLTIP,tooltip)) return false;
   if(lower==upper) return ObjectSetInteger(0,name,OBJPROP_RAY_RIGHT,false);
   return ObjectSetInteger(0,name,OBJPROP_FILL,false);
}
bool CZRead(ENUM_TIMEFRAMES tf,datetime signal,int offset,MqlRates &rates[],string &reason)
{
   if(!SeriesInfoInteger(_Symbol,tf,SERIES_SYNCHRONIZED)) { reason="history_not_synchronized";return false; }
   ArraySetAsSeries(rates,false);
   datetime stop=signal+offset*60-PeriodSeconds(tf);
   if(CopyRates(_Symbol,tf,stop,CZ_LOOKBACK,rates)!=CZ_LOOKBACK) { reason="missing_closed_history";return false; }
   for(int j=0;j<CZ_LOOKBACK;j++) rates[j].time-=offset*60;
   return true;
}
bool CZRecordZone(datetime signal,const CZZone &z)
{
   return FileWrite(cz_journal,CZ_CONTRACT,_Symbol,(long)signal,"ZONE",z.id,z.tf,z.kind,z.direction,
      DoubleToString(z.lower,16),DoubleToString(z.upper,16),(long)z.created,(long)z.confirmed,(long)z.updated,(long)z.expires,
      z.state,z.touches,DoubleToString(z.depth,16),(long)z.touched,(long)z.filled,(long)z.invalidated,
      z.event_group,z.parents,"","","","","research_only",0)>0;
}
bool CZRecordOverlap(datetime signal,CZZone &z[],int &members[],double atr,int direction,int offset,int &direct,int &near,string &first)
{
   int n=ArraySize(members);double lows[],highs[];ArrayResize(lows,n);ArrayResize(highs,n);
   string id="",types="";datetime confirmed=0,until=signal;
   for(int k=0;k<n;k++)
   {
      CZZone zone=z[members[k]];lows[k]=zone.lower;highs[k]=zone.upper;
      if(k>0) { id+="&";types+="+"; } id+=zone.id;types+=zone.tf+" "+zone.kind;
      if(zone.confirmed>confirmed) confirmed=zone.confirmed;
   }
   CZGeometry g; if(!CZSpatial(lows,highs,atr,g)) return false;
   if(g.kind=="NONE") return true;
   if(g.kind=="PROXIMITY") near++; else if(z[members[0]].direction==direction) direct++;
   if(FileWrite(cz_journal,CZ_CONTRACT,_Symbol,(long)signal,"CONFLUENCE",id,types,g.kind,z[members[0]].direction,
      g.intersection?DoubleToString(g.lower,16):"N/A",g.intersection?DoubleToString(g.upper,16):"N/A",
      "",(long)confirmed,(long)signal,"","DESCRIPTIVE","","","","","","",id,
      DoubleToString(g.iou,16),DoubleToString(g.coefficient,16),DoubleToString(g.separation_atr,16),DoubleToString(g.width_atr,16),
      "no_validated_probability",0)==0) return false;
   // Proximity is journalled but never painted as an intersection.
   if(g.intersection)
   {
      if(!CZDraw("intersection/"+id,signal,until,g.lower,g.upper,clrGold,
         "OBSERVED AT "+TimeToString(signal)+"Z | "+types+" | "+g.kind+" | probability=N/A",offset)) return false;
      if(first=="") first=types+" "+g.kind+" ["+DoubleToString(g.lower,_Digits)+", "+DoubleToString(g.upper,_Digits)+"]";
   }
   return true;
}
string CZObserve(datetime signal,int offset)
{
   if(cz_failed || cz_journal==INVALID_HANDLE) return "CZ BLOCKED: journal/chart failure; restart and review required";
   MqlRates recent[3];
   CZZone all[];CZFrame f[3];string reason="";MqlRates trigger;ZeroMemory(trigger);
   ResetLastError();
   for(int k=0;k<3;k++)
   {
      MqlRates rates[];CZZone zones[];
      if(!CZRead(cz_frames[k],signal,offset,rates,reason) || !CZScan(rates,PeriodSeconds(cz_frames[k]),signal,f[k],zones,reason) ||
         (k==0 && f[k].available!=signal))
      {
         if(reason=="") reason="base_not_exact_close";
         ResetLastError();
         if(FileWrite(cz_journal,CZ_CONTRACT,_Symbol,(long)signal,"BLOCKED","",EnumToString(cz_frames[k]),"",0,
            "","","","","","","","","","","","","","","","","","",reason,0)==0) cz_failed=true;
         FileFlush(cz_journal);
         if(GetLastError()!=0) cz_failed=true;
         return "CZ BLOCKED: "+EnumToString(cz_frames[k])+":"+reason+" | old drawings are historical only";
      }
      if(k==0)
      {
         for(int b=0;b<3;b++) recent[b]=rates[ArraySize(rates)-3+b];
         trigger=recent[2];
      }
      for(int j=0;j<ArraySize(zones);j++) CZAppend(all,zones[j]);
   }
   bool aligned=f[1].direction!=0 && f[1].direction==f[2].direction;
   int active[],active_count=0;
   for(int j=0;j<ArraySize(all);j++)
   {
      if(!CZRecordZone(signal,all[j])) { cz_failed=true;break; }
      bool live=CZActive(all[j]) && all[j].expires>signal;
      if(live) { ArrayResize(active,active_count+1);active[active_count++]=j; }
      string name=CZObjectName(all[j].id);
      if(live || ObjectFind(0,name)>=0)
      {
         color tint=live?(all[j].direction==1?clrSeaGreen:clrIndianRed):clrDimGray;
         if(!CZDraw(all[j].id,all[j].confirmed,all[j].updated,all[j].lower,all[j].upper,tint,
            all[j].tf+" "+all[j].kind+" "+all[j].state+" | "+all[j].id+" | OHLC proxy | probability=N/A",offset)) { cz_failed=true;break; }
      }
   }
   int direct=0,near=0;string first="";int direction=aligned?f[2].direction:0;
   for(int a=0;a<active_count && !cz_failed;a++) for(int b=a+1;b<active_count && !cz_failed;b++)
   {
      CZZone x=all[active[a]],y=all[active[b]];
      if(x.direction!=y.direction || (x.tf==y.tf && x.kind==y.kind)) continue;
      int pair[2];pair[0]=active[a];pair[1]=active[b];
      if(!CZRecordOverlap(signal,all,pair,f[0].atr,direction,offset,direct,near,first)) cz_failed=true;
   }
   for(int a=0;a<active_count && !cz_failed;a++) if(all[active[a]].kind=="OB")
      for(int b=0;b<active_count && !cz_failed;b++) if(all[active[b]].kind=="FVG" && all[active[a]].direction==all[active[b]].direction)
         for(int c=0;c<active_count && !cz_failed;c++) if(all[active[c]].kind=="OTE" && all[active[a]].direction==all[active[c]].direction)
         {
            int triple[3];triple[0]=active[a];triple[1]=active[b];triple[2]=active[c];
            if(!CZRecordOverlap(signal,all,triple,f[0].atr,direction,offset,direct,near,first)) cz_failed=true;
         }
   ResetLastError(); FileFlush(cz_journal);
   if(GetLastError()!=0) cz_failed=true;
   if(cz_failed) return "CZ BLOCKED: journal/chart operation failed";
   UnifiedSignal unified;
   if(!UnifiedSelect(f,all,trigger,PeriodSeconds(cz_frames[0]),signal,unified))
      return "SIGNAL BLOCKED: invalid signal inputs";
   ResetLastError();
   uint signal_written=FileWrite(unified_journal,UNIFIED_CONTRACT,_Symbol,(long)signal,unified.state,unified.reason,
      unified.direction,unified.zone_id,unified.lower>0?DoubleToString(unified.lower,16):"N/A",
      unified.upper>0?DoubleToString(unified.upper,16):"N/A",
      unified.target_reference>0?DoubleToString(unified.target_reference,16):"N/A","NO TRADE","N/A",0);
   FileFlush(unified_journal);
   if(signal_written==0 || GetLastError()!=0) { cz_failed=true;return "SIGNAL BLOCKED: journal failure"; }
   if(unified.direction!=0 && cz_object_count<cz_object_limit)
   {
      string label=CZObjectName("signal/"+IntegerToString((long)signal));
      datetime observed=signal+offset*60;
      if(!ObjectCreate(0,label,OBJ_TEXT,0,observed,trigger.close) ||
         !ObjectSetString(0,label,OBJPROP_TEXT,unified.state+" (research)") ||
         !ObjectSetString(0,label,OBJPROP_TOOLTIP,unified.reason+" | NO TRADE | probability=N/A") ||
         !ObjectSetInteger(0,label,OBJPROP_COLOR,unified.direction==1?clrLimeGreen:clrTomato) ||
         !ObjectSetInteger(0,label,OBJPROP_FONTSIZE,8))
      { cz_failed=true;return "SIGNAL BLOCKED: chart failure"; }
      cz_object_count++;
   }
   ChartRedraw();
   string state=aligned && direct>0?"WAIT: entry/cost/model evidence missing":"NO TRADE: context conflict or no aligned intersection";
   long stops=0;
   double tick=0,ref=0;
   if(unified.direction!=0 && SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,stops) &&
      SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE,tick))
      ref=EdgeReference(recent,signal,PeriodSeconds(cz_frames[0]),unified.direction,f[0].atr,tick,_Point,stops);
   return "\nResearch signal: "+unified.state+" | Decision: NO TRADE\n"+unified.reason+
      "\n3-bar invalidation proxy (not SL): "+(ref>0?DoubleToString(ref,_Digits):"N/A")+
      "\nReference zone: "+(unified.lower>0?DoubleToString(unified.lower,_Digits)+" .. "+DoubleToString(unified.upper,_Digits):"N/A")+
      " | target proxy: "+(unified.target_reference>0?DoubleToString(unified.target_reference,_Digits):"N/A")+
      "\nEntry / SL / TP / net RR: N/A (quote/cost/risk plan not qualified)"+
      "\nCZ "+CZ_CONTRACT+" | "+state+"\n"+
      EnumToString(cz_frames[2])+" bias="+IntegerToString(f[2].direction)+" | "+EnumToString(cz_frames[1])+" context="+IntegerToString(f[1].direction)+
      " | LTF="+IntegerToString(f[0].direction)+"\nActive zones="+IntegerToString(active_count)+" aligned intersections="+IntegerToString(direct)+
      " proximity="+IntegerToString(near)+"\n"+first+
      "\nScore / P(win) / CI / N / EV / RR: N/A | SMT / time/news: N/A"+
      "\nSwing liquidity is an OHLC proxy | HTF high taken="+(f[2].high_taken?"yes":"no")+" low taken="+(f[2].low_taken?"yes":"no")+
      "\nObjects="+IntegerToString(cz_object_count)+"/"+IntegerToString(cz_object_limit)+(cz_object_count>=cz_object_limit?" DISPLAY CAP REACHED (journal complete)":"")+
      "\nOld rectangles are historical observations; never order authorization.";
}
#endif
