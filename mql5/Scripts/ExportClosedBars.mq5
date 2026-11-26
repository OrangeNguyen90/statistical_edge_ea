#property script_show_inputs
#property strict

// Export BID candles only. The user must document the broker's historical
// server timezone separately; MqlRates.time alone does not encode an offset.
input ENUM_TIMEFRAMES Export_Timeframe = PERIOD_M5;
input int Closed_Bars = 10000;
input string Output_File = "EURUSD_M5.csv";

void OnStart()
{
   if(Closed_Bars < 21 || Closed_Bars > 1000000 || Output_File == "")
   {
      Print("Invalid Closed_Bars or Output_File");
      return;
   }
   MqlRates rates[];
   ArraySetAsSeries(rates, false);
   int copied = CopyRates(_Symbol, Export_Timeframe, 1, Closed_Bars, rates);
   if(copied != Closed_Bars)
   {
      PrintFormat("Incomplete history: requested=%d copied=%d error=%d", Closed_Bars, copied, GetLastError());
      return;
   }
   int handle = FileOpen(Output_File, FILE_WRITE | FILE_CSV | FILE_ANSI, ',');
   if(handle == INVALID_HANDLE)
   {
      Print("FileOpen failed: ", GetLastError());
      return;
   }
   FileWrite(handle, "timestamp", "symbol", "timeframe", "open", "high", "low", "close", "tick_volume", "spread_points");
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   string tf_name = StringSubstr(EnumToString(Export_Timeframe), 7); // strip PERIOD_
   for(int i = 0; i < copied; i++)
   {
      MqlDateTime stamp;
      TimeToStruct(rates[i].time, stamp);
      string time_text = StringFormat("%04d-%02d-%02dT%02d:%02d:%02d",
         stamp.year, stamp.mon, stamp.day, stamp.hour, stamp.min, stamp.sec);
      FileWrite(handle, time_text, _Symbol, tf_name, DoubleToString(rates[i].open, digits),
         DoubleToString(rates[i].high, digits), DoubleToString(rates[i].low, digits),
         DoubleToString(rates[i].close, digits), rates[i].tick_volume, rates[i].spread);
   }
   FileClose(handle);
   PrintFormat("Exported %d CLOSED %s bars for %s to MQL5/Files/%s",
      copied, EnumToString(Export_Timeframe), _Symbol, Output_File);
}
