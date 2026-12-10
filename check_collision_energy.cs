using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using ThermoFisher.CommonCore.Data.Business;
using ThermoFisher.CommonCore.RawFileReader;

// For each .raw: report method collision-energy type, filter @hcd values,
// and per-scan trailer "HCD Energy" (setting) vs "HCD Energy V" (applied volts).
class P {
  static void Main(string[] files) {
    var inv = CultureInfo.InvariantCulture;
    foreach (var path in files) {
      var r = RawFileReaderAdapter.FileFactory(path);
      r.SelectInstrument(Device.MS, 1);
      var types = new SortedSet<string>();
      for (int m = 0; m < r.InstrumentMethodsCount; m++)
        foreach (var line in r.GetInstrumentMethod(m).Split('\n'))
          if (line.Contains("Collision Energy Type")) types.Add(line.Trim());
      var settings = new SortedDictionary<double,int>();
      int n = 0, distinctPairs = 0;
      var pairs = new HashSet<string>();
      double minRatio = double.MaxValue, maxRatio = 0;
      for (int s = r.RunHeaderEx.FirstSpectrum; s <= r.RunHeaderEx.LastSpectrum; s++) {
        if (!r.GetFilterForScanNumber(s).ToString().Contains("@hcd")) continue;
        var t = r.GetTrailerExtraInformation(s);
        double e = double.NaN, v = double.NaN;
        for (int i = 0; i < t.Length; i++) {
          var l = t.Labels[i].Trim();
          if (l == "HCD Energy:") double.TryParse(t.Values[i].Trim(), NumberStyles.Float, inv, out e);
          if (l == "HCD Energy V:") double.TryParse(t.Values[i].Trim(), NumberStyles.Float, inv, out v);
        }
        n++;
        if (!double.IsNaN(e)) settings[e] = settings.ContainsKey(e) ? settings[e] + 1 : 1;
        if (e > 0 && !double.IsNaN(v)) {
          minRatio = Math.Min(minRatio, v / e); maxRatio = Math.Max(maxRatio, v / e);
          pairs.Add(e + "|" + v);
        }
      }
      distinctPairs = pairs.Count;
      Console.WriteLine(string.Format(inv,
        "{0}\tinstrument={1}\tmethod=[{2}]\tmsn_scans={3}\tsettings={{{4}}}\tV/setting={5:F2}-{6:F2}\tdistinct(setting,V)={7}",
        System.IO.Path.GetFileName(path), r.GetInstrumentData().Model,
        string.Join("; ", types), n,
        string.Join(", ", settings.Select(kv => kv.Key + ":" + kv.Value)),
        minRatio, maxRatio, distinctPairs));
      r.Dispose();
    }
  }
}
