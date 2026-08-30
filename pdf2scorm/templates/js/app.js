(function () {
  "use strict";

  var config = window.PDF2SCORM_CONFIG;
  var store = window.ScormStore;
  var book = document.getElementById("book");
  var stage = document.getElementById("stage");
  var pageInput = document.getElementById("pageInput");
  var pageTotal = document.getElementById("pageTotal");
  var progressBar = document.getElementById("progressBar");
  var progressText = document.getElementById("progressText");
  var zoomText = document.getElementById("zoomText");
  var modeBtn = document.getElementById("modeBtn");
  var modeText = document.getElementById("modeText");
  var buttons = {
    first: document.getElementById("firstBtn"),
    prev: document.getElementById("prevBtn"),
    next: document.getElementById("nextBtn"),
    last: document.getElementById("lastBtn"),
    zoomOut: document.getElementById("zoomOutBtn"),
    zoomIn: document.getElementById("zoomInBtn"),
    fit: document.getElementById("fitBtn"),
    fullscreen: document.getElementById("fullscreenBtn")
  };
  var sideButtons = {
    prev: document.getElementById("sidePrevBtn"),
    next: document.getElementById("sideNextBtn"),
    mobileFullscreenPrev: document.getElementById("mobileFullscreenPrevBtn"),
    mobileFullscreenNext: document.getElementById("mobileFullscreenNextBtn")
  };
  var mobileExitFullscreenBtn = document.getElementById("mobileExitFullscreenBtn");
  var DEFAULT_ZOOM = 1.1;

  var persisted = {};
  store.initialize();
  if (config.resumeEnabled) {
    persisted = store.load() || {};
  }

  var state = {
    page: clampPage(persisted.page || 1),
    highest: clampPage(persisted.highest || persisted.page || 1),
    totalPages: config.totalPages,
    viewMode: persisted.viewMode || config.desktopViewMode || "spread",
    zoom: Number.isFinite(persisted.zoom) ? clampZoom(persisted.zoom) : DEFAULT_ZOOM,
    animating: false,
    completed: Boolean(persisted.completed)
  };

  var touchStart = null;
  var dragPan = null;
  var resizeTimer = null;
  pageTotal.textContent = "/ " + state.totalPages;
  pageInput.max = String(state.totalPages);
  document.documentElement.style.setProperty("--turn-duration", config.animationDurationMs + "ms");

  render();
  save(false);
  setInterval(function () {
    save(true);
  }, 60000);

  buttons.first.addEventListener("click", function () { goTo(1, "prev"); });
  buttons.prev.addEventListener("click", function () { goTo(previousPage(), "prev"); });
  buttons.next.addEventListener("click", function () { goTo(nextPage(), "next"); });
  sideButtons.prev.addEventListener("click", function () { goTo(previousPage(), "prev"); });
  sideButtons.next.addEventListener("click", function () { goTo(nextPage(), "next"); });
  sideButtons.mobileFullscreenPrev.addEventListener("click", function () { goTo(previousPage(), "prev"); });
  sideButtons.mobileFullscreenNext.addEventListener("click", function () { goTo(nextPage(), "next"); });
  buttons.last.addEventListener("click", function () { goTo(state.totalPages, "next"); });
  buttons.zoomOut.addEventListener("click", function () { setZoom(state.zoom - 0.1); });
  buttons.zoomIn.addEventListener("click", function () { setZoom(state.zoom + 0.1); });
  buttons.fit.addEventListener("click", function () { setZoom(DEFAULT_ZOOM); });
  buttons.fullscreen.addEventListener("click", toggleFullscreen);
  mobileExitFullscreenBtn.addEventListener("click", exitFullscreen);
  modeBtn.addEventListener("click", toggleMode);
  pageInput.addEventListener("change", function () {
    goTo(parseInt(pageInput.value, 10), parseInt(pageInput.value, 10) >= state.page ? "next" : "prev");
  });

  document.addEventListener("keydown", function (event) {
    if (event.target && ["INPUT", "TEXTAREA", "SELECT"].indexOf(event.target.tagName) >= 0) {
      return;
    }
    if (event.key === "ArrowLeft" || event.key === "PageUp") goTo(previousPage(), "prev");
    if (event.key === "ArrowRight" || event.key === "PageDown") goTo(nextPage(), "next");
    if (event.key === "Home") goTo(1, "prev");
    if (event.key === "End") goTo(state.totalPages, "next");
    if (event.key === "+" || event.key === "=") setZoom(state.zoom + 0.1);
    if (event.key === "-") setZoom(state.zoom - 0.1);
    if (event.key.toLowerCase() === "f") toggleFullscreen();
  });

  stage.addEventListener("touchstart", function (event) {
    var touch = event.changedTouches[0];
    touchStart = { x: touch.clientX, y: touch.clientY };
  }, { passive: true });

  stage.addEventListener("touchend", function (event) {
    if (!touchStart) return;
    var touch = event.changedTouches[0];
    var dx = touch.clientX - touchStart.x;
    var dy = touch.clientY - touchStart.y;
    touchStart = null;
    if (Math.abs(dx) >= 50 && Math.abs(dx) > Math.abs(dy) * 1.5) {
      goTo(dx < 0 ? nextPage() : previousPage(), dx < 0 ? "next" : "prev");
    }
  }, { passive: true });

  stage.addEventListener("wheel", function (event) {
    if (!event.ctrlKey || !isDesktopViewport()) {
      return;
    }
    event.preventDefault();
    setZoom(state.zoom + (event.deltaY < 0 ? 0.1 : -0.1));
  }, { passive: false });

  stage.addEventListener("pointerdown", function (event) {
    if (!canStartDragPan(event)) {
      return;
    }
    dragPan = {
      pointerId: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      scrollLeft: stage.scrollLeft,
      scrollTop: stage.scrollTop
    };
    stage.classList.add("is-dragging");
    stage.setPointerCapture(event.pointerId);
    event.preventDefault();
  });

  stage.addEventListener("pointermove", function (event) {
    if (!dragPan || event.pointerId !== dragPan.pointerId) {
      return;
    }
    stage.scrollLeft = dragPan.scrollLeft - (event.clientX - dragPan.x);
    stage.scrollTop = dragPan.scrollTop - (event.clientY - dragPan.y);
    event.preventDefault();
  });

  stage.addEventListener("pointerup", endDragPan);
  stage.addEventListener("pointercancel", endDragPan);

  window.addEventListener("resize", function () {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(function () {
      render();
    }, 100);
  });

  document.addEventListener("fullscreenchange", function () {
    updateFullscreenState();
    render();
  });

  window.addEventListener("beforeunload", function () {
    save(true);
    store.finish();
  });

  function render(direction, previousPageValue) {
    var visualMode = currentVisualMode();
    var spread = createSpread(state.page, visualMode);
    book.replaceChildren(spread);
    if (direction && config.animationEnabled && !prefersReducedMotion()) {
      book.appendChild(createFlipSheet(direction, previousPageValue, state.page, visualMode));
    }
    stage.classList.toggle("is-zoomed", effectiveZoom() > 1.05);
    centerBookWhenNeeded();
    updatePannableState();
    updateControls();
  }

  function createSpread(pageValue, visualMode) {
    var spread = document.createElement("div");
    spread.className = "spread" + (visualMode === "single" ? " single" : "");
    spread.style.setProperty("--page-ratio", String(pageRatio(pageValue)));
    spread.style.setProperty("--page-width", pageWidth(visualMode) + "px");

    pageNumbersForPage(pageValue, visualMode).forEach(function (pageNumber) {
      spread.appendChild(createPage(pageNumber, pageValue));
    });
    return spread;
  }

  function replaceBaseSpread(pageValue, visualMode) {
    var currentSpread = book.querySelector(".spread");
    var nextSpread = createSpread(pageValue, visualMode);
    if (currentSpread) {
      currentSpread.replaceWith(nextSpread);
    } else {
      book.prepend(nextSpread);
    }
  }

  function updatePageMetrics() {
    var visualMode = currentVisualMode();
    var width = pageWidth(visualMode) + "px";
    var ratio = String(activePageRatio());
    var spread = book.querySelector(".spread");
    stage.classList.toggle("is-zoomed", effectiveZoom() > 1.05);
    if (spread) {
      spread.classList.toggle("single", visualMode === "single");
      spread.style.setProperty("--page-ratio", ratio);
      spread.style.setProperty("--page-width", width);
    }
    Array.prototype.forEach.call(book.querySelectorAll(".flip-sheet"), function (sheet) {
      sheet.style.setProperty("--page-width", width);
    });
    updatePannableState();
  }

  function createPage(pageNumber, ratioPage) {
    var el = document.createElement("article");
    el.className = "page";
    el.style.setProperty("--page-ratio", String(pageRatio(pageNumber || ratioPage || state.page)));
    if (!pageNumber) {
      el.classList.add("blank");
      el.setAttribute("aria-label", "Blank page");
      return el;
    }
    var page = config.pages[pageNumber - 1];
    var img = document.createElement("img");
    img.className = "page-image";
    img.src = page.src;
    img.alt = "Page " + pageNumber + " of " + state.totalPages;
    img.decoding = "async";
    el.appendChild(img);
    if (shouldWatermark(pageNumber)) {
      var wm = document.createElement("img");
      wm.className = "watermark wm-" + config.watermark.position;
      wm.src = config.watermark.src;
      wm.alt = "";
      wm.setAttribute("aria-hidden", "true");
      wm.style.setProperty("--watermark-width", config.watermark.widthPercent + "%");
      wm.style.setProperty("--watermark-opacity", String(1 - config.watermark.transparencyPercent / 100));
      el.appendChild(wm);
    }
    return el;
  }

  function createFlipSheet(direction, previousPageValue, targetPageValue, visualMode) {
    var oldNumbers = pageNumbersForPage(previousPageValue, visualMode);
    var newNumbers = pageNumbersForPage(targetPageValue, visualMode);
    var frontPage = visualMode === "single" ? oldNumbers[0] : direction === "next" ? oldNumbers[1] : oldNumbers[0];
    var backPage = visualMode === "single" ? newNumbers[0] : direction === "next" ? newNumbers[0] : newNumbers[1];
    var sheet = document.createElement("div");
    sheet.className = "flip-sheet " + direction + (visualMode === "single" ? " single" : "");
    sheet.style.setProperty("--page-ratio", String(pageRatio(frontPage || backPage || targetPageValue)));
    sheet.style.setProperty("--page-width", pageWidth(visualMode) + "px");
    if (visualMode === "spread") {
      var width = pageWidth("spread");
      sheet.style.left = "0px";
      sheet.style.right = "auto";
      sheet.style.width = (width * 2 + 14) + "px";
      sheet.style.height = (width / pageRatio(frontPage || backPage || targetPageValue)) + "px";
    }
    sheet.appendChild(createFlipFace("front", frontPage));
    sheet.appendChild(createFlipFace("back", backPage));
    sheet.appendChild(createDecor("turn-shadow"));
    sheet.appendChild(createDecor("page-curl"));
    sheet.appendChild(createDecor("cloth-wave"));
    sheet.addEventListener("animationend", function (event) {
      if (event.target === sheet && visualMode === "single") {
        sheet.remove();
      }
    });
    return sheet;
  }

  function createFlipFace(side, pageNumber) {
    var face = document.createElement("div");
    face.className = "flip-face " + side;
    face.appendChild(createPage(pageNumber));
    return face;
  }

  function createDecor(className) {
    var el = document.createElement("div");
    el.className = className;
    return el;
  }

  function pageNumbersForRender(visualMode) {
    if (visualMode === "single") {
      return [state.page];
    }
    return pageNumbersForPage(state.page, visualMode);
  }

  function pageNumbersForPage(page, visualMode) {
    if (visualMode === "single") {
      return [page];
    }
    if (page <= 1) {
      return [null, 1];
    }
    var left = page % 2 === 0 ? page : page - 1;
    return [left, left + 1 <= state.totalPages ? left + 1 : null];
  }

  function currentVisualMode() {
    if (window.matchMedia("(max-width: 760px)").matches) {
      return "single";
    }
    return state.viewMode;
  }

  function goTo(page, direction) {
    page = clampPage(page);
    if (state.animating || page === state.page) {
      updateControls();
      return;
    }
    var previousPageValue = state.page;
    var targetPageValue = page;
    var visualMode = currentVisualMode();
    state.animating = true;
    if (!config.animationEnabled || prefersReducedMotion()) {
      state.page = targetPageValue;
      state.highest = Math.max(state.highest, targetPageValue);
      render();
      save(true);
      state.animating = false;
      updateControls();
      return;
    }
    book.replaceChildren(createSpread(previousPageValue, visualMode));
    var sheet = createFlipSheet(direction, previousPageValue, targetPageValue, visualMode);
    book.appendChild(sheet);
    stage.classList.toggle("is-zoomed", effectiveZoom() > 1.05);
    updateControls();
    if (visualMode === "spread") {
      stage.classList.add("is-turning");
      playSpreadFlip(sheet, direction, previousPageValue, targetPageValue, visualMode);
    } else {
      window.setTimeout(function () {
        state.page = targetPageValue;
        state.highest = Math.max(state.highest, targetPageValue);
        replaceBaseSpread(targetPageValue, visualMode);
        save(true);
        centerBookWhenNeeded();
      }, 120);
      window.setTimeout(function () {
        state.animating = false;
        removeFlipSheets();
        stage.classList.remove("is-turning");
        updateControls();
      }, 280);
    }
  }

  function playSpreadFlip(sheet, direction, previousPageValue, targetPageValue, visualMode) {
    var width = pageWidth("spread");
    var gap = 14;
    var duration = Math.max(160, config.animationDurationMs || 350);
    var front = sheet.querySelector(".flip-face.front");
    var back = sheet.querySelector(".flip-face.back");
    var shadow = sheet.querySelector(".turn-shadow");
    var curl = sheet.querySelector(".page-curl");
    var wave = sheet.querySelector(".cloth-wave");
    var midCommitted = false;
    var start = performance.now();

    initializeSpreadFlipLayers(direction, width, gap, front, back, shadow, curl, wave);

    function frame(now) {
      var raw = Math.min(1, (now - start) / duration);
      var p = easeReference(raw);
      var travel = Math.ceil(width * p);
      var foldTravel = (width + gap) * p;

      if (!midCommitted && p >= 0.5) {
        midCommitted = true;
        state.page = targetPageValue;
        state.highest = Math.max(state.highest, targetPageValue);
        replaceBaseSpread(targetPageValue, visualMode);
        save(true);
      }

      applySpreadFlipFrame(direction, width, gap, travel, foldTravel, p, front, back, shadow, curl, wave);

      if (raw < 1) {
        window.requestAnimationFrame(frame);
        return;
      }
      state.page = targetPageValue;
      state.highest = Math.max(state.highest, targetPageValue);
      replaceBaseSpread(targetPageValue, visualMode);
      save(true);
      state.animating = false;
      removeFlipSheets();
      stage.classList.remove("is-turning");
      centerBookWhenNeeded();
      updateControls();
    }

    window.requestAnimationFrame(frame);
  }

  function initializeSpreadFlipLayers(direction, width, gap, front, back, shadow, curl, wave) {
    [front, back].forEach(function (face) {
      face.style.width = "0px";
      face.style.height = "100%";
      face.style.left = "";
      face.style.right = "";
      face.style.transform = "";
      face.style.filter = "";
      face.style.opacity = "1";
      face.classList.remove("front-flipping", "back-flipping");
    });
    shadow.style.width = "0px";
    shadow.style.opacity = "0";
    curl.style.opacity = "0";
    wave.style.opacity = "0";
    if (direction === "next") {
      front.classList.add("front-flipping");
      back.classList.add("front-flipping");
      front.style.left = (width + gap) + "px";
      front.style.width = width + "px";
      back.style.left = (width + gap) + "px";
    } else {
      front.classList.add("back-flipping");
      back.classList.add("back-flipping");
      front.style.left = "0px";
      front.style.width = width + "px";
      back.style.left = "0px";
    }
  }

  function applySpreadFlipFrame(direction, width, gap, travel, foldTravel, p, front, back, shadow, curl, wave) {
    var frontWidth = Math.max(0, width - travel);
    var backWidth = Math.min(width, travel);
    var shadowWidth = Math.min(travel, 600);
    var fadeProgress = p >= 0.9 ? (p - 0.9) / 0.1 : 0;
    var shadowOpacity = p >= 0.9 ? 1 - fadeProgress * 0.6 : 1;
    var introProgress = Math.min(1, p / 0.08);
    var curlOpacity = (p >= 0.9 ? 0.64 - fadeProgress * 0.64 : 0.64) * introProgress;
    var waveOpacity = (p >= 0.9 ? 0.2 - fadeProgress * 0.2 : 0.2) * introProgress;

    if (direction === "next") {
      front.style.left = (width + gap - foldTravel) + "px";
      front.style.width = frontWidth + "px";
      front.style.transform = "";
      back.style.left = (width + gap - foldTravel) + "px";
      back.style.width = backWidth + "px";
      back.style.transform = "";
      shadow.style.left = Math.max(0, width + gap - foldTravel - shadowWidth / 2) + "px";
      shadow.style.right = "";
      curl.style.left = Math.max(0, width + gap - foldTravel - 10) + "px";
      wave.style.transform = "translateX(" + (44 - p * 88).toFixed(1) + "%)";
    } else {
      front.style.left = foldTravel + "px";
      front.style.width = frontWidth + "px";
      front.style.transform = "";
      back.style.left = foldTravel + "px";
      back.style.width = backWidth + "px";
      back.style.transform = "";
      shadow.style.left = Math.max(0, foldTravel - shadowWidth / 2) + "px";
      shadow.style.right = "";
      curl.style.left = Math.max(0, Math.min(width * 2 + gap - 20, foldTravel - 10)) + "px";
      wave.style.transform = "translateX(" + (-44 + p * 88).toFixed(1) + "%)";
    }

    shadow.style.width = shadowWidth + "px";
    shadow.style.opacity = Math.max(0, shadowOpacity).toFixed(2);
    curl.style.opacity = Math.max(0, curlOpacity).toFixed(2);
    wave.style.opacity = Math.max(0, waveOpacity).toFixed(2);
  }

  function easeReference(value) {
    return cubicBezierEase(value, 0.25, 0.1, 0.25, 1);
  }

  function cubicBezierEase(value, x1, y1, x2, y2) {
    var u = value;
    for (var i = 0; i < 5; i += 1) {
      var oneMinusU = 1 - u;
      var x = 3 * oneMinusU * oneMinusU * u * x1 + 3 * oneMinusU * u * u * x2 + u * u * u;
      var dx = 3 * oneMinusU * oneMinusU * x1 + 6 * oneMinusU * u * (x2 - x1) + 3 * u * u * (1 - x2);
      if (Math.abs(dx) < 0.0001) {
        break;
      }
      u -= (x - value) / dx;
      u = Math.max(0, Math.min(1, u));
    }
    var oneMinusUFinal = 1 - u;
    return 3 * oneMinusUFinal * oneMinusUFinal * u * y1 + 3 * oneMinusUFinal * u * u * y2 + u * u * u;
  }

  function nextPage() {
    return state.page + (currentVisualMode() === "spread" && state.page > 1 ? 2 : 1);
  }

  function previousPage() {
    return state.page - (currentVisualMode() === "spread" && state.page > 2 ? 2 : 1);
  }

  function toggleMode() {
    state.viewMode = state.viewMode === "spread" ? "single" : "spread";
    render();
    save(true);
  }

  function setZoom(value) {
    var oldZoom = state.zoom;
    var anchor = captureViewportAnchor();
    state.zoom = clampZoom(value);
    if (oldZoom === state.zoom) {
      updateControls();
      return;
    }
    updatePageMetrics();
    restoreViewportAnchor(anchor);
    save(true);
  }

  function canStartDragPan(event) {
    if (!isDesktopViewport() || event.pointerType !== "mouse" || event.button !== 0 || state.animating) {
      return false;
    }
    if (event.target.closest("button, input, textarea, select, label")) {
      return false;
    }
    return canPanStage();
  }

  function endDragPan(event) {
    if (!dragPan || event.pointerId !== dragPan.pointerId) {
      return;
    }
    stage.classList.remove("is-dragging");
    if (stage.hasPointerCapture(event.pointerId)) {
      stage.releasePointerCapture(event.pointerId);
    }
    dragPan = null;
  }

  function toggleFullscreen() {
    try {
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen();
      } else {
        exitFullscreen();
      }
    } catch (error) {
      return;
    }
  }

  function exitFullscreen() {
    try {
      if (document.fullscreenElement) {
        document.exitFullscreen();
      }
    } catch (error) {
      return;
    }
  }

  function updateFullscreenState() {
    document.documentElement.classList.toggle("is-fullscreen", Boolean(document.fullscreenElement));
  }

  function save(commit) {
    var saved = store.save(state);
    state.completed = saved.completed;
    if (commit) {
      store.commit();
    }
    updateControls();
  }

  function updateControls() {
    pageInput.value = String(state.page);
    var progress = Math.round((state.highest / state.totalPages) * 100);
    progressBar.value = progress;
    progressText.textContent = progress + "%";
    zoomText.textContent = Math.round(state.zoom * 100) + "%";
    buttons.first.disabled = state.animating || state.page <= 1;
    buttons.prev.disabled = state.animating || state.page <= 1;
    buttons.next.disabled = state.animating || state.page >= state.totalPages;
    buttons.last.disabled = state.animating || state.page >= state.totalPages;
    sideButtons.prev.disabled = state.animating || state.page <= 1;
    sideButtons.next.disabled = state.animating || state.page >= state.totalPages;
    sideButtons.mobileFullscreenPrev.disabled = state.animating || state.page <= 1;
    sideButtons.mobileFullscreenNext.disabled = state.animating || state.page >= state.totalPages;
    buttons.zoomOut.disabled = state.zoom <= 0.5;
    buttons.zoomIn.disabled = state.zoom >= 2.5;
    modeBtn.disabled = !isDesktopViewport();
    modeText.textContent = currentVisualMode() === "spread" ? "Spread" : "Single";
  }

  function removeFlipSheets() {
    Array.prototype.forEach.call(book.querySelectorAll(".flip-sheet"), function (sheet) {
      sheet.remove();
    });
  }

  function shouldWatermark(pageNumber) {
    if (!config.watermark.enabled) return false;
    if (pageNumber === 1 && !config.watermark.cover) return false;
    return true;
  }

  function clampPage(page) {
    if (!Number.isFinite(page)) return 1;
    return Math.max(1, Math.min(config.totalPages, page));
  }

  function clampZoom(value) {
    return Math.max(0.5, Math.min(2.5, Math.round(value * 10) / 10));
  }

  function pageRatio(pageNumber) {
    var page = config.pages[Math.max(0, Math.min(state.totalPages - 1, (pageNumber || 1) - 1))];
    return page.width / page.height;
  }

  function activePageRatio() {
    return pageRatio(state.page);
  }

  function pageWidth(visualMode) {
    var ratio = activePageRatio();
    var toolbarReserve = isDesktopViewport() ? 150 : document.fullscreenElement ? 0 : 82;
    var availableHeight = Math.max(260, window.innerHeight - toolbarReserve - 34);
    var byHeight = availableHeight * ratio;
    var byWidth = visualMode === "spread"
      ? (window.innerWidth - 72) / 2
      : window.innerWidth - 48;
    return Math.max(220, Math.floor(Math.min(byHeight, byWidth) * effectiveZoom()));
  }

  function centerBookWhenNeeded() {
    window.requestAnimationFrame(function () {
      var canScrollX = stage.scrollWidth > stage.clientWidth;
      var canScrollY = stage.scrollHeight > stage.clientHeight;
      if (canScrollX) {
        stage.scrollLeft = Math.max(0, (stage.scrollWidth - stage.clientWidth) / 2);
      } else {
        stage.scrollLeft = 0;
      }
      if (canScrollY && effectiveZoom() <= 1.05) {
        stage.scrollTop = 0;
      }
      updatePannableState();
    });
  }

  function updatePannableState() {
    window.requestAnimationFrame(function () {
      stage.classList.toggle("is-pannable", isDesktopViewport() && canPanStage() && !state.animating);
    });
  }

  function canPanStage() {
    return stage.scrollWidth > stage.clientWidth + 1 || stage.scrollHeight > stage.clientHeight + 1;
  }

  function effectiveZoom() {
    return isDesktopViewport() ? state.zoom : 1;
  }

  function isDesktopViewport() {
    return !window.matchMedia("(max-width: 760px)").matches;
  }

  function captureViewportAnchor() {
    return {
      xRatio: stage.scrollWidth > 0 ? (stage.scrollLeft + stage.clientWidth / 2) / stage.scrollWidth : 0.5,
      yRatio: stage.scrollHeight > 0 ? (stage.scrollTop + stage.clientHeight / 2) / stage.scrollHeight : 0.5
    };
  }

  function restoreViewportAnchor(anchor) {
    window.requestAnimationFrame(function () {
      var maxLeft = Math.max(0, stage.scrollWidth - stage.clientWidth);
      var maxTop = Math.max(0, stage.scrollHeight - stage.clientHeight);
      stage.scrollLeft = Math.max(0, Math.min(maxLeft, anchor.xRatio * stage.scrollWidth - stage.clientWidth / 2));
      stage.scrollTop = Math.max(0, Math.min(maxTop, anchor.yRatio * stage.scrollHeight - stage.clientHeight / 2));
    });
  }

  function prefersReducedMotion() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }
})();
