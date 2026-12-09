// HAPI FHIR runners (pinned via hapi-fhir-bom in pom.xml). Two modes:
//
//   java -cp ... RunHapi ucumutil cases.jsonl out.jsonl
//     ca.uhn.fhir.jpa.model.util.UcumServiceUtil.getCanonicalForm(system, value, code): the normalisation HAPI JPA
//     applies to Quantity values when indexing and searching with normalized quantity search enabled
//     (StorageSettings.setNormalizedQuantitySearchLevel(NORMALIZED_QUANTITY_SEARCH_SUPPORTED/STORAGE_SUPPORTED)).
//     op "canonical" only (value + unit -> canonical value + canonical unit). Other ops: unsupported.
//
//   java -cp ... RunHapi fhirpath-r4 cases.jsonl out.jsonl
//     FhirContext.forR4().newFhirPath(): the FHIRPath engine a HAPI R4 application gets (FhirPathR4 wrapping
//     org.hl7.fhir.r4.fhirpath.FHIRPathEngine over HapiWorkerContext). ops: fhirpath, convert (toQuantity(unit)),
//     commensurable (convertsToQuantity(unit)).
import ca.uhn.fhir.context.FhirContext;
import ca.uhn.fhir.fhirpath.IFhirPath;
import ca.uhn.fhir.jpa.model.util.UcumServiceUtil;
import org.fhir.ucum.Pair;
import org.hl7.fhir.r4.model.Base;
import org.hl7.fhir.r4.model.BooleanType;
import org.hl7.fhir.r4.model.CodeableConcept;
import org.hl7.fhir.r4.model.Observation;
import org.hl7.fhir.r4.model.Quantity;

import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.List;
import java.util.Map;

public class RunHapi {
  static final String UCUM = "http://unitsofmeasure.org";

  public static void main(String[] a) throws Exception {
    String mode = a[0];
    String hapi = FlatJson.mavenVersion("ca.uhn.hapi.fhir", "hapi-fhir-base");
    String ucum = FlatJson.mavenVersion("org.fhir", "ucum");
    String core = FlatJson.mavenVersion("ca.uhn.hapi.fhir", "org.hl7.fhir.r4");
    String impl;
    IFhirPath fp = null;
    if (mode.equals("ucumutil")) {
      impl = "hapi-UcumServiceUtil@" + hapi + " (ucum-java " + ucum + ")";
    } else if (mode.equals("fhirpath-r4")) {
      impl = "hapi-FhirPathR4@" + hapi + " (org.hl7.fhir.r4 " + core + ", ucum-java " + ucum + ")";
      fp = FhirContext.forR4().newFhirPath();
    } else throw new IllegalArgumentException(mode);
    List<String> lines = Files.readAllLines(Paths.get(a[1]), StandardCharsets.UTF_8);
    try (PrintWriter w = new PrintWriter(new OutputStreamWriter(new FileOutputStream(a[2]), StandardCharsets.UTF_8))) {
      for (String line : lines) {
        if (line.isBlank()) continue;
        Map<String, String> c = FlatJson.parse(line);
        String op = c.get("op"), status = "ok", value = null, unit = null, msg = "", rtype = null, expr = null;
        Boolean comm = null;
        try {
          if (mode.equals("ucumutil")) {
            if (op.equals("canonical")) {
              Pair p = UcumServiceUtil.getCanonicalForm(UCUM, new BigDecimal(c.getOrDefault("value", "1")), c.get("unit"));
              if (p == null) { status = "rejected"; msg = "getCanonicalForm returned null (not normalised)"; }
              else { value = p.getValue() == null ? null : p.getValue().asDecimal(); unit = p.getCode(); }
            } else status = "unsupported";
          } else {
            Base focus;
            switch (op) {
              case "fhirpath": expr = c.get("expr"); focus = observation(c); break;
              case "convert": expr = "(" + c.get("value") + " " + FlatJson.lit(c.get("from")) + ").toQuantity(" + FlatJson.lit(c.get("to")) + ")"; focus = observation(c); break;
              case "commensurable": expr = "(1 " + FlatJson.lit(c.get("from")) + ").convertsToQuantity(" + FlatJson.lit(c.get("to")) + ")"; focus = observation(c); break;
              default: focus = null;
            }
            if (focus == null) status = "unsupported";
            else {
              List<Base> r = fp.evaluate(focus, expr, Base.class);
              String[] n = norm(r);
              value = n[0]; unit = n[1]; rtype = n[2];
              if (op.equals("convert") && !"quantity".equals(rtype)) { status = "rejected"; msg = "toQuantity gave " + value; value = null; }
              if (op.equals("commensurable")) { comm = "true".equals(value); if (!"boolean".equals(rtype)) { status = "rejected"; msg = "convertsToQuantity gave " + value; } value = null; }
            }
          }
        } catch (Exception e) {
          status = "rejected";
          msg = e.getClass().getSimpleName() + ": " + e.getMessage();
        }
        w.println(FlatJson.out(c.get("id"), impl, op, status, null, value, unit, comm, msg, rtype, expr));
      }
    }
  }

  /** Observation with valueQuantity from the obs_* fields given (corpus/FHIRPATH_RULES.md), else an empty Observation. */
  static Observation observation(Map<String, String> c) {
    Observation o = new Observation();
    o.setStatus(Observation.ObservationStatus.FINAL);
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

  /** {value, unit, rtype} for a FHIRPath result collection. */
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
