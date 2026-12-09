// Shared JSONL plumbing: read cases from argv[1], write results to argv[2] (or stdout).
use serde_json::{json, Map, Value};
use std::io::{BufRead, BufReader, Write};

pub struct Out {
    pub status: &'static str,
    pub valid: Option<bool>,
    pub value: Option<String>,
    pub unit: Option<String>,
    pub commensurable: Option<bool>,
    pub msg: String,
}
impl Default for Out {
    fn default() -> Self { Out { status: "ok", valid: None, value: None, unit: None, commensurable: None, msg: String::new() } }
}
pub fn s<'a>(c: &'a Map<String, Value>, k: &str) -> &'a str { c.get(k).and_then(|v| v.as_str()).unwrap_or("") }
pub fn num(c: &Map<String, Value>, k: &str) -> f64 { s(c, k).parse::<f64>().unwrap_or(f64::NAN) }
pub fn cmp(op: &str, x: f64, y: f64) -> String {
    let tol = 1e-9 * x.abs().max(y.abs());
    match op { "=" => x == y, "~" => (x - y).abs() <= tol, "<" => x < y, ">" => x > y, _ => false }.to_string()
}
pub fn drive(impl_name: &str, f: impl Fn(&Map<String, Value>) -> Out) {
    let args: Vec<String> = std::env::args().collect();
    let input = BufReader::new(std::fs::File::open(&args[1]).expect("cases file"));
    let mut w: Box<dyn Write> = if args.len() > 2 { Box::new(std::fs::File::create(&args[2]).unwrap()) } else { Box::new(std::io::stdout()) };
    for line in input.lines() {
        let line = line.unwrap();
        if line.trim().is_empty() { continue; }
        let c: Map<String, Value> = serde_json::from_str(&line).unwrap();
        let o = match std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| f(&c))) {
            Ok(o) => o,
            Err(_) => Out { status: "error", msg: "panic".into(), ..Default::default() },
        };
        let r = json!({"id": s(&c, "id"), "impl": impl_name, "op": s(&c, "op"), "status": o.status, "valid": o.valid,
                       "value": o.value, "unit": o.unit, "commensurable": o.commensurable, "msg": o.msg});
        writeln!(w, "{}", r).unwrap();
    }
}
