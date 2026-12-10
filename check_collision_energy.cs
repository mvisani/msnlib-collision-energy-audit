using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using ThermoFisher.CommonCore.Data.Business;
using ThermoFisher.CommonCore.RawFileReader;

// For each .raw: report method collision-energy type, filter @hcd values,
// and per-scan trailer "HCD Energy" (setting) vs "HCD Energy V" (applied volts).
// With "--scans" as first argument, print one TSV row per HCD scan instead:
// file, scan, ms_order, precursor_mz (activated ion from the scan event),
// mono_mz and charge (trailer), setting, volts, filter.
class P {
  static void Main(string[] args) {
    var inv = CultureInfo.InvariantCulture;
    bool perScan = args.Length > 0 && args[0] == "--scans";
    var files = perScan ? args.Skip(1).ToArray() : args;
    if (perScan) Console.WriteLine("file\tscan\tms_order\tprecursor_mz\tmono_mz\tcharge\tsetting\tvolts\tfilter");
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
        var filter = r.GetFilterForScanNumber(s);
        var filterText = filter.ToString();
        if (!filterText.Contains("@hcd")) continue;
        var t = r.GetTrailerExtraInformation(s);
        double e = double.NaN, v = double.NaN, mono = double.NaN;
        int z = 0;
        for (int i = 0; i < t.Length; i++) {
          var l = t.Labels[i].Trim();
          var val = t.Values[i].Trim();
          if (l == "HCD Energy:") double.TryParse(val, NumberStyles.Float, inv, out e);
          if (l == "HCD Energy V:") double.TryParse(val, NumberStyles.Float, inv, out v);
          if (l == "Monoisotopic M/Z:") double.TryParse(val, NumberStyles.Float, inv, out mono);
          if (l == "Charge State:") int.TryParse(val, NumberStyles.Integer, inv, out z);
        }
        if (perScan) {
          // The activated ion is the last reaction of the scan event (MS2: index 0, MS3: index 1, ...).
          var ev = r.GetScanEventForScanNumber(s);
          double prec = ev.MassCount > 0 ? ev.GetReaction(ev.MassCount - 1).PrecursorMass : double.NaN;
          Console.WriteLine(string.Format(inv, "{0}\t{1}\t{2}\t{3:F4}\t{4:F4}\t{5}\t{6}\t{7}\t{8}",
            System.IO.Path.GetFileName(path), s, (int)filter.MSOrder, prec, mono, z, e, v, filterText));
        }
        n++;
        if (!double.IsNaN(e)) settings[e] = settings.ContainsKey(e) ? settings[e] + 1 : 1;
        if (e > 0 && !double.IsNaN(v)) {
          minRatio = Math.Min(minRatio, v / e); maxRatio = Math.Max(maxRatio, v / e);
          pairs.Add(e + "|" + v);
        }
      }
      distinctPairs = pairs.Count;
      if (!perScan) Console.WriteLine(string.Format(inv,
        "{0}\tinstrument={1}\tmethod=[{2}]\tmsn_scans={3}\tsettings={{{4}}}\tV/setting={5:F2}-{6:F2}\tdistinct(setting,V)={7}",
        System.IO.Path.GetFileName(path), r.GetInstrumentData().Model,
        string.Join("; ", types), n,
        string.Join(", ", settings.Select(kv => kv.Key + ":" + kv.Value)),
        minRatio, maxRatio, distinctPairs));
      r.Dispose();
    }
  }
}
