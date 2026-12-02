(() => {
  const root = document.documentElement;
  const data = JSON.parse(document.getElementById("itinerary-data").textContent);
  const route = data.routes[0];
  const storageKey = "travel-roadbook.v1." + data.trip.id;
  const mast = document.querySelector(".mast");
  const cover = document.querySelector(".cover-plate .art-image");
  const phoneLayout = matchMedia("screen and (max-width: 700px), screen and (orientation: landscape) and (max-height: 500px) and (pointer: coarse)");
  const dayPages = Array.from(document.querySelectorAll("[data-day-page]"));
  const allDays = dayPages.map(page => page.dataset.dayPage);
  const daysByKey = new Map(dayPages.map(page => [page.dataset.dayPage, page]));
  const dayRail = document.querySelector(".day-nav");
  const dayNavigation = dayRail.parentElement;
  const dayCurrent = document.getElementById("day-current");
  const dayTabs = new Map([...document.querySelectorAll("[data-day-select]")].map(tab => [tab.dataset.daySelect, tab]));
  const planTabs = [...document.querySelectorAll("[data-plan-select]")];
  const planText = [...document.querySelectorAll("[data-plan-eight][data-plan-nine]")];
  const planLinks = new Map([...document.querySelectorAll('a[href^="#"]:not([data-plan-select], [data-clock-link])')]
    .map(link => [link, link.getAttribute("href")]));
  const routeAtlas = document.getElementById("route-atlas");
  const atlasDetails = routeAtlas.closest("details");
  const atlasPages = Array.from(routeAtlas.querySelectorAll("[data-atlas-day]"));
  const atlasByDay = new Map(atlasPages.map(page => [page.dataset.atlasDay, page]));
  const atlasSteps = Array.from(routeAtlas.querySelectorAll("[data-atlas-step]"));
  const atlasPosition = document.getElementById("atlas-position");
  const pins = Array.from(routeAtlas.querySelectorAll("[data-stop]"));
  const placeEntries = new Map(
    Array.from(document.querySelectorAll("[data-place-entry]"), (entry) => [entry.dataset.placeEntry, entry])
  );
  const placeLookup = document.getElementById("place-lookup");
  const placeList = document.querySelector(".place-list");
  const placeDay = document.getElementById("place-day");
  const placeQuery = document.getElementById("place-query");
  const placeQueryClear = document.getElementById("place-query-clear");
  const syncPlaceDay = setupDayPicker(placeDay);
  const placeCount = document.getElementById("place-count");
  const placeReset = document.getElementById("place-reset");
  const placeEmpty = document.getElementById("place-empty");
  const placeViewer = document.getElementById("place-viewer");
  const placeViewerTitle = document.getElementById("place-viewer-title");
  const placeViewerPicture = document.getElementById("place-viewer-picture");
  const placeViewerInfo = document.getElementById("place-viewer-info");
  const placeViewerQuick = document.getElementById("place-viewer-quick");
  const viewerAddress = document.getElementById("place-viewer-address");
  const media = JSON.parse(document.getElementById("place-media-data").textContent);
  const artImages = new Map(Array.from(document.querySelectorAll("figure[data-art]"), figure =>
    [figure.dataset.art, figure.querySelector("img")]
  ));
  const placeFrame = placeViewerPicture.querySelector(".place-media-frame");
  const placeImage = placeFrame.querySelector("img");
  const photoStatus = placeFrame.querySelector(".place-photo-status");
  const photoRetry = placeFrame.querySelector(".place-photo-retry");
  const photoFull = placeFrame.querySelector(".place-photo-full");
  const photoPosition = document.getElementById("place-photo-position");
  const photoCaption = document.getElementById("place-photo-caption");
  const photoCredit = document.getElementById("place-photo-credit");
  const photoControls = placeViewerPicture.querySelector(".place-photo-controls");
  const filmstrip = photoControls.querySelector(".place-filmstrip");
  const photoSteps = [...photoControls.querySelectorAll("button")];
  const canViewPlace = typeof placeViewer.showModal === "function";
  const placeSequence = document.getElementById("place-sequence");
  const placeSequenceDays = Array.from(placeSequence.querySelectorAll("[data-place-route]"));
  const sequenceByDay = new Map(placeSequenceDays.map(rail => [rail.dataset.placeRoute, rail]));
  const placeSequenceLink = placeSequence.querySelector("a.text-action");
  const placeSequenceTitle = document.getElementById("place-sequence-title");
  const placeSequenceNav = placeSequence.querySelector(".index-route-nav");
  const previousStop = placeSequenceNav.querySelector('[data-index-step="-1"]');
  const nextStop = placeSequenceNav.querySelector('[data-index-step="1"]');
  const placeBack = document.getElementById("place-back");
  const placeFilters = Array.from(document.querySelectorAll("[data-place-filter]"));
  const views = new Map(Array.from(document.querySelectorAll("[data-guide-view]"), view => [view.dataset.guideView, view]));
  const sceneryStops = new Map([...views].map(([id, view]) => [id, [...view.querySelectorAll("[data-scenery]")]]));
  const sectionIndexes = new Map([...document.querySelectorAll("[data-section-index]")].map(nav => [
    nav.closest("[data-guide-view]").dataset.guideView,
    {nav, entries:[...nav.querySelectorAll("a[href^='#']")].map(link => ({
      link, target:document.getElementById(link.hash.slice(1))
    }))}
  ]));
  const coastScenery = sceneryStage(document.getElementById("coast-scenery"));
  const placeScenery = sceneryStage(document.getElementById("place-scenery"));
  const navLinks = Array.from(document.querySelectorAll("[data-guide-tab]"));
  const returnAnchor = `field-${route.id}--event-${route.return_item_id}`;
  const scheduleID = (key) => daysByKey.get(key)?.id;
  const routeBack = document.getElementById("route-back");
  const sectionNames = {home:"封面", routes:"行程", places:"地点", food:"食单", "travel-tools":"行前准备", [returnAnchor]:"返程"};

  const lookupAnchor = "place-lookup";
  const entryFocus = new Map();
  let historyId = Date.now();
  let activeDay;
  let activePlan;
  let calendar = [];
  let lookupDay = "1";
  let placeKind = "all";
  let activeView;
  let currentLocation;
  let scrollFrame;
  let readingFrame;
  let toastTimer;
  let gallery = [];
  let photoIndex = 0;
  let photoRevision = 0;
  let photoGesture;
  const copyTimers = new WeakMap();

  function keyFor(text) {
    return text.toLowerCase().replace(/[\s·・—–-]/gu, "");
  }

  function readStorage(key) {
    try { return localStorage.getItem(key); } catch { return null; }
  }

  function writeStorage(key, value) {
    try { localStorage.setItem(key, value); } catch {}
  }

  function announce(message, dialog) {
    const status = dialog || document.getElementById("announcement");
    status.textContent = "";
    requestAnimationFrame(() => { status.textContent = message; });
    if (dialog) return;
    const toast = document.getElementById("toast");
    clearTimeout(toastTimer);
    toast.textContent = message;
    toast.hidden = false;
    toastTimer = setTimeout(() => { toast.hidden = true; }, 2000);
  }

  function dayNumber(key) {
    return calendar.indexOf(key) + 1;
  }

  function visitIDs(day) {
    const planned = [];
    for (const item of day.items) {
      planned.push(...[item.from_id, item.place_id, item.to_id].filter(Boolean));
    }
    if (day.stay_id) planned.push(day.stay_id);
    const main = [...new Set(planned)];
    const alternate = [...new Set((day.alternatives || []).map((option) => option.place_id).filter(Boolean))]
      .filter((id) => !main.includes(id));
    return {main, alternate};
  }

  const visits = new Map(route.days.map((day, index) => {
    const {main, alternate} = visitIDs(day);
    for (const id of data.nearby_sights[String(index + 1)] || []) {
      if (!main.includes(id) && !alternate.includes(id)) alternate.push(id);
    }
    return [String(index + 1), {main, alternate}];
  }));
  visits.set("extra", data.extra_day);
  const searchTerms = new Map(data.places.map((place) => [
    place.id, keyFor([place.name, place.area, place.address, ...(place.aliases || [])].filter(Boolean).join(" "))
  ]));
  const placeRegions = [...new Set(Array.from(placeEntries.values(), entry => entry.dataset.region))];

  function appendPlaceGroup(title, entries, expanded) {
    if (!entries.length) return;
    const group = document.createElement("details");
    group.className = "place-group";
    group.open = expanded;
    const summary = document.createElement("summary");
    const label = document.createElement("span");
    label.textContent = title;
    const count = document.createElement("span");
    count.textContent = entries.length + " 处";
    summary.append(label, count);
    const results = document.createElement("div");
    results.className = "place-group-entries";
    results.append(...entries);
    group.append(summary, results);
    placeList.append(group);
  }

  function syncSequenceNav() {
    const rail = sequenceByDay.get(lookupDay);
    const limit = rail.scrollWidth - rail.clientWidth;
    placeSequenceNav.hidden = limit <= 1;
    previousStop.disabled = rail.scrollLeft <= 1;
    nextStop.disabled = rail.scrollLeft >= limit - 1;
  }

  function renderPlaces() {
    const query = keyFor(placeQuery.value.trim());
    placeQueryClear.hidden = !placeQuery.value;
    syncPlaceDay();
    const byDate = placeDay.value !== "all";
    const filtered = Boolean(query) || byDate || placeKind !== "all";
    const {main, alternate} = visits.get(lookupDay);
    const ids = query || !byDate ? [...placeEntries.keys()] : [...main, ...alternate];
    const matches = ids
      .filter(id => !query || searchTerms.get(id)?.includes(query))
      .map(id => placeEntries.get(id))
      .filter(entry => placeKind === "all" || entry.dataset.kind === placeKind);
    const visible = new Set(matches);
    placeList.replaceChildren();
    if (byDate && !query) {
      appendPlaceGroup("当天地点", matches.filter(entry => !alternate.includes(entry.dataset.placeEntry)), true);
      appendPlaceGroup("当天备选", matches.filter(entry => alternate.includes(entry.dataset.placeEntry)), false);
    } else {
      for (const region of placeRegions) {
        const entries = matches.filter(entry => entry.dataset.region === region);
        appendPlaceGroup(region, entries, Boolean(query) || placeKind !== "all");
      }
    }
    const parked = document.createElement("div");
    parked.hidden = true;
    for (const entry of placeEntries.values()) {
      if (!visible.has(entry)) parked.append(entry);
    }
    placeList.append(parked);
    placeSequence.hidden = !byDate || Boolean(query) || placeKind !== "all";
    for (const sequence of placeSequenceDays) sequence.hidden = sequence.dataset.placeRoute !== lookupDay;
    placeSequenceLink.href = routeHash("#" + scheduleID(lookupDay));
    placeSequenceTitle.textContent = `第 ${dayNumber(lookupDay)} 天停靠顺序`;
    const rail = sequenceByDay.get(lookupDay);
    rail.setAttribute("aria-label", placeSequenceTitle.textContent);
    for (const button of [previousStop, nextStop]) button.setAttribute("aria-controls", rail.id);
    syncSequenceNav();
    placeCount.textContent = matches.length + " 处地点";
    placeCount.parentElement.hidden = !filtered;
    placeEmpty.hidden = Boolean(matches.length);
  }

  function selectPlaceKind(kind) {
    placeKind = kind;
    for (const filter of placeFilters) {
      filter.setAttribute("aria-pressed", String(filter.dataset.placeFilter === kind));
    }
  }

  function photoSource(photo) {
    return photo.src || artImages.get(photo.art)?.src;
  }

  function sceneryStage(stage) {
    const layers = Array.from(stage.children);
    let front = 0;
    let scene;
    let request = 0;
    return async (name, getSource) => {
      if (name === scene) return;
      scene = name;
      const revision = ++request;
      const source = getSource?.();
      if (!source) {
        delete stage.dataset.scene;
        for (const layer of layers) {
          layer.removeAttribute("data-visible");
          layer.removeAttribute("src");
        }
        return;
      }
      const incoming = 1 - front;
      const image = layers[incoming];
      image.src = source;
      try { await image.decode(); } catch {
        if (revision === request) scene = undefined;
        return;
      }
      if (revision !== request) return;
      layers[front].removeAttribute("data-visible");
      image.setAttribute("data-visible", "");
      stage.dataset.scene = name;
      front = incoming;
    };
  }

  async function showPlacePhoto(index) {
    if (!gallery.length) return;
    const revision = ++photoRevision;
    photoIndex = Math.min(gallery.length - 1, Math.max(0, index));
    const photo = gallery[photoIndex];
    const source = photoSource(photo);
    const scene = placeViewer.dataset.place + "-" + photoIndex;
    placeFrame.dataset.state = "loading";
    photoRetry.hidden = true;
    photoStatus.textContent = "正在载入这张图";
    photoStatus.hidden = false;
    photoFull.hidden = true;
    if (placeImage.getAttribute("src") !== source || !placeImage.naturalWidth) {
      placeImage.removeAttribute("src");
      placeImage.src = source;
    }
    placeImage.alt = photo.caption;
    photoPosition.textContent = `第 ${photoIndex + 1} 张，共 ${gallery.length} 张`;
    photoCaption.textContent = photo.caption + " · 据实拍绘制";
    photoCredit.href = photo.reference;
    photoCredit.textContent = photo.credit || "查看实拍来源";
    photoSteps[0].disabled = photoIndex === 0;
    photoSteps[1].disabled = photoIndex === gallery.length - 1;
    for (const [index, button] of Array.from(filmstrip.children).entries()) {
      button.setAttribute("aria-pressed", String(index === photoIndex));
    }
    const choice = filmstrip.children[photoIndex].getBoundingClientRect();
    const rail = filmstrip.getBoundingClientRect();
    if (choice.left < rail.left) filmstrip.scrollLeft += choice.left - rail.left;
    if (choice.right > rail.right) filmstrip.scrollLeft += choice.right - rail.right;
    const entry = history.state?.guide;
    if (entry?.overlay && entry.photo !== photoIndex) {
      history.replaceState({...history.state, guide:{...entry, photo:photoIndex}}, "");
    }
    try {
      await placeImage.decode();
    } catch {
      if (revision !== photoRevision) return;
      placeFrame.dataset.state = "failed";
      photoStatus.textContent = "图片暂时无法加载";
      photoRetry.hidden = false;
      placeScenery(null);
      return;
    }
    if (revision !== photoRevision || !placeViewer.open) return;
    placeFrame.dataset.state = "ready";
    photoStatus.hidden = true;
    photoFull.hidden = false;
    placeScenery(scene, () => source);
  }

  function arrangePlaceAddress() {
    const facts = placeViewerInfo.querySelector(".place-facts");
    const address = placeViewer.querySelector(".place-address");
    if (!facts || !address) return;
    const parent = phoneLayout.matches ? placeViewerQuick : facts;
    if (address.parentElement === parent) return;
    const focused = document.activeElement;
    if (phoneLayout.matches) parent.append(address);
    else facts.querySelector(".place-reason").after(address);
    if (address.contains(focused)) focused.focus({preventScroll:true});
  }

  function showPlace(card, imageIndex) {
    const id = card.id.slice(6);
    if (id !== placeViewer.dataset.place) placeScenery(null);
    placeViewer.dataset.place = id;
    placeViewer.dataset.kind = card.closest(".place-entry").dataset.kind;
    placeViewerTitle.textContent = card.querySelector("h4").textContent;
    placeViewerQuick.replaceChildren();
    placeViewerInfo.replaceChildren(card.querySelector(".place-facts").cloneNode(true));
    arrangePlaceAddress();
    gallery = (media.places[id] || []).map(key => media.photos[key]).filter(photoSource);
    placeViewerPicture.hidden = gallery.length === 0;
    photoControls.hidden = gallery.length < 2;
    filmstrip.replaceChildren(...gallery.map((photo, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "place-photo-choice";
      button.setAttribute("aria-label", photo.caption);
      const preview = document.createElement("span");
      preview.className = "place-photo-preview";
      preview.setAttribute("aria-hidden", "true");
      if (Number.isInteger(photo.tile)) {
        const {columns, rows} = media.filmstrip;
        const x = photo.tile % columns;
        const y = Math.floor(photo.tile / columns);
        preview.dataset.tile = "";
        preview.style.backgroundPosition = (x / (columns - 1) * 100) + "% " + (y / (rows - 1) * 100) + "%";
      } else {
        preview.textContent = index + 1;
      }
      button.append(preview);
      button.addEventListener("click", () => showPlacePhoto(index));
      return button;
    }));
    if (media.filmstrip) {
      filmstrip.style.setProperty("--place-preview-strip", `url("${media.filmstrip.src}")`);
      filmstrip.style.setProperty("--place-preview-tiles", `${media.filmstrip.columns * 100}% ${media.filmstrip.rows * 100}%`);
    }
    placeBack.disabled = false;
    if (!placeViewer.open) {
      placeViewer.showModal();
      placeBack.focus({preventScroll:true});
      if (document.readyState === "loading") {
        window.addEventListener("load", () => requestAnimationFrame(() => {
          if (placeViewer.open && document.activeElement === document.body) {
            placeBack.focus({preventScroll:true});
          }
        }), {once:true});
      }
    }
    placeViewer.scrollTop = 0;
    if (gallery.length) showPlacePhoto(imageIndex);
    else placeImage.removeAttribute("src");
  }

  function revealDay() {
    if (!activeDay || dayRail.scrollWidth <= dayRail.clientWidth) return;
    const rail = dayRail.getBoundingClientRect();
    const tab = dayTabs.get(activeDay).getBoundingClientRect();
    if (tab.left < rail.left - 1) dayRail.scrollLeft += tab.left - rail.left;
    if (tab.right > rail.right + 1) dayRail.scrollLeft += tab.right - rail.right;
  }

  function measureBars() {
    root.style.setProperty("--mast-height", mast.offsetHeight + "px");
    root.style.setProperty("--day-rail-height", dayNavigation.offsetHeight + "px");
    for (const {nav} of sectionIndexes.values()) {
      nav.parentElement.style.setProperty("--city-rail-height", nav.offsetHeight + "px");
    }
    revealDay();
  }

  function setMapDay(key) {
    if (!calendar.includes(key)) key = "1";
    const day = dayNumber(key);
    const atlasPage = atlasByDay.get(key);
    for (const page of atlasPages) page.hidden = page !== atlasPage;
    for (const pin of pins) {
      if (pin.dataset.stop === atlasPage.dataset.mapStop) pin.setAttribute("aria-current", "location");
      else pin.removeAttribute("aria-current");
    }
    routeAtlas.dataset.activeDay = atlasPage.dataset.atlasDay;
    atlasPosition.textContent = day + " / " + calendar.length;
    atlasSteps[0].disabled = day === 1;
    atlasSteps[1].disabled = day === calendar.length;
    scheduleReading();
  }

  function routeHash(href, plan = activePlan) {
    const [anchor, query = ""] = href.split("?");
    const params = new URLSearchParams(query);
    if (!params.has("plan") && (plan === 9 || anchor === "#extra-day" || params.get("on") === "extra")) {
      params.set("plan", "9");
    }
    const suffix = params.toString();
    return suffix ? anchor + "?" + suffix : anchor;
  }

  function parseHash(hash) {
    const [fragment, query = ""] = hash.slice(1).split("?");
    const anchor = decodeURIComponent(fragment);
    const params = new URLSearchParams(query);
    const storedDay = params.get("day");
    const oldDay = storedDay !== null && /^\d+$/.test(storedDay) ? String(Math.min(8, Number(storedDay) + 1)) : null;
    const day = allDays.includes(params.get("on")) ? params.get("on") : oldDay;
    const plan = params.get("plan") === "9" || anchor === "extra-day" || day === "extra" ? 9 : 8;
    let id = anchor;
    if (anchor === "travel-log" || anchor === "exports") id = "travel-tools";
    if (anchor === "routes" && day) id = scheduleID(day);
    if (anchor.startsWith(`field-${route.id}--day-`)) id = anchor.replace("field-", "route-");
    if (anchor !== returnAnchor && anchor.startsWith(`field-${route.id}--event-`)) id = anchor.slice(6);
    return {id, day, plan};
  }

  function setPlan(plan) {
    if (activePlan === plan) return;
    activePlan = plan;
    calendar = allDays.filter(key => plan === 9 || key !== "extra");
    activeDay = null;
    root.dataset.plan = String(plan);
    daysByKey.get("extra").hidden = plan !== 9;
    for (const [day, tab] of dayTabs) {
      tab.hidden = !calendar.includes(day);
      tab.setAttribute("aria-label", `第 ${dayNumber(day)} 天 ${tab.dataset.dayName}`);
    }
    for (const control of planTabs) {
      if (Number(control.dataset.planSelect) === plan) control.setAttribute("aria-current", "true");
      else control.removeAttribute("aria-current");
    }
    for (const node of planText) node.textContent = plan === 9 ? node.dataset.planNine : node.dataset.planEight;
    for (const [control, href] of planLinks) control.setAttribute("href", routeHash(href));
    for (const option of placeDay.options) {
      if (!option.dataset.dayName) continue;
      option.hidden = !calendar.includes(option.value);
      option.disabled = option.hidden;
      option.textContent = `第 ${dayNumber(option.value)} 天 · ${option.dataset.dayName}`;
    }
    if (!calendar.includes(lookupDay)) {
      lookupDay = "1";
      placeDay.value = "all";
    }
    for (const pin of pins) {
      const key = pin.dataset.stop;
      const dates = key === "qingdao" ? "第 1–3 天" : key === "weihai" ? `第 4–${plan - 3} 天` :
        key === "yantai" ? `第 ${dayNumber("6")}、${dayNumber("8")} 天` : `第 ${dayNumber("7")} 天`;
      pin.setAttribute("aria-label", pin.textContent.trim() + " · " + dates);
    }
    for (const [day, page] of atlasByDay) page.setAttribute("aria-label", `第 ${dayNumber(day)} 天 · ${page.dataset.atlasTitle}`);
    for (const nav of document.querySelectorAll("[data-stage-day]")) nav.setAttribute("aria-label", `第 ${dayNumber(nav.dataset.stageDay)} 天各段`);
    for (const node of document.querySelectorAll("[data-nine-only]")) node.hidden = plan !== 9;
    setMapDay(routeAtlas.dataset.activeDay);
    renderPlaces();
    updateBudget(Number(budget.querySelector("input:checked").value));
    loadChecks();
    restorePlanner();
    measureBars();
  }

  function scheduleReading() {
    if (!readingFrame) readingFrame = requestAnimationFrame(trackReading);
  }

  function trackReading() {
    readingFrame = 0;
    const mastBottom = mast.getBoundingClientRect().bottom;
    const coverBottom = cover.getBoundingClientRect().bottom;
    root.classList.toggle("phone-cover", phoneLayout.matches && coverBottom > innerHeight * .72);
    if (placeViewer.open) return;
    const line = mastBottom + 28;
    let section = "home";
    for (const [name, view] of views) {
      if (view.getBoundingClientRect().top <= line) section = name;
    }
    if (activeView !== section) {
      activeView = section;
      for (const link of navLinks) {
        if (link.dataset.guideTab === section) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      }
    }
    if (section === "home") {
      const art = coverBottom < innerHeight - 1 ? views.get(section).dataset.scenery : null;
      coastScenery(art, () => artImages.get(art)?.src);
      return;
    }
    const index = sectionIndexes.get(section);
    const cityLine = index && phoneLayout.matches ? line + index.nav.offsetHeight : line;
    if (index) {
      const selected = index.entries.findLast(entry => entry.target.getBoundingClientRect().top <= cityLine);
      for (const entry of index.entries) {
        if (entry === selected) entry.link.setAttribute("aria-current", "location");
        else entry.link.removeAttribute("aria-current");
      }
    }
    const readingLine = section === "routes" ? line + dayNavigation.offsetHeight : cityLine;
    const scene = sceneryStops.get(section).findLast(stop => !stop.hidden && stop.getBoundingClientRect().top <= readingLine);
    const atlas = section === "routes" && atlasDetails.open ? routeAtlas.getBoundingClientRect() : null;
    const mapArt = atlas && atlas.bottom > readingLine && atlas.top < innerHeight * .7
      ? atlasByDay.get(routeAtlas.dataset.activeDay).querySelector("figure[data-art]").dataset.art
      : null;
    const art = mapArt || scene?.dataset.scenery || views.get(section).dataset.scenery || "oldtown";
    coastScenery(art, () => artImages.get(art)?.src);
    if (section !== "routes") return;
    const current = dayPages.findLast(page => !page.hidden && page.getBoundingClientRect().top <= readingLine);
    const day = current?.dataset.dayPage || "1";
    if (activeDay === day) return;
    activeDay = day;
    dayCurrent.firstElementChild.textContent = `第 ${dayNumber(day)} 天`;
    dayCurrent.lastElementChild.textContent = daysByKey.get(day).dataset.dayLabel;
    for (const [key, tab] of dayTabs) {
      if (key === day) tab.setAttribute("aria-current", "date");
      else tab.removeAttribute("aria-current");
    }
    revealDay();
  }

  function reveal(target) {
    revealMenuDish(target);
    for (let node = target; node; node = node.parentElement) {
      if (node.tagName === "DETAILS") node.open = true;
    }
  }

  function showRouteBack(entry, target) {
    const destination = target?.matches(".meal-stop") ? target :
      target?.querySelector(":scope > .activity-body, :scope > .day-brief, :scope > .place-lookup-body");
    routeBack.hidden = !(entry?.from && destination);
    if (!routeBack.hidden) {
      routeBack.textContent = "返回" + sectionNames[entry.from];
      destination.prepend(routeBack);
    }
  }

  function restoreLookup(entry) {
    if (!entry?.lookup) return;
    const [date, query, kind, open] = entry.lookup;
    placeLookup.open = open;
    if (placeDay.value === date && placeQuery.value === query && placeKind === kind) return;
    placeDay.value = date;
    placeQuery.value = query;
    lookupDay = calendar.includes(date) ? date : "1";
    selectPlaceKind(kind);
    renderPlaces();
  }

  function positionView({target, y, focus} = {}) {
    cancelAnimationFrame(scrollFrame);
    scrollFrame = requestAnimationFrame(() => {
      if (y !== undefined) window.scrollTo({top:y, behavior:"instant"});
      else if (target?.id === "top") window.scrollTo({top:0, behavior:"instant"});
      else (target?.closest("[data-menu-page]") || target)?.scrollIntoView({block:"start", behavior:"instant"});
      const node = focus || (target?.tagName === "DETAILS" ? target.firstElementChild : target?.querySelector(":scope > header h2") || target);
      if (node?.isConnected && node.getClientRects().length) {
        if (!node.matches("a,button,input,summary,[tabindex]")) node.tabIndex = -1;
        node.focus({preventScroll:true});
      }
      trackReading();
    });
  }

  function navigate({restore = false} = {}) {
    const entry = history.state?.guide;
    const key = location.hash + ":" + (entry?.id || "");
    if (currentLocation === key) return;
    currentLocation = key;
    cancelAnimationFrame(scrollFrame);
    let destination;
    try { destination = parseHash(location.hash); } catch { destination = {id:"top", plan:8}; }
    setPlan(destination.plan);
    let target = document.getElementById(destination.id || "top");
    if (canViewPlace && target?.matches(".place-card")) {
      if (!placeViewer.open) {
        if (entry?.overlay && restore) {
          restoreLookup(entry);
          window.scrollTo({top:entry.originY, behavior:"instant"});
        }
        if (!entry?.overlay) {
          const backdrop = document.getElementById("view-" + target.id.slice(6)) || document.getElementById("places");
          backdrop.scrollIntoView({block:"start", behavior:"instant"});
        }
      }
      showPlace(target, entry?.photo ?? 0);
      return;
    }
    if (placeViewer.open) placeViewer.close();
    showRouteBack(entry, target);
    if (restore && entry?.y !== undefined) {
      restoreLookup(entry);
      const focus = entryFocus.get(entry.id);
      revealMenuDish(focus?.isConnected ? focus : target);
      positionView({y:entry.y, focus});
      return;
    }
    const atlasDay = target?.closest("[data-atlas-day]");
    if (atlasDay) setMapDay(atlasDay.dataset.atlasDay);
    if (destination.day && ["places", "place-index", lookupAnchor].includes(target?.id)) {
      lookupDay = calendar.includes(destination.day) ? destination.day : "1";
      placeDay.value = String(lookupDay);
      placeQuery.value = "";
      selectPlaceKind("all");
      renderPlaces();
      target = placeLookup;
    }
    if (target) {
      reveal(target);
      if (target?.closest("#place-lookup")) {
        requestAnimationFrame(syncSequenceNav);
      }
      if (location.hash || restore) positionView({target});
      else trackReading();
    }
  }

  function dismissPlace() {
    if (placeBack.disabled) return;
    placeBack.disabled = true;
    if (history.state?.guide?.overlay) {
      history.back();
    } else {
      const card = "view-" + parseHash(location.hash).id.slice(6);
      const fallback = document.getElementById(card) ? card : "place-index";
      history.replaceState({guide:{id:++historyId}}, "", routeHash("#" + fallback));
      navigate();
    }
  }

  function follow(control) {
    if (Number(control.dataset.planSelect) === activePlan) return true;
    const exitExtra = control.dataset.planSelect === "8" && activePlan === 9;
    const href = exitExtra ? "#" + scheduleID(activeDay === "extra" ? "6" : activeDay || "1") + "?plan=8" :
      routeHash(control.dataset.placeLink || control.getAttribute("href"));
    let id;
    try { ({id} = parseHash(href)); } catch { return false; }
    const target = document.getElementById(id);
    if (!target) return false;
    if (control.matches(".coast-pin") && target.dataset.atlasDay) {
      setMapDay(target.dataset.atlasDay);
      return true;
    }
    const opensPlace = canViewPlace && target.matches(".place-card");
    if (location.hash === href && !opensPlace && !href.includes("?")) {
      reveal(target);
      positionView({target});
      return true;
    }
    const entry = history.state?.guide || {id:++historyId};
    entry.y = scrollY;
    entry.lookup = [placeDay.value, placeQuery.value, placeKind, placeLookup.open];
    if (placeViewer.open) entry.photo = photoIndex;
    else entryFocus.set(entry.id, control);
    history.replaceState({...history.state, guide:entry}, "");
    const next = {id:++historyId};
    if (opensPlace) {
      next.overlay = true;
      next.originY = scrollY;
      next.lookup = entry.lookup;
    } else if (!control.matches("[data-guide-tab], [data-day-select], [data-plan-select]")) {
      const section = target.closest("[data-guide-view]")?.dataset.guideView;
      if (section && section !== activeView) next.from = activeView;
    }
    history.pushState({guide:next}, "", href);
    navigate();
    return true;
  }

  root.classList.add("enhanced");
  history.scrollRestoration = "manual";
  routeBack.addEventListener("click", () => history.back());
  if (readStorage(storageKey + ".motion") === "reduced") root.dataset.motion = "reduced";
  if (phoneLayout.matches) {
    for (const guidance of document.querySelectorAll(".day-guidance")) guidance.open = false;
  }
  const revealMenuDish = setupFoodMenus({storageKey, readStorage, writeStorage});
  setupSightBrowsers(root);
  phoneLayout.addEventListener("change", arrangePlaceAddress);
  measureBars();
  if (typeof ResizeObserver !== "undefined") {
    const bars = new ResizeObserver(measureBars);
    bars.observe(mast);
    bars.observe(dayNavigation);
    for (const {nav} of sectionIndexes.values()) bars.observe(nav);
  }
  atlasDetails.addEventListener("toggle", scheduleReading);
  for (const button of atlasSteps) {
    button.addEventListener("click", () => {
      const index = calendar.indexOf(routeAtlas.dataset.activeDay) + Number(button.dataset.atlasStep);
      setMapDay(calendar[index]);
    });
  }
  addEventListener("scroll", scheduleReading, {passive:true});
  addEventListener("resize", scheduleReading, {passive:true});
  window.addEventListener("popstate", () => navigate({restore:true}));
  window.addEventListener("hashchange", () => navigate());
  document.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const control = event.target.closest(canViewPlace ? 'a[href^="#"], [data-place-link]' : 'a[href^="#"]');
    if (control && follow(control)) event.preventDefault();
  });

  for (const page of dayPages) {
    const button = page.querySelector("[data-day-expand]");
    if (!button) continue;
    const activities = Array.from(page.querySelectorAll(".activity"));
    function syncExpand() {
      const expanded = activities.every(activity => activity.open);
      button.setAttribute("aria-expanded", String(expanded));
      button.textContent = expanded ? "收起当天细节" : "展开当天细节";
    }
    page.addEventListener("toggle", (event) => {
      if (event.target.matches(".activity")) syncExpand();
    }, true);
    button.addEventListener("click", () => {
      const opening = activities.some(activity => !activity.open);
      for (const activity of activities) activity.open = opening;
      syncExpand();
    });
  }

  if (canViewPlace) {
    for (const entry of placeEntries.values()) entry.firstElementChild.setAttribute("aria-haspopup", "dialog");
    for (const link of document.querySelectorAll('a[href^="#place-"]')) {
      if (document.getElementById(parseHash(link.hash).id)?.matches(".place-card")) link.setAttribute("aria-haspopup", "dialog");
    }
  }
  placeBack.addEventListener("click", dismissPlace);
  photoRetry.addEventListener("click", () => showPlacePhoto(photoIndex));
  photoFull.addEventListener("click", () => {
    const photo = gallery[photoIndex];
    document.dispatchEvent(new CustomEvent("roadbook:show-photo", {detail:{
      control:photoFull, title:placeViewerTitle.textContent, alt:photo.caption,
      src:photoSource(photo), href:photo.reference, credit:photo.credit || "实拍参考",
    }}));
  });
  placeViewer.addEventListener("close", () => { ++photoRevision; photoGesture = null; });
  viewerAddress.addEventListener("click", () => {
    const address = placeViewer.querySelector(".place-address");
    const heading = address.querySelector("h3");
    heading.tabIndex = -1;
    heading.focus({preventScroll:true});
    address.scrollIntoView({block:"nearest", behavior:"instant"});
  });
  for (const button of photoSteps) {
    button.addEventListener("click", () => showPlacePhoto(photoIndex + Number(button.dataset.placePhotoStep)));
  }
  placeViewer.addEventListener("keydown", (event) => {
    if (gallery.length < 2 || event.altKey || event.metaKey || event.ctrlKey) return;
    const step = {ArrowLeft:-1, ArrowRight:1}[event.key];
    if (!step) return;
    event.preventDefault();
    showPlacePhoto(photoIndex + step);
  });
  placeFrame.addEventListener("pointerdown", (event) => {
    if (event.isPrimary && event.pointerType === "touch") photoGesture = {id:event.pointerId,x:event.clientX,y:event.clientY};
  });
  placeFrame.addEventListener("pointerup", (event) => {
    if (photoGesture?.id !== event.pointerId) return;
    const dx = event.clientX - photoGesture.x;
    const dy = event.clientY - photoGesture.y;
    if (gallery.length > 1 && Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy) * 1.5) showPlacePhoto(photoIndex + (dx < 0 ? 1 : -1));
    photoGesture = null;
  });
  placeFrame.addEventListener("pointercancel", () => { photoGesture = null; });
  placeViewer.addEventListener("cancel", (event) => {
    event.preventDefault();
    dismissPlace();
  });
  placeViewer.addEventListener("click", (event) => {
    if (event.target !== placeViewer) return;
    const box = placeViewer.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) dismissPlace();
  });
  placeLookup.addEventListener("toggle", syncSequenceNav);
  function applyPlaceDate() {
    const day = placeDay.value;
    lookupDay = day === "all" ? "1" : day;
    const href = routeHash(day === "all" ? "#place-lookup" : `#place-lookup?on=${day}`);
    history.replaceState(history.state, "", href);
    currentLocation = location.hash + ":" + (history.state?.guide?.id || "");
    renderPlaces();
  }
  placeDay.addEventListener("change", applyPlaceDate);
  placeQuery.addEventListener("input", renderPlaces);
  placeQueryClear.addEventListener("click", () => {
    placeQuery.value = "";
    renderPlaces();
    placeQuery.focus({preventScroll: true});
  });
  placeReset.addEventListener("click", () => {
    placeQuery.value = "";
    placeDay.value = "all";
    selectPlaceKind("all");
    applyPlaceDate();
    placeQuery.focus();
  });
  for (const filter of placeFilters) {
    filter.addEventListener("click", () => {
      selectPlaceKind(filter.dataset.placeFilter);
      renderPlaces();
    });
  }
  placeSequence.addEventListener("scroll", syncSequenceNav, {capture:true, passive:true});
  window.addEventListener("resize", syncSequenceNav);
  for (const button of [previousStop, nextStop]) {
    button.addEventListener("click", () => {
      const rail = sequenceByDay.get(lookupDay);
      rail.scrollBy({left:Number(button.dataset.indexStep) * rail.clientWidth * .78});
    });
  }

  document.addEventListener("click", async (event) => {
    const button = event.target.closest("button[data-copy], button[data-meeting]");
    if (!button) return;
    const label = button.querySelector("[data-copy-label]");
    const meeting = button.dataset.meeting && JSON.parse(button.dataset.meeting);
    let message = button.dataset.copy;
    if (meeting) {
      const time = meeting.return && calculatedReturn ? clock(calculatedReturn.ride) : meeting.clock;
      const qualifier = meeting.return && calculatedReturn ? "票面倒推" : "参考";
      message = [`第 ${dayNumber(meeting.day)} 天 · ${meeting.note}`, `${qualifier}时刻 ${time}`,
        meeting.name, meeting.address, meeting.map].join("\n");
    }
    try {
      await navigator.clipboard.writeText(message);
    } catch {
      const selection = document.createElement("textarea");
      selection.className = "sr-only";
      selection.value = message;
      const copyHost = button.closest("dialog[open]") || document.body;
      copyHost.append(selection);
      selection.select();
      let copied = false;
      try { copied = document.execCommand("copy"); } catch {}
      finally { selection.remove(); }
      button.focus({preventScroll:true});
      if (!copied) {
        if (meeting) showMeetingText(button, message);
        else announce("请选择地址文字后复制", button.closest("dialog")?.querySelector("[data-copy-status]"));
        return;
      }
    }
    clearTimeout(copyTimers.get(button));
    button.dataset.copied = "";
    label.textContent = "已复制";
    copyTimers.set(button, setTimeout(() => {
      delete button.dataset.copied;
      label.textContent = meeting ? "复制集合点" : "复制地址";
    }, 2200));
    announce(meeting ? "已复制时刻、地点和地图链接" : "已复制地址", button.closest("dialog")?.querySelector("[data-copy-status]"));
  });

  const items = Array.from(document.querySelectorAll("[data-check]"));
  const checkCount = document.getElementById("check-count");
  const progress = document.getElementById("prep-progress");
  const bookingSteps = Array.from(document.querySelectorAll("[data-booking-step]"));

  const checksKey = () => activePlan === 9 ? storageKey + ".9" : storageKey;
  function records() {
    try {
      const snapshot = JSON.parse(readStorage(checksKey()) || "{}");
      return snapshot && typeof snapshot === "object" && !Array.isArray(snapshot) ? snapshot : {};
    } catch {
      return {};
    }
  }

  function updateChecks() {
    const checked = items.filter(input => input.checked);
    checkCount.textContent = `${checked.length}/${items.length}`;
    progress.value = checked.length;
    for (const step of bookingSteps) {
      const total = Number(step.dataset.taskCount);
      const done = checked.filter(input => input.dataset.taskStep === step.dataset.bookingStep).length;
      const count = step.querySelector(".booking-count");
      count.textContent = `${done}/${total}`;
      count.setAttribute("aria-label", `已完成 ${done} 项，共 ${total} 项`);
      step.toggleAttribute("data-done", done === total);
    }
  }

  function loadChecks() {
    const {checks} = records();
    const checked = new Set(Array.isArray(checks) ? checks : []);
    for (const input of items) input.checked = checked.has(input.dataset.check);
    updateChecks();
  }

  document.querySelector(".checklist").addEventListener("change", ({target}) => {
    if (!target.matches("[data-check]")) return;
    const record = records();
    const checks = new Set(Array.isArray(record.checks) ? record.checks : []);
    if (target.checked) checks.add(target.dataset.check);
    else checks.delete(target.dataset.check);
    writeStorage(checksKey(), JSON.stringify({tripId:data.trip.id,version:1,...record,checks:[...checks]}));
    updateChecks();
  });
  window.addEventListener("storage", (event) => { if (event.key === checksKey()) loadChecks(); });

  const budget = document.querySelector(".budget");
  const budgetShares = Array.from(budget.querySelectorAll("[data-budget-share]"));
  const budgetTotals = new Map(Array.from(budget.querySelectorAll("[data-budget-total]"), row =>
    [row.dataset.budgetTotal, row.querySelector("dd")]
  ));
  const budgetKey = data.trip.id + ".budget-size";
  const format = new Intl.NumberFormat("zh-CN", {maximumFractionDigits:0});
  const yuan = (amount) => "¥" + format.format(amount);
  const yuanRange = (low, high) => yuan(low) + "–" + format.format(high);
  function updateBudget(number) {
    let low = 0;
    let high = 0;
    const groups = new Map(budgetShares.map(share => [share.dataset.budgetShare, 0]));
    const rows = activePlan === 9 ? [...route.budget, data.extra_day.budget] : route.budget;
    for (const row of rows) {
      if (row.status === "pending") continue;
      const amount = row.basis === "per_person" ? number : (row.quantity ?? 1);
      const from = Number(row.amount) * amount;
      const to = Number(row.amount_max ?? row.amount) * amount;
      const cost = document.getElementById(`budget-${route.id}--${row.id}`);
      cost.querySelector("strong").textContent = yuanRange(from, to);
      const key = cost.dataset.budgetGroup;
      groups.set(key, groups.get(key) + to);
      low += from;
      high += to;
    }
    document.getElementById("budget-summary").textContent = yuanRange(low, high);
    document.getElementById("budget-average").textContent = yuanRange(low / number, high / number);
    for (const share of budgetShares) {
      const key = share.dataset.budgetShare;
      share.style.flexGrow = groups.get(key);
      budgetTotals.get(key).textContent = yuan(groups.get(key));
    }
  }
  const savedSize = Number(readStorage(budgetKey));
  if ([5,6].includes(savedSize)) {
    budget.querySelector(`input[value="${savedSize}"]`).checked = true;
    updateBudget(savedSize);
  }
  budget.addEventListener("change", ({target}) => {
    if (target.name !== "budget-people") return;
    updateBudget(Number(target.value));
    writeStorage(budgetKey, target.value);
  });

  const planner = document.getElementById("departure-form");
  const departureControl = planner.elements.namedItem("departure");
  const syncDeparture = setupTimePicker(departureControl);
  const result = document.getElementById("departure-result");
  const limitLabel = document.querySelector("[data-return-limit-label]");
  const limitTime = document.querySelector("[data-return-limit]");
  const ticketNote = document.querySelector(".ticket-note");
  const resultLink = document.getElementById("return-result-link");
  const ticketRows = [...document.querySelectorAll("[data-return-clock]")];
  const ticketSamples = [limitLabel, limitTime, ticketNote, ...ticketRows.flatMap(row => [...row.children])]
    .map(node => [node, [...node.childNodes].map(child => child.cloneNode(true))]);
  const meterNames = ["entry", "ride", "bags"];
  const plannerFields = ["departure", ...meterNames];
  const bufferFields = meterNames.map(name => planner.elements.namedItem(name));
  const bufferError = document.getElementById("departure-buffer-error");
  const plannerKey = () => storageKey + ".departure." + activePlan;
  let calculatedReturn = null;

  function clock(minutes) {
    const offset = Math.floor(minutes / 1440);
    const normalized = (minutes % 1440 + 1440) % 1440;
    const time = [Math.floor(normalized / 60), normalized % 60].map(number => String(number).padStart(2,"0")).join(":");
    if (offset === -1) return `前一日 ${time}`;
    return offset < 0 ? `提前 ${Math.abs(offset)} 天 ${time}` : time;
  }

  function validDeparture(fields) {
    return fields && /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(fields.departure) &&
      meterNames.every(name => /^\d{1,4}$/.test(fields[name]) && Number(fields[name]) < 1440);
  }

  function renderDeparture(fields) {
    if (!fields) {
      calculatedReturn = null;
      for (const [node, children] of ticketSamples) node.replaceChildren(...children.map(child => child.cloneNode(true)));
      result.replaceChildren();
      resultLink.hidden = true;
      return;
    }
    const [hour, minute] = fields.departure.split(":").map(Number);
    const departure = hour * 60 + minute;
    const arrival = departure - Number(fields.entry);
    const ride = arrival - Number(fields.ride);
    const bags = ride - Number(fields.bags);
    calculatedReturn = {departure, arrival, ride, bags};
    limitLabel.textContent = "按票面最晚到 T2 航站楼";
    limitTime.textContent = clock(arrival);
    for (const row of ticketRows) {
      const key = row.dataset.returnClock;
      row.firstElementChild.textContent = {bags:"开始退房取箱", ride:"酒店出发", departure:"票面起飞"}[key];
      row.lastElementChild.textContent = clock(calculatedReturn[key]);
    }
    ticketNote.textContent = "已按本机填写的票面起飞时间倒推。成都落地后的换乘按实际航班和车票核对。";
    const steps = [["开始退房取箱", bags], ["酒店出发", ride], ["最晚到 T2", arrival]];
    result.replaceChildren(...steps.map(([label, minutes]) => {
      const row = document.createElement("span");
      const value = document.createElement("strong");
      value.textContent = clock(minutes);
      row.append(label, value);
      return row;
    }));
    resultLink.hidden = false;
    resultLink.href = routeHash("#return-times-title");
  }

  function restorePlanner() {
    let fields;
    try { fields = JSON.parse(readStorage(plannerKey()) || "null"); } catch { fields = null; }
    if (!validDeparture(fields)) fields = null;
    for (const key of plannerFields) {
      const control = planner.elements.namedItem(key);
      control.value = fields?.[key] ?? control.defaultValue;
    }
    syncDeparture();
    resetBufferError();
    renderDeparture(fields);
  }

  function resetBufferError() {
    bufferError.textContent = "";
    for (const field of bufferFields) field.removeAttribute("aria-invalid");
  }

  planner.addEventListener("invalid", event => {
    const field = event.target;
    if (!bufferFields.includes(field)) return;
    event.preventDefault();
    field.closest(".planner-buffers").open = true;
    bufferError.textContent = "请填 0–1439 分钟的整数。";
    field.setAttribute("aria-invalid", "true");
    if (field === bufferFields.find(input => !input.validity.valid)) field.focus();
  }, true);
  planner.addEventListener("input", ({target}) => {
    if (!bufferFields.includes(target) || !target.validity.valid) return;
    target.removeAttribute("aria-invalid");
    if (bufferFields.every(field => field.validity.valid)) resetBufferError();
  });
  planner.addEventListener("submit", (event) => {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(planner));
    for (const field of bufferFields) fields[field.name] = String(field.valueAsNumber);
    if (!validDeparture(fields)) return;
    writeStorage(plannerKey(), JSON.stringify(fields));
    renderDeparture(fields);
  });
  planner.addEventListener("reset", () => {
    writeStorage(plannerKey(), "");
    syncDeparture(departureControl.defaultValue);
    resetBufferError();
    renderDeparture(null);
  });
  window.addEventListener("storage", (event) => { if (event.key === plannerKey()) restorePlanner(); });

  const shareFallback = document.getElementById("meeting-share");
  function showMeetingText(button, message) {
    if (typeof shareFallback.showModal !== "function") {
      announce("复制未成功，请从地点详情选择地址后复制");
      return;
    }
    const text = shareFallback.querySelector("textarea");
    text.value = message;
    shareFallback.addEventListener("close", () => button.focus({preventScroll:true}), {once:true});
    shareFallback.showModal();
    text.focus();
    text.select();
  }

  let openedForPrint = [];
  window.addEventListener("beforeprint", () => {
    for (const details of document.querySelectorAll(".day-page details:not([open]), .preparation details:not([open]), .meal-plan:not([open]), .dish-details:not([open])")) {
      details.open = true;
      openedForPrint.push(details);
    }
  });
  window.addEventListener("afterprint", () => {
    for (const details of openedForPrint) details.open = false;
    openedForPrint = [];
  });

  navigate();
})();
