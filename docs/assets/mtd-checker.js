/* The Making Tax Digital checker on /making-tax-digital/ (prompt 17s): "Check where you stand", from the reader's own
   figures. It runs in the browser and saves and sends nothing: no cookies, no storage, no requests, no libraries. The
   page's Content-Security-Policy refuses any request or form submission, as on the debt calculator's page (17j).

   parse(), totals(), decide() and sentence() are the sums and the words, with no page in them, so Node's own test
   runner can check them (tests/js/mtd-checker.test.js). The rest wires them to the form the build writes (build.py,
   `checker`). Amounts are compared exactly, as whole numbers scaled by their decimals: nothing is rounded. */
(function () {
  "use strict";

  // the three tax years the form asks about, oldest first, as the results name them; and each year's threshold in
  // pounds: a total strictly over it means Making Tax Digital from that start date
  var YEARS = ["2024 to 2025", "2025 to 2026", "2026 to 2027"];
  var OVER = ["50000", "30000", "20000"];
  var START = ["2026", "2027", "2028"];

  var WORDS = {                                 // HQ's words (17s, with 17t's "it looks as though"), as written
    no: "Making Tax Digital for Income Tax doesn't apply to you. Wages, pensions, dividends and savings aren't part of " +
        "it.",
    "2026": "From what you've entered, it looks as though you've needed to use Making Tax Digital for Income Tax " +
            "since 6 April 2026, because your 2024 to 2025 income was over £50,000.",
    "2027": "From what you've entered, it looks as though you'll need to use Making Tax Digital for Income Tax from " +
            "6 April 2027, because your 2025 to 2026 income was over £30,000.",
    "2028": "From what you've entered, it looks as though you'll need to use Making Tax Digital for Income Tax from " +
            "6 April 2028, because your 2026 to 2027 income is over £20,000. If that tax year isn't over yet, check " +
            "again once it is.",
    notYet: "From what you've entered, you don't need to use it yet. The threshold falls to £20,000 from April 2028, " +
            "so it's worth checking again each year.",
    unknown: "To work out your start date, we need your figures for {year}.",
    invalid: "We couldn't read one of the amounts. Please type it in pounds, for example 12000 or £12,000."   // 17u
  };

  // what someone may type: an optional £, figures with commas or spaces between them, and an optional decimal part
  var AMOUNT = /^£?([0-9][0-9, ]*)(?:\.([0-9]+))?$/;

  /* One box: null when it's blank, otherwise {whole, decimals} as digit strings, or NaN when it isn't an amount.
     "£", commas and spaces are accepted anywhere a person might put them. */
  function parse(text) {
    var t = String(text == null ? "" : text).trim().replace(/^£\s*/, "£");
    if (t === "" || t === "£") {
      return t === "" ? null : NaN;
    }
    var m = AMOUNT.exec(t);
    if (!m || /[, ]$/.test(m[1])) {
      return NaN;
    }
    return {whole: m[1].replace(/[, ]/g, ""), decimals: m[2] || ""};
  }

  /* Amounts as BigInts, all at the same scale: the most decimals any of them has. */
  function scaled(amounts) {
    var places = amounts.reduce(function (most, a) { return Math.max(most, a.decimals.length); }, 0);
    return {places: places, values: amounts.map(function (a) {
      return BigInt(a.whole + (a.decimals + "0".repeat(places)).slice(0, places));
    })};
  }

  /* Each year's total, self-employment plus property, as {value, places}; null when both boxes are blank. A blank box
     counts for nothing; a year with any box that isn't an amount is NaN. */
  function totals(years) {
    return years.map(function (pair) {
      var parts = pair.map(parse);
      if (parts.some(function (p) { return p !== null && typeof p === "number"; })) {
        return NaN;
      }
      var known = parts.filter(function (p) { return p !== null; });
      if (!known.length) {
        return null;
      }
      var s = scaled(known);
      return {value: s.values.reduce(function (a, b) { return a + b; }, BigInt(0)), places: s.places};
    });
  }

  function over(total, pounds) {
    return total.value > BigInt(pounds + "0".repeat(total.places));
  }

  /* The answer: {result: "no" | "2026" | "2027" | "2028" | "notYet" | "unknown" | "invalid", year: <index>}. The years
     go oldest first; each threshold is strictly "over"; the first year that's unknown and could still change the
     answer is named. */
  function decide(answer, years) {
    if (answer === "no") {
      return {result: "no"};
    }
    var t = totals(years);
    for (var i = 0; i < t.length; i += 1) {
      if (typeof t[i] === "number") {
        return {result: "invalid", year: i};
      }
    }
    for (var y = 0; y < t.length; y += 1) {
      if (t[y] === null) {
        return {result: "unknown", year: y};
      }
      if (over(t[y], OVER[y])) {
        return {result: START[y], year: y};
      }
    }
    return {result: "notYet"};
  }

  function sentence(decision) {
    var words = WORDS[decision.result];
    return words ? words.replace("{year}", YEARS[decision.year]) : "";
  }

  function startDate(decision) {
    return START.indexOf(decision.result) >= 0;
  }

  function longDate(date) {
    var months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December"];
    return date.getDate() + " " + months[date.getMonth()] + " " + date.getFullYear();
  }

  function setUp(form) {
    var answers = form.querySelectorAll('input[name="mtd-income"]');
    var yearsBox = form.querySelector(".checker-years");
    var go = form.querySelector(".checker-go");
    var results = form.querySelector(".checker-results");
    var after = form.querySelector(".checker-after");
    var exemptions = form.querySelectorAll(".checker-exempt input");
    var printButton = form.querySelector(".checker-print-action button");
    var sheet = document.getElementById("checker-print");
    var shown = null;

    function answer() {
      var picked = form.querySelector('input[name="mtd-income"]:checked');
      return picked ? picked.value : null;
    }

    function boxes() {
      return Array.prototype.map.call(form.querySelectorAll(".checker-year"), function (year) {
        return Array.prototype.slice.call(year.querySelectorAll("input"));
      });
    }

    function show(decision) {
      shown = decision;
      results.textContent = "";
      var p = document.createElement("p");
      p.textContent = sentence(decision);
      results.appendChild(p);
      after.hidden = !startDate(decision);
      printButton.parentNode.hidden = false;
    }

    function clear() {
      shown = null;
      results.textContent = "";
      after.hidden = true;
      printButton.parentNode.hidden = true;
    }

    Array.prototype.forEach.call(answers, function (radio) {
      radio.addEventListener("change", function () {
        var no = answer() === "no";
        yearsBox.hidden = no;
        go.hidden = no;
        if (no) {
          show({result: "no"});
        } else {
          clear();
        }
      });
    });

    Array.prototype.forEach.call(exemptions, function (box) {
      var line = document.getElementById(box.getAttribute("aria-controls"));
      box.addEventListener("change", function () {
        line.hidden = !box.checked;
      });
    });

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var all = boxes();
      all.forEach(function (pair) {
        pair.forEach(function (input) { input.removeAttribute("aria-invalid"); });
      });
      var decision = decide(answer(), all.map(function (pair) {
        return pair.map(function (input) { return input.value; });
      }));
      if (decision.result === "invalid") {      // 17u: HQ's line in the live region, and the focus on the box
        clear();
        var bad = all[decision.year].filter(function (input) { return typeof parse(input.value) === "number"; })[0];
        var p = document.createElement("p");
        p.textContent = WORDS.invalid;
        results.appendChild(p);
        bad.setAttribute("aria-invalid", "true");
        bad.focus();
        return;
      }
      show(decision);
    });

    /* Print my result: only the checker's result, the figures typed and the exemption lines ticked, with its notes,
       the date and the page's address; the rest of the page is left out while it prints (assets/site.css). */
    printButton.addEventListener("click", function () {
      if (!shown) {
        return;
      }
      sheet.textContent = "";
      function add(tag, text, css) {
        var el = document.createElement(tag);
        el.textContent = text;
        if (css) {
          el.className = css;
        }
        sheet.appendChild(el);
        return el;
      }
      add("p", document.querySelector("h1").textContent, "checker-print-title");
      add("p", longDate(new Date()) + " · " + window.location.origin + window.location.pathname,
          "checker-print-when");
      var question = form.querySelector(".checker-question legend").textContent;
      var picked = form.querySelector('input[name="mtd-income"]:checked');
      add("p", question + " " + picked.parentNode.textContent.trim());
      if (answer() === "yes") {
        Array.prototype.forEach.call(form.querySelectorAll(".checker-year"), function (year) {
          add("p", year.querySelector("legend").textContent, "checker-print-year");
          Array.prototype.forEach.call(year.querySelectorAll(".checker-field"), function (field) {
            var input = field.querySelector("input");
            add("p", field.querySelector("label").textContent + ": " + (input.value.trim() || "–"));
          });
        });
      }
      add("p", sentence(shown), "checker-print-result");
      if (startDate(shown)) {
        add("p", form.querySelector(".checker-next-heading").textContent, "checker-print-heading");
        Array.prototype.forEach.call(form.querySelectorAll(".checker-next li"), function (li) {
          add("p", li.textContent);
        });
        var ticked = Array.prototype.filter.call(exemptions, function (box) { return box.checked; });
        if (ticked.length) {
          add("p", form.querySelector(".checker-exempt legend").textContent, "checker-print-heading");
          ticked.forEach(function (box) {
            add("p", box.parentNode.textContent.trim());
            add("p", document.getElementById(box.getAttribute("aria-controls")).textContent.trim());
          });
        }
      }
      Array.prototype.forEach.call(form.querySelectorAll(".checker-notice, .checker-note"), function (note) {
        add("p", note.textContent, "checker-print-note");
      });
      var about = document.getElementById("about-this-guide");
      if (about) {
        Array.prototype.forEach.call(about.querySelectorAll("h2, p"), function (el) {
          add("p", el.textContent, el.tagName === "H2" ? "checker-print-heading" : "checker-print-note");
        });
      }
      document.body.classList.add("printing-checker");
      window.print();
    });
    window.addEventListener("afterprint", function () {
      document.body.classList.remove("printing-checker");
    });

    form.hidden = false;
  }

  var api = {parse: parse, totals: totals, decide: decide, sentence: sentence, startDate: startDate, WORDS: WORDS,
             YEARS: YEARS};
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (typeof document !== "undefined") {
    var form = document.getElementById("mtd-checker");
    if (form) {
      setUp(form);
    }
  }
}());
