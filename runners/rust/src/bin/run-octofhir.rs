// octofhir-ucum runner (used by octofhir fhirpath-rs). f64 conversion API.
#[path = "../common.rs"] mod common;
use common::*;
use octofhir_ucum as u;

fn main() {
    let name = format!("octofhir-ucum@0.9.3 (essence {} {})", u::UCUM_VERSION, u::UCUM_REVISION_DATE);
    drive(&name, |c| {
        let mut o = Out::default();
        match s(c, "op") {
            "validate" => match u::validate(s(c, "unit")) { Ok(()) => o.valid = Some(true), Err(e) => { o.valid = Some(false); o.msg = e.to_string(); } },
            "convert" => match u::convert(num(c, "value"), s(c, "from"), s(c, "to")) { Ok(v) => o.value = Some(format!("{v:?}")), Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            "canonical" => match u::get_canonical_units(s(c, "unit")) {
                Ok(cu) => {
                    // value in canonical units via the library's own conversion (handles special units' offsets)
                    let v = if c.contains_key("value") { num(c, "value") } else { 1.0 };
                    o.unit = Some(cu.unit.clone());
                    o.msg = format!("factor={} offset={}", cu.factor.to_f64(), cu.offset.to_f64());
                    match u::convert(v, s(c, "unit"), &cu.unit) { Ok(x) => o.value = Some(format!("{x:?}")), Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } }
                }
                Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            "commensurable" => match u::is_comparable(s(c, "from"), s(c, "to")) { Ok(b) => o.commensurable = Some(b), Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            "compare" => match u::convert(num(c, "value2"), s(c, "to"), s(c, "from")) {
                Ok(y) => o.value = Some(cmp(s(c, "cmp"), num(c, "value"), y)),
                Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            _ => o.status = "unsupported",
        }
        o
    });
}
