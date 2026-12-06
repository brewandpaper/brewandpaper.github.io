// The debt calculator's sums and words (prompt 17j), with Node's own test runner and nothing to install:
//
//     node --test tests/js/debt-calculator.test.js
//
// tests/test_calculator.py runs this file as part of `python -m unittest discover -s tests`.
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const calc = require(path.join(__dirname, "..", "..", "assets", "debt-calculator.js"));

const debt = (name, balance, apr, minimum) => ({name, balance, apr, minimum});

// the guide's own worked example: three debts and £300 a month, of which £170 is minimums
const EXAMPLE = [debt("Store card", 500, 19.9, 20), debt("Card A", 2000, 29.9, 60), debt("Card B", 3500, 24.9, 90)];

test("one debt with no extra", () => {
  const free = calc.compare([debt("Loan", 1000, 0, 100)], 0);
  assert.equal(free.snowball.months, 10);
  assert.equal(free.snowball.interest, 0);
  const card = calc.compare([debt("Card", 1000, 12, 100)], 0);
  // 1% a month, rounded to the penny each month: worked out on its own in tests/test_calculator.py's comment
  assert.deepEqual([card.snowball.months, card.snowball.interest, card.snowball.first], [11, 5898, 11]);
  assert.deepEqual(card.avalanche, card.snowball, "with one debt both methods are the same");
  assert.deepEqual(calc.lines([debt("Card", 1000, 12, 100)], card), [
    "Snowball (smallest balance first): debt-free in 11 months, with about £59 in interest. Order: Card.",
    "Avalanche (highest rate first): debt-free in 11 months, with about £59 in interest. Order: Card.",
    "Both cost about the same in interest. Both clear your first debt in 11 months."]);
});

test("the guide's worked example, to the month and the pound", () => {
  const result = calc.compare(EXAMPLE, 130);
  assert.equal(result.snowball.months, 27);
  assert.equal(Math.round(result.snowball.interest / 100), 1946);
  assert.equal(result.snowball.first, 4);
  assert.equal(result.avalanche.months, 27);
  assert.equal(Math.round(result.avalanche.interest / 100), 1873);
  assert.equal(result.avalanche.first, 13);
  assert.deepEqual(calc.lines(EXAMPLE, result), [
    "Snowball (smallest balance first): debt-free in 27 months, with about £1,946 in interest. " +
      "Order: Store card, Card A, Card B.",
    "Avalanche (highest rate first): debt-free in 27 months, with about £1,873 in interest. " +
      "Order: Card A, Card B, Store card.",
    "The avalanche saves about £73 in interest. The snowball clears your first debt in 4 months, against 13 months."]);
});

// 17k: which method clears a first debt sooner, or both in the same month; the interest line before it is as it was
test("the first debt: the snowball sooner", () => {
  const lines = calc.lines(EXAMPLE, calc.compare(EXAMPLE, 130));
  assert.equal(lines[2], "The avalanche saves about £73 in interest. " +
                         "The snowball clears your first debt in 4 months, against 13 months.");
});

test("the first debt: both in the same month", () => {
  // the smallest balance is also the highest rate, so both methods take the same order
  const debts = [debt("Card", 400, 29.9, 40), debt("Loan", 3000, 9.9, 90)];
  const result = calc.compare(debts, 60);
  assert.equal(result.snowball.first, result.avalanche.first);
  assert.equal(result.snowball.first, 5);           // £100 a month on £400 at 29.9%
  assert.equal(calc.lines(debts, result)[2],
               "Both cost about the same in interest. Both clear your first debt in 5 months.");
  const once = calc.compare([debt("Card", 50, 0, 50)], 0);          // and one month reads "1 month"
  assert.equal(calc.lines([debt("Card", 50, 0, 50)], once)[2],
               "Both cost about the same in interest. Both clear your first debt in 1 month.");
});

test("the first debt: the avalanche sooner", () => {
  // the snowball puts the extra on Card, the smaller balance; Loan's own £500 minimum clears it in month 3, but the
  // avalanche puts the extra on Loan, the higher rate, and clears it in month 2
  const debts = [debt("Card", 1000, 10, 10), debt("Loan", 1100, 30, 500)];
  const result = calc.compare(debts, 100);
  assert.deepEqual([result.snowball.first, result.avalanche.first], [3, 2]);
  assert.equal(calc.lines(debts, result)[2], "The avalanche saves about £4 in interest. " +
                                             "The avalanche clears your first debt in 2 months, against 3 months.");
});

test("a minimum that doesn't cover the interest", () => {
  // £5,000 at 24% is £100 of interest in the first month
  const debts = [debt("Car loan", 5000, 24, 50), debt("Card", 800, 20, 25), debt("Debt 3", 900, 30, 10)];
  const result = calc.compare(debts, 200);
  assert.deepEqual(result, {never: ["Car loan", "Debt 3"]});
  assert.deepEqual(calc.lines(debts, result), [
    "The minimum payment on Car loan doesn't cover its interest, so it would never clear. Check the amount.",
    "The minimum payment on Debt 3 doesn't cover its interest, so it would never clear. Check the amount."]);
  const exactly = calc.compare([debt("Card", 1200, 10, 10)], 50);       // £10 of interest, and £10 pays it
  assert.ok(exactly.snowball, "a minimum that just covers the interest is fine");
});

test("the 600-month stop", () => {
  assert.equal(calc.MAX_MONTHS, 600);
  assert.equal(calc.compare([debt("Card", 600, 0, 1)], 0).snowball.months, 600, "50 years exactly is shown");
  const tooLong = calc.compare([debt("Card", 601, 0, 1)], 0);
  assert.deepEqual(tooLong, {tooLong: true});
  assert.deepEqual(calc.lines([debt("Card", 601, 0, 1)], tooLong),
                   ["This would take more than 50 years. Try paying a little more each month."]);
  // a minimum that only ever pays the interest, with nothing extra, never clears: the loop still stops
  assert.deepEqual(calc.compare([debt("Card", 1200, 10, 10)], 0), {tooLong: true});
  assert.equal(calc.payOff([debt("Card", 1200, 10, 10)], 0, "snowball").months, null);
});

test("freed-up minimums roll to the next debt", () => {
  const debts = [debt("Small", 100, 0, 50), debt("Big", 1000, 0, 50)];
  const result = calc.compare(debts, 0).snowball;
  // month 2 clears Small; from month 3 Big gets both minimums, £100, so it's clear in month 11, not month 20
  assert.deepEqual([result.months, result.first], [11, 2]);
});

test("never more than a balance, with the rest carried to the next debt in the same month", () => {
  const debts = [debt("A", 30, 0, 10), debt("B", 100, 0, 10)];
  const one = calc.payOff(debts, 50, "snowball");
  // month 1: minimums 10 and 10, then A's last 20, and the other 30 to B (100 - 10 - 30 = 60); month 2 clears B
  assert.deepEqual([one.months, one.first, one.interest], [2, 1, 0]);
  const over = calc.payOff([debt("A", 5, 0, 10), debt("B", 100, 0, 10)], 0, "snowball");
  // A's minimum is more than A: A takes 5, and its other 5 goes to B in the same month (100 - 10 - 5 = 85); then B
  // gets all £20 a month: 65, 45, 25, 5, and clear in month 6
  assert.deepEqual([over.months, over.first], [6, 1]);
});

test("the snowball goes smallest first, the avalanche highest rate first, ties in the order entered", () => {
  const debts = [debt("One", 900, 20, 30), debt("Two", 400, 20, 30), debt("Three", 400, 25, 30)];
  assert.deepEqual(calc.order(debts, "snowball"), [1, 2, 0]);
  assert.deepEqual(calc.order(debts, "avalanche"), [2, 0, 1]);
});

test("money is rounded to the penny each month", () => {
  // £100 at 10% is 83.33p of interest in a month: 83p
  const one = calc.payOff([debt("Card", 100, 10, 100.83)], 0, "snowball");
  assert.deepEqual([one.months, one.interest], [1, 83]);
});
