function initWooferPetGallery(root) {
  const stageImage = root.querySelector("[data-gallery-image]");
  const counter = root.querySelector("[data-gallery-counter]");
  const lightbox = root.querySelector("[data-gallery-lightbox]");
  const lightboxImage = root.querySelector("[data-gallery-lightbox-image]");
  const lightboxCounter = root.querySelector("[data-gallery-lightbox-counter]");
  const lightboxCaption = root.querySelector("[data-gallery-lightbox-caption]");
  const thumbs = Array.from(root.querySelectorAll("[data-gallery-thumb]"));
  const openButton = root.querySelector("[data-gallery-open]");
  const prevButtons = Array.from(root.querySelectorAll("[data-gallery-prev]"));
  const nextButtons = Array.from(root.querySelectorAll("[data-gallery-next]"));
  const closeButtons = Array.from(root.querySelectorAll("[data-gallery-close]"));
  const petName = root.dataset.petName || "pet";

  if (!stageImage || thumbs.length === 0) {
    return;
  }

  const photos = thumbs.map((thumb, index) => ({
    src: thumb.dataset.src,
    alt: `${petName} photo ${index + 1}`,
  }));

  let activeIndex = Number(root.dataset.initialIndex || 0);

  function setButtonState() {
    const hasMultiple = photos.length > 1;
    prevButtons.forEach((button) => {
      button.disabled = !hasMultiple;
    });
    nextButtons.forEach((button) => {
      button.disabled = !hasMultiple;
    });
  }

  function updateGallery() {
    const current = photos[activeIndex];
    stageImage.src = current.src;
    stageImage.alt = current.alt;
    if (counter) {
      counter.textContent = `Photo ${activeIndex + 1} of ${photos.length}`;
    }

    thumbs.forEach((thumb, index) => {
      const isActive = index === activeIndex;
      thumb.classList.toggle("is-active", isActive);
      thumb.setAttribute("aria-pressed", isActive ? "true" : "false");
    });

    if (lightboxImage) {
      lightboxImage.src = current.src;
      lightboxImage.alt = current.alt;
    }
    if (lightboxCounter) {
      lightboxCounter.textContent = `Photo ${activeIndex + 1} of ${photos.length}`;
    }
    if (lightboxCaption) {
      lightboxCaption.textContent = `${petName} photo ${activeIndex + 1}`;
    }
  }

  function goTo(index) {
    if (!photos.length) {
      return;
    }
    activeIndex = (index + photos.length) % photos.length;
    updateGallery();
  }

  function openLightbox() {
    if (!lightbox) {
      return;
    }
    lightbox.hidden = false;
    lightbox.classList.add("is-open");
    document.body.style.overflow = "hidden";
  }

  function closeLightbox() {
    if (!lightbox) {
      return;
    }
    lightbox.hidden = true;
    lightbox.classList.remove("is-open");
    document.body.style.overflow = "";
  }

  thumbs.forEach((thumb, index) => {
    thumb.addEventListener("click", () => goTo(index));
  });

  prevButtons.forEach((button) => {
    button.addEventListener("click", () => goTo(activeIndex - 1));
  });

  nextButtons.forEach((button) => {
    button.addEventListener("click", () => goTo(activeIndex + 1));
  });

  if (openButton) {
    openButton.addEventListener("click", openLightbox);
  }

  closeButtons.forEach((button) => {
    button.addEventListener("click", closeLightbox);
  });

  document.addEventListener("keydown", (event) => {
    const isLightboxOpen = lightbox && !lightbox.hidden;
    if (!isLightboxOpen) {
      return;
    }
    if (event.key === "Escape") {
      closeLightbox();
    } else if (event.key === "ArrowLeft") {
      goTo(activeIndex - 1);
    } else if (event.key === "ArrowRight") {
      goTo(activeIndex + 1);
    }
  });

  setButtonState();
  updateGallery();
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-gallery]").forEach((root) => {
    initWooferPetGallery(root);
  });
});
