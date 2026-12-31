/* The January Sale's strip (prompt 17zl): takes it off the page once its last day is over. The strip carries its own
   end date, and this compares it with the reader's clock: midnight at the end of that day in the UK, which in January is
   UTC. It asks for nothing, saves nothing and sends nothing. Without JavaScript the strip stays, with its end date in
   its words, until content/sale.json is taken out. */
(function () {
  "use strict";

  var DAY = 24 * 60 * 60 * 1000;
  var strip = document.querySelector(".sale[data-until]");
  if (strip && Date.now() >= Date.parse(strip.getAttribute("data-until") + "T00:00:00Z") + DAY) {
    strip.parentNode.removeChild(strip);
  }
}());
