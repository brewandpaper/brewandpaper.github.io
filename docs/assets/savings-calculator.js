/* The savings challenge calculator on /1p-savings-challenge/ and /52-week-savings-challenge/ (prompt 17zb): your own
   start date, and the whole plan by month, by week or (1p) day by day. It runs in the browser and saves and sends
   nothing: no cookies, no storage, no requests, no libraries, under the same policy as the debt calculator.

   makePlan(), status(), byMonth(), byWeek() and byDay() are the sums, with no page in them, so Node's own test runner
   can check them (tests/js/savings-calculator.test.js). The rest wires them to the form the build writes (build.py,
   `savings_calculator`). Money is in pennies. A date is a whole number of days (UTC days since 1970), so the clocks
   changing can never skip a day or repeat one; only "today" is read from the reader's own clock. */
(function () {
  "use strict";

  var DAY = 86400000;
  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                "November", "December"];
  var KINDS = {      // how many savings, and how many days from one to the next
    "1p": {count: 365, every: 1, step: 1, name: "1p savings challenge plan"},
    "52-week": {count: 52, every: 7, step: 100, name: "52-week savings challenge plan"}
  };
  var WORDS = {
    notYet: "Not started yet", nothing: "Nothing yet", finished: "Finished", none: "–", thisWeek: " (week {n})",
    badDate: "Pick a start date between 2020 and 2099.",
    catchUp: "To catch up today, put in {amount}.",
    captions: {month: "By month", week: "By week", day: "Every day"},
    month: ["Month", "Save"], week: ["Week", "Starts", "Save", "Running total"], day: ["Date", "Save", "Done"],
    lastDay: "Day 365",
    monthNote: "Each week is counted in the month its first day falls in.",
    dayNote: "The boxes are for paper: print your plan, then tick each day as you save.",
    sheet: "Start {start} · Finish {finish} · {order} · Total {total}",
    part: " ({n} of {all})",
    site: "brewandpaper.co.uk"
  };

  /* ---- dates, as whole days ---- */
  function dayNumber(year, month, day) {                    // month 1 to 12
    return Date.UTC(year, month - 1, day) / DAY;
  }

  function parts(n) {
    var d = new Date(n * DAY);
    return {year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, day: d.getUTCDate()};
  }

  function two(n) {
    return (n < 10 ? "0" : "") + n;
  }

  function iso(n) {
    var p = parts(n);
    return p.year + "-" + two(p.month) + "-" + two(p.day);
  }

  function parse(text) {                                    // "2027-01-31" as a day, or null: a real date, 2020 to 2099
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text || "");
    if (!m || m[1] < 2020 || m[1] > 2099) {
      return null;
    }
    var n = dayNumber(+m[1], +m[2], +m[3]);
    return iso(n) === text ? n : null;
  }

  function longDate(n) {                                    // 1 January 2027
    var p = parts(n);
    return p.day + " " + MONTHS[p.month - 1] + " " + p.year;
  }

  function shortDate(n, year) {                             // 1 Jan, or 1 Jan 2027
    var p = parts(n);
    return p.day + " " + MONTHS[p.month - 1].slice(0, 3) + (year ? " " + p.year : "");
  }

  function monthName(n) {                                   // January 2027
    var p = parts(n);
    return MONTHS[p.month - 1] + " " + p.year;
  }

  /* ---- the plan ----
     Every saving as {n, date, amount, total}: the 1p challenge's 365 days, or the 52 weeks, each on its first day.
     The finish is the last day of the last one: day 365, 364 days after the start; or week 52's seventh day, 363 days
     after it, as 52 weeks are 364 days. */
  function makePlan(kind, options) {
    var k = KINDS[kind], step = options.step || k.step, items = [], total = 0;
    for (var n = 1; n <= k.count; n += 1) {
      var amount = step * (options.down ? k.count + 1 - n : n);
      total += amount;
      items.push({n: n, date: options.start + (n - 1) * k.every, amount: amount, total: total});
    }
    return {kind: kind, start: options.start, finish: options.start + k.count * k.every - 1, total: total,
            pence: kind === "1p" || step % 100 !== 0, items: items};
  }

  /* Where the plan is today: `item` is today's day or this week, `saved` what should be saved by the end of it. The
     catch-up line is for joining this year's 1p challenge late: a start of 1 January this year, and today after it. */
  function status(plan, today) {
    var every = KINDS[plan.kind].every, p = parts(plan.start);
    var item = plan.items[Math.floor((today - plan.start) / every)] || null;
    var saved = today < plan.start ? 0 : item ? item.total : plan.total;
    var late = plan.kind === "1p" && p.month === 1 && p.day === 1 && p.year === parts(today).year && today > plan.start;
    return {state: today < plan.start ? "before" : item ? "on" : "after", item: item, saved: saved,
            catchUp: late ? saved : null};
  }

  function byMonth(plan) {                                  // each calendar month it touches, with its total
    var out = [];
    plan.items.forEach(function (item) {
      var name = monthName(item.date), last = out[out.length - 1];
      if (last && last.name === name) {
        last.amount += item.amount;
        last.items.push(item);
      } else {
        out.push({name: name, amount: item.amount, items: [item]});
      }
    });
    return out;
  }

  function byWeek(plan) {                                   // the 52 weeks, and the 1p challenge's day 365 on its own
    if (plan.kind !== "1p") {
      return plan.items.map(function (item) {
        return {name: String(item.n), date: item.date, amount: item.amount, total: item.total};
      });
    }
    var out = [];
    for (var at = 0; at < plan.items.length; at += 7) {
      var days = plan.items.slice(at, at + 7);
      out.push({name: days.length === 7 ? String(at / 7 + 1) : WORDS.lastDay, date: days[0].date,
                amount: days.reduce(function (sum, d) { return sum + d.amount; }, 0), total: days[days.length - 1].total});
    }
    return out;
  }

  function money(pennies, pence) {                          // 28p, £4.96, or in whole pounds £1,378
    if (pennies < 100) {
      return pennies + "p";
    }
    var whole = String(Math.floor(pennies / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return "£" + whole + (pence ? "." + two(pennies % 100) : "");
  }

  function fill(text, values) {
    return text.replace(/\{(\w+)\}/g, function (all, key) { return values[key]; });
  }

  /* The four answers and the catch-up line, as the page shows them. */
  function answers(plan, today) {
    var s = status(plan, today);
    function m(n) { return money(n, plan.pence); }
    return {
      now: s.state === "before" ? WORDS.notYet : s.state === "after" ? WORDS.finished :
        m(s.item.amount) + (plan.kind === "1p" ? "" : fill(WORDS.thisWeek, {n: s.item.n})),
      saved: s.saved ? m(s.saved) : WORDS.nothing,
      finish: longDate(plan.finish), total: m(plan.total),
      line: s.catchUp ? fill(WORDS.catchUp, {amount: m(s.catchUp)}) : ""
    };
  }

  /* ---- the page --------------------------------------------------------------------------------------------------
     The build writes the form, its answers' places and the buttons. This fills them in as the reader chooses, and
     prints the view on screen on sheets of its own (assets/site.css, `.plan-print`). */
  function el(tag, text, css) {
    var e = document.createElement(tag);
    if (text) {
      e.textContent = text;
    }
    if (css) {
      e.className = css;
    }
    return e;
  }

  function dateCell(cell, n, year) {
    var time = el("time", shortDate(n, year));
    time.dateTime = iso(n);
    cell.appendChild(time);
  }

  /* A table with its caption, its column headings and its rows, each row's first cell its heading. A cell is words, a
     day {date, year}, or null for an empty box to tick. */
  function table(caption, heads, rows, css) {
    var t = el("table", "", "plan-table " + css), head = el("tr"), body = el("tbody"), top = el("thead");
    t.appendChild(el("caption", caption));
    heads.forEach(function (text) {
      var th = el("th", text);
      th.scope = "col";
      head.appendChild(th);
    });
    top.appendChild(head);
    t.appendChild(top);
    rows.forEach(function (row) {
      var tr = el("tr");
      row.forEach(function (cell, i) {
        var c = el(i ? "td" : "th");
        if (!i) {
          c.scope = "row";
        }
        if (cell === null) {
          c.appendChild(el("span", "", "plan-box"));
        } else if (typeof cell === "object") {
          dateCell(c, cell.date, cell.year);
        } else {
          c.textContent = cell;
        }
        tr.appendChild(c);
      });
      body.appendChild(tr);
    });
    t.appendChild(body);
    return t;
  }

  /* A view's tables: one by month, one by week, or for every day one for each month. On paper the weeks are two
     tables side by side, so they fit a page (`split`). */
  function tables(plan, view, split) {
    function m(n) { return money(n, plan.pence); }
    if (view === "day") {
      return byMonth(plan).map(function (month) {
        return table(month.name, WORDS.day, month.items.map(function (item) {
          return [{date: item.date}, m(item.amount), null];
        }), "plan-days");
      });
    }
    if (view === "month") {
      return [table(WORDS.captions.month, WORDS.month, byMonth(plan).map(function (month) {
        return [month.name, m(month.amount)];
      }), "plan-months")];
    }
    var rows = byWeek(plan).map(function (w) {
      return [w.name, {date: w.date, year: true}, m(w.amount), m(w.total)];
    });
    return (split ? [rows.slice(0, 27), rows.slice(27)] : [rows]).map(function (part, i) {
      return table(split ? WORDS.captions.week + fill(WORDS.part, {n: i + 1, all: 2}) : WORDS.captions.week, WORDS.week,
                   part, "plan-weeks");
    });
  }

  function note(plan, view) {
    return view === "day" ? WORDS.dayNote : view === "month" && plan.kind === "52-week" ? WORDS.monthNote : "";
  }

  function setUp(form) {
    var kind = form.getAttribute("data-kind");
    var start = form.querySelector("#plan-start"), order = form.querySelector("#plan-order");
    var step = form.querySelector("#plan-step");
    var line = form.querySelector(".plan-line"), place = form.querySelector(".plan-tables");
    var noteLine = form.querySelector(".plan-note"), print = form.querySelector(".plan-go button");
    var views = Array.prototype.slice.call(form.querySelectorAll(".plan-views button"));
    var plan = null, view = "month", sheet = null;

    function today() {                                      // the reader's own date, as a whole day
      var d = new Date();
      return dayNumber(d.getFullYear(), d.getMonth() + 1, d.getDate());
    }

    function set(e, text) {                                 // only a changed answer is written, so only that is read out
      if (e.textContent !== text) {
        e.textContent = text;
      }
    }

    function showTables() {
      place.textContent = "";
      if (plan) {
        tables(plan, view, false).forEach(function (t) { place.appendChild(t); });
      }
      place.setAttribute("data-view", view);
      set(noteLine, plan ? note(plan, view) : "");
      views.forEach(function (b) { b.setAttribute("aria-pressed", String(b.value === view)); });
    }

    function showAnswers() {
      var a = plan ? answers(plan, today()) : {now: WORDS.none, saved: WORDS.none, finish: WORDS.none,
                                               total: WORDS.none, line: WORDS.badDate};
      ["now", "saved", "finish", "total"].forEach(function (key) {
        set(form.querySelector('[data-answer="' + key + '"]'), a[key]);
      });
      set(line, a.line);
    }

    function update() {
      var n = parse(start.value);
      plan = n === null ? null : makePlan(kind, {start: n, down: order.value === "down",
                                                 step: step ? parseInt(step.value, 10) : 0});
      if (plan) {
        start.removeAttribute("aria-invalid");
      } else {
        start.setAttribute("aria-invalid", "true");
      }
      print.disabled = !plan;
      showAnswers();
      showTables();
    }

    /* Print my plan: the view on screen, on A4 sheets of its own, each with the plan's name, its dates and the site's
       address at its foot; the rest of the page is left out while it prints. Every day takes two sheets, up to seven
       months on each, so its boxes are big enough for a pen. */
    function printPlan() {
      if (!plan) {
        return;
      }
      clearSheet();
      var all = tables(plan, view, true), sheets = [];
      if (view === "day") {
        sheets = [all.slice(0, 7), all.slice(7)];
      } else {
        sheets = [all];
      }
      sheet = el("div", "", "plan-print");
      sheets.forEach(function (some, i) {
        var page = el("div", "", "plan-sheet plan-sheet-" + view), body = el("div", "", "plan-sheet-body");
        page.appendChild(el("p", KINDS[kind].name + ": " + WORDS.captions[view].toLowerCase() +
                            (sheets.length > 1 ? fill(WORDS.part, {n: i + 1, all: sheets.length}) : ""), "plan-sheet-title"));
        page.appendChild(el("p", fill(WORDS.sheet, {
          start: longDate(plan.start), finish: longDate(plan.finish), total: money(plan.total, plan.pence),
          order: order.options[order.selectedIndex].text
        }), "plan-sheet-line"));
        some.forEach(function (t) { body.appendChild(t); });
        page.appendChild(body);
        if (view === "month" && note(plan, view)) {
          page.appendChild(el("p", note(plan, view), "plan-sheet-line"));
        }
        page.appendChild(el("p", WORDS.site, "plan-sheet-foot"));
        sheet.appendChild(page);
      });
      document.body.appendChild(sheet);
      document.body.classList.add("printing-plan");
      window.print();
    }

    function clearSheet() {
      if (sheet) {
        document.body.removeChild(sheet);
        sheet = null;
      }
      document.body.classList.remove("printing-plan");
    }

    form.addEventListener("submit", function (event) { event.preventDefault(); });
    [start, order, step].forEach(function (field) {
      if (field) {
        field.addEventListener("input", update);
        field.addEventListener("change", update);
      }
    });
    views.forEach(function (b) {
      b.addEventListener("click", function () {
        view = b.value;
        showTables();
      });
    });
    print.addEventListener("click", printPlan);
    window.addEventListener("afterprint", clearSheet);
    document.addEventListener("visibilitychange", showAnswers);        // a page left open overnight

    /* It opens on the build's date, 1 January 2027, until that day, then on today's. */
    if (today() > parse(start.value)) {
      start.value = iso(today());
    }
    update();
  }

  var api = {makePlan: makePlan, status: status, byMonth: byMonth, byWeek: byWeek, answers: answers, money: money,
             parse: parse, iso: iso, longDate: longDate, dayNumber: dayNumber, WORDS: WORDS, KINDS: KINDS};
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (typeof document !== "undefined") {
    var form = document.getElementById("savings-calculator");
    if (form) {
      setUp(form);
    }
  }
}());
