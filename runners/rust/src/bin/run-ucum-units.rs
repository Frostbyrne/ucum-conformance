// ucum-units runner (crate `ucum-units`, lib name `ucum`).
#[path = "../common.rs"] mod common;
use common::*;

fn main() {
    drive("ucum-units@0.1.0", |c| {
        let mut o = Out::default();
        match s(c, "op") {
            "validate" => match ucum::validate(s(c, "unit")) { Ok(_) => o.valid = Some(true), Err(e) => { o.valid = Some(false); o.msg = e.to_string(); } },
            "convert" => match ucum::convert(num(c, "value"), s(c, "from"), s(c, "to")) { Ok(v) => o.value = Some(format!("{v:?}")), Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            "canonical" => match ucum::analyze(s(c, "unit")) {
                Ok(a) => {
                    // analyze() reports factor/offset/dimension, no canonical unit string: value only (unit left null)
                    let v = if c.contains_key("value") { num(c, "value") } else { 1.0 };
                    o.msg = format!("{a:?}");
                    // base = factor*v + offset holds for proper and affine units only; log specials are not expressible
                    if a.is_special && a.offset == 0.0 { o.status = "unsupported"; } else { o.value = Some(format!("{:?}", v * a.factor + a.offset)); }
                }
                Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            "commensurable" => match ucum::is_comparable(s(c, "from"), s(c, "to")) { Ok(b) => o.commensurable = Some(b), Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            "compare" => match ucum::convert(num(c, "value2"), s(c, "to"), s(c, "from")) {
                Ok(y) => o.value = Some(cmp(s(c, "cmp"), num(c, "value"), y)),
                Err(e) => { o.status = "rejected"; o.msg = e.to_string(); } },
            _ => o.status = "unsupported",
        }
        o
    });
}
