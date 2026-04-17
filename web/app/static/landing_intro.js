(function () {
  function shouldAnimateIntro() {
    if (!document.body.classList.contains("landing-body")) {
      return false;
    }

    const shell = document.querySelector(".landing-shell");
    if (shell && shell.dataset.playIntro === "0") {
      return false;
    }

    if (shell && shell.dataset.reducedMotion === "1") {
      return false;
    }

    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return false;
    }

    try {
      return !window.sessionStorage.getItem("wooferLandingIntroSeen");
    } catch (error) {
      return true;
    }
  }

  function markSeen() {
    try {
      window.sessionStorage.setItem("wooferLandingIntroSeen", "1");
    } catch (error) {
      // Ignore storage failures and keep the page usable.
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    const body = document.body;
    if (!body.classList.contains("landing-body")) {
      return;
    }

    const intro = document.querySelector(".landing-intro");
    const shell = document.querySelector(".landing-shell");
    if (!intro || !shell) {
      return;
    }

    if (!shouldAnimateIntro()) {
      body.classList.add("landing-intro-done");
      return;
    }

    body.classList.add("landing-intro-enabled");

    window.setTimeout(function () {
      body.classList.add("landing-intro-done");
      markSeen();
    }, 2100);
  });
})();
