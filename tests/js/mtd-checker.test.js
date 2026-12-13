// The Making Tax Digital checker's logic and words (prompts 17s and 17t), with Node's own test runner and nothing to
// install:
//
//     node --test tests/js/mtd-checker.test.js
//
// tests/test_checker.py runs this file as part of `python -m unittest discover -s tests`.
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const mtd = require(path.join(__dirname, "..", "..", "assets", "mtd-checker.js"));

const blank = ["", ""];
const check = (...years) => mtd.decide("yes", years);

test("HMRC's example: £25,000 rent and £27,000 self-employment in 2024 to 2025 gives April 2026", () => {
  const d = check(["27000", "25000"], blank, blank);
  assert.deepEqual(d, {result: "2026", year: 0});
  assert.equal(mtd.sentence(d), "From what you've entered, it looks as though you've needed to use Making Tax Digital " +
    "for Income Tax since 6 April 2026, because your 2024 to 2025 income was over £50,000.");
  assert.ok(mtd.startDate(d));
});

test("a £25,000 share of £50,000 rent in 2026 to 2027, earlier years under their thresholds, gives April 2028", () => {
  const d = check(["", "24000"], ["10000", "15000"], ["", "25000"]);
  assert.deepEqual(d, {result: "2028", year: 2});
  assert.equal(mtd.sentence(d), "From what you've entered, it looks as though you'll need to use Making Tax Digital " +
    "for Income Tax from 6 April 2028, because your 2026 to 2027 income is over £20,000. If that tax year isn't " +
    "over yet, check again once it is.");
});

test("exactly £30,000 in 2025 to 2026 isn't over the threshold; £30,000.01 is", () => {
  assert.deepEqual(check(["40000", ""], ["30000", ""], ["0", ""]), {result: "notYet"});
  assert.deepEqual(check(["40000", ""], ["30000.01", ""], ["0", ""]), {result: "2027", year: 1});
  assert.deepEqual(check(["40000", ""], ["15000", "15000.01"], ["0", ""]), {result: "2027", year: 1});
  assert.equal(mtd.sentence({result: "2027", year: 1}), "From what you've entered, it looks as though you'll need " +
    "to use Making Tax Digital for Income Tax from 6 April 2027, because your 2025 to 2026 income was over £30,000.");
});

test("nothing is rounded: totals are exact", () => {
  assert.deepEqual(check(["25000.1", "4999.9"], ["20000", "10000"], ["20000", ""]), {result: "notYet"});
  assert.deepEqual(check(["50000.001", ""], blank, blank), {result: "2026", year: 0});
  assert.deepEqual(check(["50000.000", ""], ["0", ""], ["20000.000", ""]), {result: "notYet"});
});

test("exactly £20,000 in 2026 to 2027, with all years known, gives not yet", () => {
  const d = check(["10000", ""], ["", "10000"], ["12000", "8000"]);
  assert.deepEqual(d, {result: "notYet"});
  assert.equal(mtd.sentence(d), "From what you've entered, you don't need to use it yet. The threshold falls to " +
    "£20,000 from April 2028, so it's worth checking again each year.");
  assert.ok(!mtd.startDate(d));
});

test("£51,000 in 2025 to 2026 with 2024 to 2025 blank gives unknown, naming 2024 to 2025", () => {
  const d = check(blank, ["51000", ""], blank);
  assert.deepEqual(d, {result: "unknown", year: 0});
  assert.equal(mtd.sentence(d), "To work out your start date, we need your figures for 2024 to 2025.");
  assert.deepEqual(check(["100", ""], blank, ["90000", ""]), {result: "unknown", year: 1});
  assert.equal(mtd.sentence(check(["100", ""], ["100", ""], blank)),
               "To work out your start date, we need your figures for 2026 to 2027.");
  assert.deepEqual(check(["60000", ""], blank, blank), {result: "2026", year: 0}, "later years aren't needed");
});

test("typed values with £, commas and spaces parse", () => {
  assert.deepEqual(mtd.parse("£25,000"), {whole: "25000", decimals: ""});
  assert.deepEqual(mtd.parse(" £ 25 000.50 "), {whole: "25000", decimals: "50"});
  assert.deepEqual(mtd.parse("1,234,567.89"), {whole: "1234567", decimals: "89"});
  assert.deepEqual(mtd.parse("0"), {whole: "0", decimals: ""});
  assert.equal(mtd.parse(""), null);
  assert.equal(mtd.parse("   "), null);
  for (const bad of ["£", "abc", "-500", "1.2.3", "25,000,", "£25k", ".5"]) {
    assert.ok(Number.isNaN(mtd.parse(bad)), bad);
  }
  assert.deepEqual(check(["£27,000", " £25 000 "], blank, blank), {result: "2026", year: 0});
  assert.deepEqual(check(["£27,000", "abc"], blank, blank), {result: "invalid", year: 0});
});

test("the No answer to question 1", () => {
  const d = mtd.decide("no", [blank, blank, blank]);
  assert.deepEqual(d, {result: "no"});
  assert.equal(mtd.sentence(d), "Making Tax Digital for Income Tax doesn't apply to you. Wages, pensions, dividends " +
    "and savings aren't part of it.");
  assert.ok(!mtd.startDate(d));
});

// 17u: an amount the checker can't read gets HQ's line, not the browser's own message
const UNREADABLE = "We couldn't read one of the amounts. Please type it in pounds, for example 12000 or £12,000.";

test("\"12k\" and \"about 20,000\" give the line asking for pounds", () => {
  for (const bad of ["12k", "about 20,000"]) {
    for (const years of [[[bad, ""], blank, blank], [["10000", ""], ["", bad], blank]]) {
      const d = check(...years);
      assert.equal(d.result, "invalid", bad);
      assert.equal(mtd.sentence(d), UNREADABLE, bad);
      assert.ok(!mtd.startDate(d));
    }
  }
  assert.deepEqual(check(["", ""], ["", ""], ["12k", ""]), {result: "invalid", year: 2}, "even after a blank year");
});

test("\"£12,000\" still works, and a blank box still counts as unknown", () => {
  assert.deepEqual(mtd.parse("£12,000"), {whole: "12000", decimals: ""});
  assert.deepEqual(check(["£12,000", "£40,000"], blank, blank), {result: "2026", year: 0});
  assert.deepEqual(check(["£12,000", ""], ["£12,000", ""], ["£12,000", ""]), {result: "notYet"});
  assert.deepEqual(check(blank, ["£12,000", ""], blank), {result: "unknown", year: 0});
});
