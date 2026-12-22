// The savings challenge calculator's sums and words (prompt 17zb), with Node's own test runner and nothing to install:
//
//     node --test tests/js/savings-calculator.test.js
//
// tests/test_savings_17zb.py runs this file too, and checks every plan again against Python's own calendar.
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const calc = require(path.join(__dirname, "..", "..", "assets", "savings-calculator.js"));

const d = calc.parse;
const penny = (start, down) => calc.makePlan("1p", {start: d(start), down});
const weeks = (start, step, down) => calc.makePlan("52-week", {start: d(start), step, down});

test("HQ's figures: £667.95, week 1 is 28p, week 52 is £25.27, and day 365 is £3.65", () => {
  const plan = penny("2027-01-01");
  assert.equal(plan.total, 66795);
  assert.equal(calc.iso(plan.finish), "2027-12-31");
  const byWeek = calc.byWeek(plan);
  assert.equal(byWeek.length, 53);
  assert.deepEqual([byWeek[0].amount, byWeek[51].amount, byWeek[52].amount], [28, 2527, 365]);
  for (let w = 1; w < 52; w += 1) {
    assert.equal(byWeek[w].amount - byWeek[w - 1].amount, 49);
  }
  assert.deepEqual([byWeek[52].name, byWeek[52].total], ["Day 365", 66795]);
});

test("joining late: £2.10 on 20 January, and only for a start of 1 January this year", () => {
  const line = (start, today, down) => calc.answers(penny(start, down), d(today)).line;
  assert.equal(line("2027-01-01", "2027-01-20"), "To catch up today, put in £2.10.");
  assert.equal(line("2027-01-01", "2027-01-20", true), "To catch up today, put in £71.10.");
  assert.equal(line("2027-01-01", "2027-01-01"), "");
  assert.equal(line("2027-01-02", "2027-01-20"), "");
  assert.equal(line("2027-01-01", "2028-01-20"), "", "last year's challenge");
  assert.equal(calc.answers(weeks("2027-01-01", 100), d("2027-01-20")).line, "");
});

test("before the start, on it, on the last day and after the finish", () => {
  const plan = penny("2027-01-15");
  const at = (today) => { const a = calc.answers(plan, d(today)); return [a.now, a.saved]; };
  assert.deepEqual(at("2027-01-14"), ["Not started yet", "Nothing yet"]);
  assert.deepEqual(at("2027-01-15"), ["1p", "1p"]);
  assert.deepEqual(at("2028-01-14"), ["£3.65", "£667.95"]);
  assert.deepEqual(at("2028-01-15"), ["Finished", "£667.95"]);
  const w = weeks("2027-01-01", 100);
  const week = (today) => { const a = calc.answers(w, d(today)); return [a.now, a.saved]; };
  assert.deepEqual(week("2026-12-31"), ["Not started yet", "Nothing yet"]);
  assert.deepEqual(week("2027-01-01"), ["£1 (week 1)", "£1"]);
  assert.deepEqual(week("2027-01-07"), ["£1 (week 1)", "£1"]);
  assert.deepEqual(week("2027-01-08"), ["£2 (week 2)", "£3"]);
  assert.deepEqual(week("2027-12-30"), ["£52 (week 52)", "£1,378"]);
  assert.deepEqual(week("2027-12-31"), ["Finished", "£1,378"]);
});

test("each step's total, up or down, in pounds or pounds and pence", () => {
  for (const [step, total] of [[50, "£689.00"], [100, "£1,378"], [200, "£2,756"], [500, "£6,890"]]) {
    for (const down of [false, true]) {
      const plan = weeks("2027-01-01", step, down);
      assert.equal(calc.answers(plan, d("2027-01-01")).total, total);
      assert.equal(plan.items[0].amount, down ? 52 * step : step);
    }
  }
});

test("money and dates read as the page writes them, and only a real date from 2020 to 2099 counts", () => {
  assert.deepEqual([1, 99, 100, 365, 137800].map((n) => calc.money(n, true)), ["1p", "99p", "£1.00", "£3.65", "£1,378.00"]);
  assert.equal(calc.money(137800, false), "£1,378");
  assert.equal(calc.longDate(d("2028-02-29")), "29 February 2028");
  for (const bad of ["", null, "2027-02-29", "2027-13-01", "0202-01-01", "2019-12-31", "2100-01-01", "1/1/2027"]) {
    assert.equal(calc.parse(bad), null, String(bad));
  }
});
