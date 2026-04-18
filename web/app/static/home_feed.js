function initWooferFeedPager(root) {
  const track = root.querySelector("[data-feed-track]");
  const controls = root.querySelector("[data-feed-controls]");
  const prevButton = root.querySelector("[data-feed-prev]");
  const nextButton = root.querySelector("[data-feed-next]");
  const status = root.querySelector("[data-feed-status]");
  const feedUrl = root.dataset.feedUrl || "";
  const mode = root.dataset.feedMode || "best_match";

  if (!track || !controls || !prevButton || !nextButton || !status || !feedUrl) {
    return;
  }

  const initialCount = track.querySelectorAll("[data-feed-item]").length;
  const initialNextCursor = root.dataset.nextCursor || "";
  const initialStart = Math.max(1, Number(root.dataset.pageStart || 1));
  const initialEnd = Math.max(initialStart, Number(root.dataset.pageEnd || initialCount || initialStart));

  const pages = [
    {
      html: track.innerHTML,
      count: initialCount,
      start: initialStart,
      end: initialCount ? initialEnd : 0,
      nextCursor: initialNextCursor,
    },
  ];

  let currentPageIndex = 0;
  let isLoading = false;
  const scrollTolerance = 12;

  function currentPage() {
    return pages[currentPageIndex];
  }

  function canScrollCurrentPage() {
    return track.scrollWidth > track.clientWidth + scrollTolerance;
  }

  function isAtStart() {
    return track.scrollLeft <= scrollTolerance;
  }

  function isAtEnd() {
    return track.scrollLeft + track.clientWidth >= track.scrollWidth - scrollTolerance;
  }

  function scrollCurrentPage(direction) {
    track.scrollBy({
      left: direction * track.clientWidth,
      behavior: "smooth",
    });
  }

  function setStatus(message, state) {
    status.textContent = message;
    status.dataset.state = state || "ready";
  }

  function syncUi() {
    const page = currentPage();
    const hasPrevious = currentPageIndex > 0 || !isAtStart();
    const hasNext = currentPageIndex < pages.length - 1 || Boolean(page.nextCursor) || !isAtEnd();
    const hasPagination = hasPrevious || hasNext || canScrollCurrentPage();

    root.classList.add("is-paged");
    controls.hidden = !hasPagination;

    prevButton.disabled = !hasPrevious || isLoading;
    nextButton.disabled = !hasNext || isLoading;

    if (page.count) {
      setStatus(`Showing ${page.start}-${page.end}`, "ready");
    } else {
      setStatus("No more pets right now", "idle");
    }
  }

  function renderPage(index, { focusTop = false } = {}) {
    currentPageIndex = index;
    track.innerHTML = pages[index].html;
    track.scrollLeft = 0;
    syncUi();

    if (focusTop) {
      root.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function buildFeedUrl(cursor) {
    const params = new URLSearchParams({ mode });
    if (cursor) {
      params.set("cursor", cursor);
    }
    return `${feedUrl}?${params.toString()}`;
  }

  async function loadNextPage() {
    const page = currentPage();
    if (!page.nextCursor || isLoading) {
      return;
    }

    isLoading = true;
    syncUi();
    setStatus("Loading more pets...", "loading");

    try {
      const response = await fetch(buildFeedUrl(page.nextCursor), {
        method: "GET",
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      const payload = await response.json();

      if (payload?.redirect_url) {
        window.location.assign(payload.redirect_url);
        return;
      }

      if (!response.ok || !payload.ok) {
        throw new Error(payload?.error?.message || "We couldn't load more pets right now.");
      }

      const nextCount = Math.max(0, Number(payload.count || 0));
      const nextStart = page.end + 1;
      const nextEnd = nextCount ? page.end + nextCount : page.end;

      pages.push({
        html: payload.html || "",
        count: nextCount,
        start: nextStart,
        end: nextEnd,
        nextCursor: payload.next_cursor || "",
      });

      renderPage(pages.length - 1, { focusTop: true });
    } catch (error) {
      isLoading = false;
      syncUi();
      setStatus(error.message || "We couldn't load more pets right now.", "error");
      return;
    }

    isLoading = false;
    syncUi();
  }

  prevButton.addEventListener("click", () => {
    if (isLoading) {
      return;
    }

    if (canScrollCurrentPage() && !isAtStart()) {
      scrollCurrentPage(-1);
      return;
    }

    if (currentPageIndex === 0) {
      return;
    }

    renderPage(currentPageIndex - 1, { focusTop: true });
  });

  nextButton.addEventListener("click", () => {
    if (isLoading) {
      return;
    }

    if (canScrollCurrentPage() && !isAtEnd()) {
      scrollCurrentPage(1);
      return;
    }

    if (currentPageIndex < pages.length - 1) {
      renderPage(currentPageIndex + 1, { focusTop: true });
      return;
    }

    loadNextPage();
  });

  track.addEventListener(
    "scroll",
    () => {
      if (!isLoading) {
        syncUi();
      }
    },
    { passive: true }
  );

  track.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-feed-summary-toggle]");
    if (!toggle) {
      return;
    }

    const card = toggle.closest("[data-feed-item]");
    if (!card) {
      return;
    }

    const isExpanded = card.classList.toggle("is-summary-expanded");
    toggle.setAttribute("aria-expanded", isExpanded ? "true" : "false");
    toggle.textContent = isExpanded ? "Show less" : "Read more";
  });

  window.addEventListener("resize", syncUi);
  syncUi();
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-feed-pager]").forEach((root) => {
    initWooferFeedPager(root);
  });
});
