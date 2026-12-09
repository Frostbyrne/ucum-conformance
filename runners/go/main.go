// Go UCUM runners, one binary: gorunners <gofhir|mu|iimos> cases.jsonl out.jsonl
package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"strconv"

	gofhir "github.com/gofhir/ucum/v4"
	iimos "github.com/iimos/ucum"
	"github.com/mattwiller/mu"
)

type Out struct {
	ID            string  `json:"id"`
	Impl          string  `json:"impl"`
	Op            string  `json:"op"`
	Status        string  `json:"status"`
	Valid         *bool   `json:"valid"`
	Value         *string `json:"value"`
	Unit          *string `json:"unit"`
	Commensurable *bool   `json:"commensurable"`
	Msg           string  `json:"msg"`
}

type impl struct {
	name      string
	validate  func(u string) error
	convert   func(v float64, from, to string) (float64, error)
	canonical func(v float64, u string) (float64, string, error) // nil = unsupported
	comm      func(a, b string) (bool, error)                   // nil = unsupported
}

func pb(b bool) *bool       { return &b }
func ps(s string) *string   { return &s }
func f(x float64) string    { return strconv.FormatFloat(x, 'g', -1, 64) }
func num(s string) float64  { x, err := strconv.ParseFloat(s, 64); if err != nil { return math.NaN() }; return x }

func impls() map[string]impl {
	m := map[string]impl{}
	if svc, err := gofhir.New(); err == nil {
		m["gofhir"] = impl{name: "gofhir/ucum@v4.5.4", validate: svc.Validate, convert: svc.Convert,
			canonical: func(v float64, u string) (float64, string, error) { p, err := svc.Canonical(v, u); return p.Value, p.Code, err },
			comm:      svc.IsComparable}
	}
	m["mu"] = impl{name: "mattwiller/mu@v0.3.0", validate: mu.Validate, convert: mu.Convert,
		canonical: func(v float64, u string) (float64, string, error) {
			x, err := mu.Parse(u)
			if err != nil { return 0, "", err }
			if x.IsSpecial() { return 0, "", fmt.Errorf("special unit: canonical magnitude unset (documented)") }
			c := x.Canonical()
			return v * c.Float64(), c.String(), nil
		},
		comm: mu.Commensurable}
	m["iimos"] = impl{name: "iimos/ucum@v0.0.4",
		validate: func(u string) error { _, err := iimos.Parse([]byte(u)); return err },
		convert:  iimos.ConvFloat64,
		// no canonical / commensurability API; commensurability approximated by a successful conversion
		comm: func(a, b string) (bool, error) { _, err := iimos.ConvFloat64(1, a, b); return err == nil, nil }}
	return m
}

func main() {
	im, ok := impls()[os.Args[1]]
	if !ok { fmt.Fprintln(os.Stderr, "unknown impl"); os.Exit(2) }
	in, err := os.Open(os.Args[2]); if err != nil { panic(err) }
	var w *bufio.Writer
	if len(os.Args) > 3 { fo, err := os.Create(os.Args[3]); if err != nil { panic(err) }; defer fo.Close(); w = bufio.NewWriter(fo) } else { w = bufio.NewWriter(os.Stdout) }
	defer w.Flush()
	sc := bufio.NewScanner(in)
	sc.Buffer(make([]byte, 1<<20), 1<<20)
	for sc.Scan() {
		if len(sc.Bytes()) == 0 { continue }
		var c map[string]string
		if err := json.Unmarshal(sc.Bytes(), &c); err != nil { panic(err) }
		o := run(im, c)
		b, _ := json.Marshal(o)
		w.Write(append(b, '\n'))
	}
}

func run(im impl, c map[string]string) (o Out) {
	o = Out{ID: c["id"], Impl: im.name, Op: c["op"], Status: "ok"}
	defer func() { if r := recover(); r != nil { o.Status = "error"; o.Msg = fmt.Sprint("panic: ", r) } }()
	rej := func(err error) { o.Status = "rejected"; o.Msg = err.Error() }
	switch c["op"] {
	case "validate":
		if err := im.validate(c["unit"]); err != nil { o.Valid = pb(false); o.Msg = err.Error() } else { o.Valid = pb(true) }
	case "convert":
		if v, err := im.convert(num(c["value"]), c["from"], c["to"]); err != nil { rej(err) } else { o.Value = ps(f(v)) }
	case "canonical":
		if im.canonical == nil { o.Status = "unsupported"; return }
		cv := "1"
		if x, ok := c["value"]; ok { cv = x }
		if v, u, err := im.canonical(num(cv), c["unit"]); err != nil { rej(err) } else { o.Value = ps(f(v)); o.Unit = ps(u) }
	case "commensurable":
		if b, err := im.comm(c["from"], c["to"]); err != nil { rej(err) } else { o.Commensurable = pb(b) }
	case "compare":
		y, err := im.convert(num(c["value2"]), c["to"], c["from"])
		if err != nil { rej(err); return }
		x := num(c["value"])
		var r bool
		switch c["cmp"] { case "=": r = x == y; case "~": r = math.Abs(x-y) <= 1e-9*math.Max(math.Abs(x), math.Abs(y)); case "<": r = x < y; case ">": r = x > y }
		o.Value = ps(strconv.FormatBool(r))
	default:
		o.Status = "unsupported"
	}
	return
}
