// Firely .NET SDK FHIRPath runner (Hl7.Fhir.R4 / Hl7.Fhir.Base): what quantity =, ~, <, > and
// toQuantity(unit) do inside the SDK's FHIRPath engine. dotnet run -- cases.jsonl out.jsonl
using System.Text.Json.Nodes;
using Hl7.Fhir.FhirPath;
using Hl7.Fhir.Model;

var ver = typeof(Hl7.Fhir.Model.Base).Assembly.GetName().Version?.ToString() ?? "?";
var impl = $"firely-net-sdk@{ver}";
var input = new Patient();
static string Lit(string u) => "'" + u.Replace("\\", "\\\\").Replace("'", "\\'") + "'";
static string Q(string v, string u) => $"({v} {Lit(u)})";
using var w = new StreamWriter(args.Length > 1 ? args[1] : "/dev/stdout");
foreach (var line in File.ReadLines(args[0]))
{
    if (string.IsNullOrWhiteSpace(line)) continue;
    var c = JsonNode.Parse(line)!.AsObject();
    string S(string k) => c[k]?.GetValue<string>() ?? "";
    var r = new JsonObject { ["id"] = S("id"), ["impl"] = impl, ["op"] = S("op"), ["status"] = "ok",
        ["valid"] = null, ["value"] = null, ["unit"] = null, ["commensurable"] = null, ["msg"] = "" };
    string expr = "";
    try
    {
        switch (S("op"))
        {
            case "convert":
            {
                expr = $"{Q(S("value"), S("from"))}.toQuantity({Lit(S("to"))})";
                var v = input.Select(expr).ToList();
                if (v.Count == 1 && v[0] is Hl7.Fhir.Model.Quantity q) { r["value"] = q.Value?.ToString(System.Globalization.CultureInfo.InvariantCulture); r["unit"] = q.Code ?? q.Unit; }
                else if (v.Count == 1) r["value"] = v[0].ToString();
                else r["status"] = "rejected";
                break;
            }
            case "commensurable":
            {
                expr = $"{Q("1", S("from"))}.convertsToQuantity({Lit(S("to"))})";
                var v = input.Select(expr).ToList();
                r["commensurable"] = v.Count == 1 && v[0] is FhirBoolean b && b.Value == true;
                break;
            }
            case "compare":
            {
                expr = $"{Q(S("value"), S("from"))} {S("cmp")} {Q(S("value2"), S("to"))}";
                var v = input.Select(expr).ToList();
                r["value"] = v.Count == 0 ? "empty" : (v[0] is FhirBoolean fb ? (fb.Value == true ? "true" : "false") : v[0].ToString()!.ToLowerInvariant());
                break;
            }
            case "fhirpath":
            {
                // corpus/FHIRPATH_RULES.md: optional Observation.valueQuantity from the obs_* fields given
                expr = S("expr");
                Base focus = input;
                if (c.ContainsKey("obs_value"))
                {
                    var q = new Hl7.Fhir.Model.Quantity { Value = decimal.Parse(S("obs_value"), System.Globalization.CultureInfo.InvariantCulture) };
                    if (c.ContainsKey("obs_unit")) q.Unit = S("obs_unit");
                    if (c.ContainsKey("obs_system")) q.System = S("obs_system");
                    if (c.ContainsKey("obs_code")) q.Code = S("obs_code");
                    focus = new Observation { Status = ObservationStatus.Final, Code = new CodeableConcept { Text = "x" }, Value = q };
                }
                var v = focus.Select(expr).ToList();
                if (v.Count == 0) { r["value"] = "empty"; r["rtype"] = "empty"; }
                else if (v.Count > 1) { r["value"] = "multiple:" + v.Count; r["rtype"] = "other"; }
                else if (v[0] is FhirBoolean fb) { r["value"] = fb.Value == true ? "true" : "false"; r["rtype"] = "boolean"; }
                else if (v[0] is Hl7.Fhir.Model.Quantity qq) { r["value"] = qq.Value?.ToString(System.Globalization.CultureInfo.InvariantCulture); r["unit"] = qq.Code ?? qq.Unit; r["rtype"] = "quantity"; }
                else if (v[0].GetType().Name.Contains("Boolean")) { r["value"] = v[0].ToString()!.ToLowerInvariant(); r["rtype"] = "boolean"; }  // FPBoolean (computed result)
                else { r["value"] = v[0].GetType().Name + ":" + v[0].ToString(); r["rtype"] = "other"; }
                break;
            }
            default: r["status"] = "unsupported"; break;  // no validate / canonical in FHIRPath
        }
    }
    catch (Exception e) { r["status"] = "rejected"; r["msg"] = $"{e.GetType().Name}: {e.Message}"; }
    r["expr"] = expr;
    w.WriteLine(r.ToJsonString());
}
