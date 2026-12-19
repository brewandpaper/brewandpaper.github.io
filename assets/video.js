/* A guide's walkthrough video (prompt 17x). The page loads only our own cover; nothing comes from YouTube until the
   play button is pressed (a click, Enter or Space). Then this swaps in YouTube's player from youtube-nocookie.com, the
   one place the page's Content-Security-Policy lets a frame come from, and moves the focus to it. The button is
   written hidden, so without JavaScript there's the cover and the "Watch on YouTube" link under it. */
(function () {
  "use strict";

  var EMBED = "https://www.youtube-nocookie.com/embed/";

  function play(box) {
    var id = box.getAttribute("data-video");
    if (!/^[\w-]{11}$/.test(id)) {
      return;
    }
    var frame = document.createElement("iframe");
    frame.src = EMBED + id + "?autoplay=1&rel=0";
    frame.title = box.getAttribute("data-title");
    frame.setAttribute("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; " +
                                "picture-in-picture; web-share");
    frame.setAttribute("allowfullscreen", "");
    frame.referrerPolicy = "strict-origin-when-cross-origin";      // YouTube's player needs to know the page's site
    while (box.firstChild) {
      box.removeChild(box.firstChild);
    }
    box.appendChild(frame);
    box.className += " video-playing";
    frame.focus();
  }

  Array.prototype.forEach.call(document.querySelectorAll(".video-player"), function (box) {
    var button = box.querySelector(".video-play");
    button.addEventListener("click", function () { play(box); });
    button.hidden = false;
  });
}());
