import java.util.LinkedHashMap;
import java.util.Map;

/** Minimal reader/writer for the flat {"k": "string"} runner protocol (runners/README.md). No dependencies. */
final class FlatJson {
  private FlatJson() {}

  static Map<String, String> parse(String s) {
    Map<String, String> m = new LinkedHashMap<>();
    int i = s.indexOf('{') + 1;
    while (true) {
      i = s.indexOf('"', i);
      if (i < 0) break;
      StringBuilder k = new StringBuilder();
      i = str(s, i, k);
      i = s.indexOf(':', i) + 1;
      while (Character.isWhitespace(s.charAt(i))) i++;
      if (s.charAt(i) == '"') {
        StringBuilder v = new StringBuilder();
        i = str(s, i, v);
        m.put(k.toString(), v.toString());
      } else {
        int j = i;
        while (j < s.length() && ",}".indexOf(s.charAt(j)) < 0) j++;
        m.put(k.toString(), s.substring(i, j).trim());
        i = j;
      }
    }
    return m;
  }

  private static int str(String s, int i, StringBuilder out) {
    i++;
    while (s.charAt(i) != '"') {
      char c = s.charAt(i++);
      if (c == '\\') {
        char e = s.charAt(i++);
        switch (e) {
          case 'n': out.append('\n'); break;
          case 't': out.append('\t'); break;
          case 'u': out.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); i += 4; break;
          default: out.append(e);
        }
      } else out.append(c);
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

  /** One output line in the runner protocol. */
  static String out(String id, String impl, String op, String status, Boolean valid, String value, String unit,
                    Boolean comm, String msg, String rtype, String expr) {
    return "{\"id\":" + q(id) + ",\"impl\":" + q(impl) + ",\"op\":" + q(op) + ",\"status\":" + q(status)
        + ",\"valid\":" + b(valid) + ",\"value\":" + q(value) + ",\"unit\":" + q(unit) + ",\"commensurable\":" + b(comm)
        + ",\"msg\":" + q(msg) + ",\"rtype\":" + q(rtype) + ",\"expr\":" + q(expr) + "}";
  }

  /** FHIRPath string literal. */
  static String lit(String u) { return "'" + u.replace("\\", "\\\\").replace("'", "\\'") + "'"; }

  /** Version of a Maven artifact on the classpath (from its pom.properties), or "?". */
  static String mavenVersion(String group, String artifact) {
    try (java.io.InputStream in = FlatJson.class.getResourceAsStream("/META-INF/maven/" + group + "/" + artifact + "/pom.properties")) {
      if (in == null) return "?";
      java.util.Properties p = new java.util.Properties();
      p.load(in);
      return p.getProperty("version", "?");
    } catch (Exception e) {
      return "?";
    }
  }
}
