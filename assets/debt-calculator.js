/* The debt calculator on /debt-snowball-vs-avalanche/ (prompt 17j): the snowball and the avalanche, side by side,
   with your own debts. It runs in the browser and saves and sends nothing: no cookies, no storage, no requests, no
   libraries. The page it's on says so, and its Content-Security-Policy refuses any request or form submission.

   payOff(), compare() and lines() are the sums and the words, with no page in them, so Node's own test runner can
   check them (tests/js/debt-calculator.test.js). The rest wires them to the form the build writes (build.py,
   `calculator`). Money is in pennies throughout, so every sum is exact to the penny. */
(function () {
  "use strict";

  var MAX_MONTHS = 600;                         // 50 years: past this, the plan says to pay a little more

  var WORDS = {                                 // HQ's words (17j, and 17k for the first debt), as written
    snowball: "Snowball (smallest balance first)",
    avalanche: "Avalanche (highest rate first)",
    result: "{method}: debt-free in {months}, with about {interest} in interest. Order: {names}.",
    saves: "The avalanche saves about {saved} in interest.",
    same: "Both cost about the same in interest.",
    firstSnowball: "The snowball clears your first debt in {snowball}, against {avalanche}.",
    firstBoth: "Both clear your first debt in {snowball}.",
    firstAvalanche: "The avalanche clears your first debt in {avalanche}, against {snowball}.",
    never: "The minimum payment on {name} doesn't cover its interest, so it would never clear. Check the amount.",
    tooLong: "This would take more than 50 years. Try paying a little more each month."
  };

  function pence(pounds) {
    return Math.round((Number(pounds) || 0) * 100);
  }

  /* A month's rate, by UK rules for APR (17w): a UK APR already includes compounding, so a month's rate is
     (1 + APR)^(1/12) − 1, a little under the APR divided by 12. £3,500 at 24.9% is £65.45 of interest in a month. */
  function monthlyRate(apr) {
    return Math.pow(1 + (Number(apr) || 0) / 100, 1 / 12) - 1;
  }

  function monthsInterest(owed, apr) {           // a month's interest on a balance in pennies, to the penny
    return Math.round(owed * monthlyRate(apr));
  }

  /* The order a method pays the debts off in, as indexes: the snowball goes for the smallest balance first, the
     avalanche for the highest rate first, and ties stay in the order entered. */
  function order(debts, method) {
    var plan = debts.map(function (d, i) { return i; });
    plan.sort(function (a, b) {
      var by = method === "snowball" ? pence(debts[a].balance) - pence(debts[b].balance)
                                     : (Number(debts[b].apr) || 0) - (Number(debts[a].apr) || 0);
      return by || a - b;
    });
    return plan;
  }

  /* One method, month by month. Each month: add a month's interest to every balance, pay every minimum, then put the
     extra and every minimum freed up by a cleared debt on the first debt in the method's order, never more than its
     balance, carrying what's left to the next debt in the same month. So the total paid each month stays the same
     until the last month. Returns the months to clear everything (null past 600), the interest in pennies, the month
     the first debt clears, and the order. */
  function payOff(debts, extra, method) {
    var plan = order(debts, method);
    var owed = debts.map(function (d) { return pence(d.balance); });
    var minimums = debts.map(function (d) { return pence(d.minimum); });
    var budget = minimums.reduce(function (a, b) { return a + b; }, pence(extra));
    var interest = 0, month = 0, first = null;
    while (owed.some(function (o) { return o > 0; })) {
      if (month === MAX_MONTHS) {
        return {months: null, interest: interest, first: first, order: plan};
      }
      month += 1;
      owed.forEach(function (o, i) {
        var added = o > 0 ? monthsInterest(o, debts[i].apr) : 0;
        owed[i] += added;
        interest += added;
      });
      var left = budget;
      owed.forEach(function (o, i) {
        var paid = Math.min(o, minimums[i]);
        owed[i] -= paid;
        left -= paid;
      });
      plan.forEach(function (i) {
        var paid = Math.min(owed[i], left);
        owed[i] -= paid;
        left -= paid;
      });
      if (first === null && owed.some(function (o) { return o === 0; })) {
        first = month;
      }
    }
    return {months: month, interest: interest, first: first, order: plan};
  }

  /* Both methods for a list of debts ({name, balance, apr, minimum}, in pounds and percent) and the extra each month.
     A debt whose minimum doesn't cover its first month's interest would never clear on its own, so those come back
     as `never`, by name, in place of a result; a plan longer than 50 years comes back as `tooLong`. */
  function compare(debts, extra) {
    var never = debts.filter(function (d) {
      return pence(d.minimum) < monthsInterest(pence(d.balance), d.apr);
    });
    if (never.length) {
      return {never: never.map(function (d) { return d.name; })};
    }
    var snowball = payOff(debts, extra, "snowball");
    var avalanche = payOff(debts, extra, "avalanche");
    if (snowball.months === null || avalanche.months === null) {
      return {tooLong: true};
    }
    return {snowball: snowball, avalanche: avalanche};
  }

  function fill(text, values) {
    return text.replace(/\{(\w+)\}/g, function (all, key) { return values[key]; });
  }

  function months(n) {
    return n + (n === 1 ? " month" : " months");
  }

  function wholePounds(p) {                      // to the nearest pound, as a number
    return Math.round(p / 100);
  }

  function pounds(n) {                           // £1,614
    return "£" + String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }

  /* What the page says for a comparison: one line per method and the line between them, or the warnings. The saving
     is the difference between the two figures shown, so the three lines always agree. The first debt (17k) says
     which method clears one sooner, or that both do in the same month. */
  function lines(debts, result) {
    if (result.never) {
      return result.never.map(function (name) { return fill(WORDS.never, {name: name}); });
    }
    if (result.tooLong) {
      return [WORDS.tooLong];
    }
    function line(method) {
      var r = result[method];
      return fill(WORDS.result, {
        method: WORDS[method], months: months(r.months), interest: pounds(wholePounds(r.interest)),
        names: r.order.map(function (i) { return debts[i].name; }).join(", ")
      });
    }
    var saved = wholePounds(result.snowball.interest) - wholePounds(result.avalanche.interest);
    var gap = saved === 0 ? WORDS.same : fill(WORDS.saves, {saved: pounds(saved)});
    var a = result.snowball.first, b = result.avalanche.first;
    var first = fill(a < b ? WORDS.firstSnowball : a === b ? WORDS.firstBoth : WORDS.firstAvalanche,
                     {snowball: months(a), avalanche: months(b)});
    return [line("snowball"), line("avalanche"), gap + " " + first];
  }

  /* ---- the page --------------------------------------------------------------------------------------------------
     The build writes the form hidden, with three debts, and a line for anyone without JavaScript. This shows the form,
     adds a debt at a time up to the form's data-most, and answers Compare in the live region under it. */
  function number(input) {
    var value = parseFloat(input.value);
    return isFinite(value) ? value : 0;
  }

  function setUp(form) {
    var list = form.querySelector(".calc-debts");
    var add = form.querySelector(".calc-more button");
    var results = form.querySelector(".calc-results");
    var most = parseInt(form.getAttribute("data-most"), 10);

    function rows() {
      return list.querySelectorAll("fieldset");
    }

    add.addEventListener("click", function () {
      var all = rows();
      if (all.length >= most) {
        return;
      }
      var n = all.length + 1;
      var row = all[all.length - 1].cloneNode(true);
      var legend = row.querySelector("legend");
      legend.textContent = legend.textContent.replace(/\d+$/, n);
      Array.prototype.forEach.call(row.querySelectorAll("input"), function (input) {
        input.value = "";
        input.id = input.id.replace(/-\d+-/, "-" + n + "-");
      });
      Array.prototype.forEach.call(row.querySelectorAll("label"), function (label) {
        label.htmlFor = label.htmlFor.replace(/-\d+-/, "-" + n + "-");
      });
      list.appendChild(row);
      if (n >= most) {
        add.parentNode.hidden = true;
      }
      row.querySelector("input").focus();
    });

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var debts = [];
      Array.prototype.forEach.call(rows(), function (row) {
        var field = function (name) { return row.querySelector('[data-field="' + name + '"]'); };
        var balance = number(field("balance"));
        if (!(balance > 0)) {
          return;                                  // an empty row
        }
        debts.push({
          name: field("name").value.trim() || row.querySelector("legend").textContent.trim(),
          balance: balance, apr: number(field("apr")), minimum: number(field("minimum"))
        });
      });
      results.textContent = "";
      if (!debts.length) {
        rows()[0].querySelector('[data-field="balance"]').focus();
        return;
      }
      var result = compare(debts, number(form.querySelector('[data-field="extra"]')));
      lines(debts, result).forEach(function (text) {
        var p = document.createElement("p");
        p.textContent = text;
        if (result.never || result.tooLong) {
          p.className = "calc-warning";
        }
        results.appendChild(p);
      });
    });

    form.hidden = false;
  }

  var api = {payOff: payOff, compare: compare, lines: lines, order: order, monthsInterest: monthsInterest,
             MAX_MONTHS: MAX_MONTHS, WORDS: WORDS};
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (typeof document !== "undefined") {
    var form = document.getElementById("debt-calculator");
    if (form) {
      setUp(form);
    }
  }
}());
