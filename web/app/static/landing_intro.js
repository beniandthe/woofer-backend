(function () {
  var INTRO_DURATION_MS = 2100;
  var SKIP_KEY = "wooferSkipIntroOnce";

  function shouldSkipLink(event, link) {
    if (!link || event.defaultPrevented) {
      return true;
    }

    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return true;
    }

    if (link.target && link.target !== "_self") {
      return true;
    }

    if (link.hasAttribute("download")) {
      return true;
    }

    var href = link.getAttribute("href");
    if (!href || href.charAt(0) === "#" || href.indexOf("mailto:") === 0 || href.indexOf("tel:") === 0) {
      return true;
    }

    try {
      return new URL(href, window.location.href).origin !== window.location.origin;
    } catch (error) {
      return true;
    }
  }

  function rememberSkip() {
    try {
      window.sessionStorage.setItem(SKIP_KEY, "1");
    } catch (error) {
      // Ignore storage failures and keep the page usable.
    }
  }

  function consumeSkip() {
    try {
      var shouldSkip = window.sessionStorage.getItem(SKIP_KEY) === "1";
      window.sessionStorage.removeItem(SKIP_KEY);
      return shouldSkip;
    } catch (error) {
      return false;
    }
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest("a[href]");
    if (shouldSkipLink(event, link)) {
      return;
    }

    rememberSkip();
  });

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement)) {
      return;
    }

    if (form.dataset.allowAppIntro === "1") {
      return;
    }
    rememberSkip();
  });

  document.addEventListener("DOMContentLoaded", function () {
    var root = document.documentElement;
    var intro = document.querySelector(".landing-intro");
    var frame = document.querySelector(".app-shell-frame");

    if (!intro || !frame) {
      root.classList.remove("app-intro-pending");
      return;
    }

    if (consumeSkip()) {
      root.classList.remove("app-intro-pending");
      root.classList.add("app-intro-done");
      return;
    }

    window.setTimeout(function () {
      root.classList.remove("app-intro-pending");
      root.classList.add("app-intro-done");
    }, INTRO_DURATION_MS);
  });
})();
