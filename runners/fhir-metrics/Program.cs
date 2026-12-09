// Fhir.Metrics (Firely's UCUM library; used by Hl7.Fhir.Base for FHIRPath quantity equality/comparison)
// dotnet run -- cases.jsonl out.jsonl
using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using Fhir.Metrics;

var svc = FhirMetricService.Instance.Value;
var ver = typeof(FhirMetricService).Assembly.GetName().Version?.ToString() ?? "?";
var impl = $"Fhir.Metrics@{ver}";
const string UCUM = "http://unitsofmeasure.org";
using var w = new StreamWriter(args.Length > 1 ? args[1] : "/dev/stdout");
foreach (var line in File.ReadLines(args[0]))
{
    if (string.IsNullOrWhiteSpace(line)) continue;
    var c = JsonNode.Parse(line)!.AsObject();
    string S(string k) => c[k]?.GetValue<string>() ?? "";
    var r = new JsonObject { ["id"] = S("id"), ["impl"] = impl, ["op"] = S("op"), ["status"] = "ok",
        ["valid"] = null, ["value"] = null, ["unit"] = null, ["commensurable"] = null, ["msg"] = "" };
    try
    {
        switch (S("op"))
        {
            case "validate":
                // No validate API: a successful canonicalisation of 1 <unit> is the closest observable.
                r["valid"] = svc.TryCanonicalize(("1", S("unit"), UCUM), out _);
                r["msg"] = "validate approximated by TryCanonicalize";
                break;
            case "convert":
                if (svc.TryConvertTo((S("value"), S("from"), UCUM), S("to"), out var cv)) { r["value"] = cv!.Value.value; r["unit"] = cv.Value.unit; }
                else r["status"] = "rejected";
                break;
            case "canonical":
                if (svc.TryCanonicalize((c.ContainsKey("value") ? S("value") : "1", S("unit"), UCUM), out var cn)) { r["value"] = cn!.Value.value; r["unit"] = cn.Value.unit; }
                else r["status"] = "rejected";
                break;
            case "commensurable":
                // no commensurability API. TryCompare is NOT dimension-checked (string-ordinal on canonical forms), so the
                // dimension-checked TryConvertTo is the faithful probe; TryCompare is exercised by op "compare".
                r["commensurable"] = svc.TryConvertTo(("1", S("from"), UCUM), S("to"), out _);
                r["msg"] = "commensurability approximated by TryConvertTo success";
                break;
            case "compare":
                if (svc.TryCompare((S("value"), S("from"), UCUM), (S("value2"), S("to"), UCUM), out var cmp) && cmp is int k)
                    r["value"] = (S("cmp") switch { "=" or "~" => k == 0, "<" => k < 0, ">" => k > 0, _ => throw new ArgumentException("cmp") }).ToString().ToLowerInvariant();
                else r["status"] = "rejected";
                break;
            default: r["status"] = "unsupported"; break;
        }
    }
    catch (Exception e) { r["status"] = "error"; var ie = e; while (ie.InnerException != null) ie = ie.InnerException; r["msg"] = $"{e.GetType().Name}: {e.Message} / inner {ie.GetType().Name}: {ie.Message}"; }
    w.WriteLine(r.ToJsonString());
}
