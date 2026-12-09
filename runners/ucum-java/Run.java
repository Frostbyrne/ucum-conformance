// ucum-java (org.fhir:ucum) runner. No build tool needed (JDK 11+ single-file launch):
//   java -cp ucum-<ver>.jar Run.java cases.jsonl out.jsonl
// Uses the ucum-essence.xml bundled inside the jar (the same file HAPI / org.hl7.fhir.core load).
import org.fhir.ucum.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public class Run {
  // Minimal parser for the flat {"k": "string", ...} case objects (no nested values in the protocol).
  static Map<String, String> parse(String s) {
    Map<String, String> m = new LinkedHashMap<>();
    int i = s.indexOf('{') + 1;
    while (true) {
      i = s.indexOf('"', i); if (i < 0) break;
      StringBuilder k = new StringBuilder(); i = str(s, i, k);
      i = s.indexOf(':', i) + 1;
      while (Character.isWhitespace(s.charAt(i))) i++;
      if (s.charAt(i) == '"') { StringBuilder v = new StringBuilder(); i = str(s, i, v); m.put(k.toString(), v.toString()); }
      else { int j = i; while (j < s.length() && ",}".indexOf(s.charAt(j)) < 0) j++; m.put(k.toString(), s.substring(i, j).trim()); i = j; }
    }
    return m;
  }
  static int str(String s, int i, StringBuilder out) {
    i++;
    while (s.charAt(i) != '"') {
      char c = s.charAt(i++);
      if (c == '\\') { char e = s.charAt(i++);
        switch (e) { case 'n': out.append('\n'); break; case 't': out.append('\t'); break;
          case 'u': out.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); i += 4; break;
          default: out.append(e); } }
      else out.append(c);
    }
    return i + 1;
  }
  static String q(String v) {
    if (v == null) return "null";
    StringBuilder b = new StringBuilder("\"");
    for (char c : v.toCharArray()) {
      if (c == '"' || c == '\\') b.append('\\').append(c);
      else if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
      else b.append(c);
    }
    return b.append('"').toString();
  }
  static String b(Boolean v) { return v == null ? "null" : v.toString(); }

  public static void main(String[] a) throws Exception {
    UcumService svc;
    try (InputStream in = UcumEssenceService.class.getResourceAsStream("/ucum-essence.xml")) {
      svc = new UcumEssenceService(in);
    }
    String ver = UcumEssenceService.class.getPackage().getImplementationVersion();
    if (ver == null) ver = System.getProperty("ucum.version", "unknown");
    String impl = "ucum-java@" + ver + " (essence " + svc.ucumIdentification().getVersion() + ")";
    List<String> lines = Files.readAllLines(Paths.get(a[0]), StandardCharsets.UTF_8);
    try (PrintWriter w = new PrintWriter(new OutputStreamWriter(a.length > 1 ? new FileOutputStream(a[1]) : System.out, StandardCharsets.UTF_8))) {
      for (String line : lines) {
        if (line.isBlank()) continue;
        Map<String, String> c = parse(line);
        String op = c.get("op"), status = "ok", value = null, unit = null, msg = "";
        Boolean valid = null, comm = null;
        try {
          switch (op) {
            case "validate": { String e = svc.validate(c.get("unit")); valid = e == null; msg = e == null ? "" : e; break; }
            case "convert": {
              Decimal d = svc.convert(new Decimal(c.get("value")), c.get("from"), c.get("to"));
              value = d.asDecimal(); break; }
            case "canonical": {
              Pair p = svc.getCanonicalForm(new Pair(new Decimal(c.getOrDefault("value", "1")), c.get("unit")));
              value = p.getValue().asDecimal(); unit = p.getCode(); break; }
            case "commensurable": comm = svc.isComparable(c.get("from"), c.get("to")); break;
            case "compare": {
              Decimal x = new Decimal(c.get("value"));
              Decimal y = svc.convert(new Decimal(c.get("value2")), c.get("to"), c.get("from"));
              int cmp = x.comparesTo(y);
              boolean r;
              switch (c.get("cmp")) { case "=": case "~": r = cmp == 0; break; case "<": r = cmp < 0; break; case ">": r = cmp > 0; break; default: throw new IllegalArgumentException("cmp"); }
              value = Boolean.toString(r); break; }
            default: status = "unsupported";
          }
        } catch (UcumException e) { status = "rejected"; msg = String.valueOf(e.getMessage()); }
        catch (Exception e) { status = "error"; msg = e.getClass().getSimpleName() + ": " + e.getMessage(); }
        w.println("{\"id\":" + q(c.get("id")) + ",\"impl\":" + q(impl) + ",\"op\":" + q(op) + ",\"status\":" + q(status)
          + ",\"valid\":" + b(valid) + ",\"value\":" + q(value) + ",\"unit\":" + q(unit) + ",\"commensurable\":" + b(comm)
          + ",\"msg\":" + q(msg) + "}");
      }
    }
  }
}
