// org.hl7.fhir.core FHIRPathEngine (R5 model) runner, set up the way the FHIR Validator sets it up:
// a SimpleWorkerContext with a UcumEssenceService loaded from the ucum-essence.xml on the classpath
// (ValidationEngine: context.setUcumService(new UcumEssenceService(classLoader.getResourceAsStream("ucum-essence.xml")))).
//   java -cp ... RunCore cases.jsonl out.jsonl
// ops: fhirpath (corpus/FHIRPATH_RULES.md), convert (toQuantity(unit)), commensurable (convertsToQuantity(unit)).
import org.fhir.ucum.UcumEssenceService;
import org.hl7.fhir.r5.context.SimpleWorkerContext;
import org.hl7.fhir.r5.fhirpath.FHIRPathEngine;
import org.hl7.fhir.r5.model.Base;
import org.hl7.fhir.r5.model.BooleanType;
import org.hl7.fhir.r5.model.CodeableConcept;
import org.hl7.fhir.r5.model.Enumerations;
import org.hl7.fhir.r5.model.Observation;
import org.hl7.fhir.r5.model.Quantity;

import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.List;
import java.util.Map;

public class RunCore {
  public static void main(String[] a) throws Exception {
    SimpleWorkerContext ctx = new SimpleWorkerContext.SimpleWorkerContextBuilder().fromNothing();
    try (InputStream ue = RunCore.class.getClassLoader().getResourceAsStream("ucum-essence.xml")) {
      ctx.setUcumService(new UcumEssenceService(ue));
    }
    FHIRPathEngine fp = new FHIRPathEngine(ctx);
    String impl = "hl7-core-FHIRPathEngine-r5@" + FlatJson.mavenVersion("ca.uhn.hapi.fhir", "org.hl7.fhir.r5")
        + " (ucum-java " + FlatJson.mavenVersion("org.fhir", "ucum") + ", essence " + ctx.getUcumService().ucumIdentification().getVersion() + ")";
    List<String> lines = Files.readAllLines(Paths.get(a[0]), StandardCharsets.UTF_8);
    try (PrintWriter w = new PrintWriter(new OutputStreamWriter(new FileOutputStream(a[1]), StandardCharsets.UTF_8))) {
      for (String line : lines) {
        if (line.isBlank()) continue;
        Map<String, String> c = FlatJson.parse(line);
        String op = c.get("op"), status = "ok", value = null, unit = null, msg = "", rtype = null, expr = null;
        Boolean comm = null;
        try {
          switch (op) {
            case "fhirpath": expr = c.get("expr"); break;
            case "convert": expr = "(" + c.get("value") + " " + FlatJson.lit(c.get("from")) + ").toQuantity(" + FlatJson.lit(c.get("to")) + ")"; break;
            case "commensurable": expr = "(1 " + FlatJson.lit(c.get("from")) + ").convertsToQuantity(" + FlatJson.lit(c.get("to")) + ")"; break;
            default: status = "unsupported";
          }
          if (expr != null) {
            List<Base> r = fp.evaluate(observation(c), expr);
            String[] n = norm(r);
            value = n[0]; unit = n[1]; rtype = n[2];
            if (op.equals("convert") && !"quantity".equals(rtype)) { status = "rejected"; msg = "toQuantity gave " + value; value = null; }
            if (op.equals("commensurable")) { comm = "true".equals(value); if (!"boolean".equals(rtype)) { status = "rejected"; msg = "convertsToQuantity gave " + value; } value = null; }
          }
        } catch (Exception e) {
          status = "rejected";
          msg = e.getClass().getSimpleName() + ": " + e.getMessage();
        }
        w.println(FlatJson.out(c.get("id"), impl, op, status, null, value, unit, comm, msg, rtype, expr));
      }
    }
  }

  static Observation observation(Map<String, String> c) {
    Observation o = new Observation();
    o.setStatus(Enumerations.ObservationStatus.FINAL);
    o.setCode(new CodeableConcept().setText("x"));
    if (c.containsKey("obs_value")) {
      Quantity q = new Quantity();
      q.setValue(new BigDecimal(c.get("obs_value")));
      if (c.containsKey("obs_unit")) q.setUnit(c.get("obs_unit"));
      if (c.containsKey("obs_system")) q.setSystem(c.get("obs_system"));
      if (c.containsKey("obs_code")) q.setCode(c.get("obs_code"));
      o.setValue(q);
    }
    return o;
  }

  static String[] norm(List<Base> r) {
    if (r.isEmpty()) return new String[] {"empty", null, "empty"};
    if (r.size() > 1) return new String[] {"multiple:" + r.size(), null, "other"};
    Base x = r.get(0);
    if (x instanceof BooleanType) return new String[] {String.valueOf(((BooleanType) x).booleanValue()), null, "boolean"};
    if (x instanceof Quantity) {
      Quantity q = (Quantity) x;
      return new String[] {q.getValue() == null ? null : q.getValue().toPlainString(), q.hasCode() ? q.getCode() : q.getUnit(), "quantity"};
    }
    return new String[] {x.fhirType() + ":" + x.primitiveValue(), null, "other"};
  }
}
