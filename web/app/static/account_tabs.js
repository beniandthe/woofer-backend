(function () {
  function setActiveTab(root, tabName) {
    const tabs = root.querySelectorAll("[data-account-tab]");
    const panels = root.querySelectorAll("[data-account-panel]");

    tabs.forEach(function (tab) {
      const isActive = tab.dataset.accountTab === tabName;
      tab.classList.toggle("is-active", isActive);
      tab.setAttribute("aria-selected", isActive ? "true" : "false");
    });

    panels.forEach(function (panel) {
      const isActive = panel.dataset.accountPanel === tabName;
      panel.classList.toggle("is-active", isActive);
      panel.hidden = !isActive;
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    const root = document.querySelector("[data-account-tabs]");
    if (!root) {
      return;
    }

    const firstTab = root.querySelector("[data-account-tab]");
    if (!firstTab) {
      return;
    }

    root.querySelectorAll("[data-account-tab]").forEach(function (tab) {
      tab.setAttribute("aria-selected", tab.classList.contains("is-active") ? "true" : "false");
      tab.addEventListener("click", function () {
        setActiveTab(root, tab.dataset.accountTab);
      });
    });

    setActiveTab(root, firstTab.dataset.accountTab);
  });
})();
