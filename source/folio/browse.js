function setupSightBrowsers(root) {
  const quiet = () => root.dataset.motion === "reduced" || matchMedia("(prefers-reduced-motion: reduce)").matches;
  for (const browser of document.querySelectorAll("[data-sight-browser]")) {
    const track = browser.querySelector(".sight-grid");
    const cards = [...track.children];
    const [previous, next] = browser.querySelectorAll("[data-folio-step]");
    const controls = previous.parentElement;
    const position = browser.querySelector("[data-folio-position]");
    let frame;
    let requested;

    const travel = () => Math.max(0, track.scrollWidth - track.clientWidth);
    const offsetOf = card => card.offsetLeft - cards[0].offsetLeft;
    function readingIndex(edge) {
      if (edge < 2 || track.scrollLeft < 1) return 0;
      if (track.scrollLeft >= edge - 1) return cards.length - 1;
      return cards.reduce((nearest, card, index) =>
        Math.abs(offsetOf(card) - track.scrollLeft) < Math.abs(offsetOf(cards[nearest]) - track.scrollLeft) ? index : nearest, 0);
    }

    function sync() {
      frame = null;
      const edge = travel();
      const index = readingIndex(edge);
      if (requested === index) requested = null;
      previous.disabled = track.scrollLeft < 1;
      next.disabled = edge < 2 || track.scrollLeft >= edge - 1;
      controls.hidden = edge < 2;
      track.tabIndex = edge > 1 ? 0 : -1;
      const label = (index + 1) + " / " + cards.length;
      if (position.textContent !== label) position.textContent = label;
    }

    function update() {
      if (!frame) frame = requestAnimationFrame(sync);
    }

    function move(index) {
      requested = Math.max(0, Math.min(cards.length - 1, index));
      track.scrollTo({left:Math.min(travel(), offsetOf(cards[requested])), behavior:quiet() ? "instant" : "smooth"});
      update();
    }

    const step = amount => move((requested ?? readingIndex(travel())) + amount);
    previous.addEventListener("click", () => step(-1));
    next.addEventListener("click", () => step(1));
    track.addEventListener("scroll", update, {passive:true});
    track.addEventListener("pointerdown", () => { requested = null; }, {passive:true});
    track.addEventListener("wheel", () => { requested = null; }, {passive:true});
    track.addEventListener("scrollend", () => { requested = null; }, {passive:true});
    track.addEventListener("keydown", event => {
      if (event.target !== track || event.ctrlKey || event.metaKey || event.altKey) return;
      const keys = {ArrowLeft:() => step(-1), ArrowRight:() => step(1), Home:() => move(0), End:() => move(cards.length - 1)};
      if (!Object.hasOwn(keys, event.key)) return;
      event.preventDefault();
      keys[event.key]();
    });
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(() => { requested = null; update(); }).observe(track);
    sync();
  }
}

function setupFoodMenus({storageKey, readStorage, writeStorage}) {
  const activeMenus = new Map();
  const key = storageKey + ".wanted-dishes";
  function readChoices() {
    try {
      const saved = JSON.parse(readStorage(key) || "[]");
      return new Set(Array.isArray(saved) ? saved.filter(item => typeof item === "string") : []);
    } catch {
      return new Set();
    }
  }
  let wanted = readChoices();

  for (const book of document.querySelectorAll("[data-menu-book]")) {
    const stage = book.querySelector(".food-city-grid");
    const choices = book.querySelector(".menu-choices");
    const tabs = [...book.querySelectorAll("[data-menu-choice]")];
    const pages = new Map([...stage.children].map(page => [page.dataset.menuPage, page]));
    const filters = [...book.querySelectorAll("[data-menu-filter]")];
    const filterButton = name => filters.find(button => button.dataset.menuFilter === name);
    const count = book.querySelector("[data-menu-count]");
    const empty = book.querySelector("[data-menu-empty]");
    const position = book.querySelector("[data-folio-position]");
    const [previous, next] = book.querySelectorAll("[data-folio-step]");
    const saveButtons = [...pages].map(([id, page]) => [id, page.querySelector("[data-menu-save]")]);
    let filter = "all";
    let active;
    let visible = [];
    let swipe;

    function matches(tab) {
      if (filter === "all") return true;
      if (filter === "wanted") return wanted.has(tab.dataset.menuChoice);
      return tab.dataset.mealPeriod === filter;
    }

    function show(id = active) {
      const previousId = active;
      visible = tabs.filter(matches);
      active = visible.find(tab => tab.dataset.menuChoice === id)?.dataset.menuChoice || visible[0]?.dataset.menuChoice;
      const current = visible.findIndex(tab => tab.dataset.menuChoice === active);
      for (const [name, page] of pages) {
        page.toggleAttribute("data-menu-current", name === active);
        page.toggleAttribute("data-menu-eligible", visible.some(tab => tab.dataset.menuChoice === name));
      }
      const page = pages.get(active);
      if (page && active !== previousId) page.querySelector(".dish-details").open = true;
      for (const tab of tabs) {
        tab.parentElement.hidden = !matches(tab);
        tab.setAttribute("aria-pressed", String(tab.dataset.menuChoice === active));
      }
      for (const button of filters) button.setAttribute("aria-pressed", String(button.dataset.menuFilter === filter));
      for (const [name, button] of saveButtons) button.setAttribute("aria-pressed", String(wanted.has(name)));
      count.textContent = tabs.filter(tab => wanted.has(tab.dataset.menuChoice)).length;
      position.textContent = visible.length ? (current + 1) + " / " + visible.length : "0 道";
      previous.disabled = current <= 0;
      next.disabled = current < 0 || current + 1 >= visible.length;
      empty.hidden = visible.length > 0;
      choices.hidden = !visible.length;
      stage.hidden = !visible.length;
      const tab = visible[current];
      if (tab && choices.scrollWidth > choices.clientWidth) {
        const bounds = choices.getBoundingClientRect();
        const item = tab.getBoundingClientRect();
        const delta = item.left < bounds.left ? item.left - bounds.left : Math.max(0, item.right - bounds.right);
        if (delta) choices.scrollBy({left:delta, behavior:"instant"});
      }
    }

    function filterMenu(name) {
      filter = name;
      show();
    }

    function step(amount) {
      const nextTab = visible[visible.findIndex(tab => tab.dataset.menuChoice === active) + amount];
      if (nextTab) show(nextTab.dataset.menuChoice);
    }

    for (const button of filters) button.addEventListener("click", () => filterMenu(button.dataset.menuFilter));
    for (const tab of tabs) tab.addEventListener("click", () => show(tab.dataset.menuChoice));
    previous.addEventListener("click", () => step(-1));
    next.addEventListener("click", () => step(1));
    empty.querySelector("[data-menu-show-all]").addEventListener("click", () => {
      filterMenu("all");
      filterButton("all").focus({preventScroll:true});
    });
    stage.tabIndex = 0;
    stage.addEventListener("keydown", event => {
      const direction = {ArrowLeft:-1, ArrowRight:1}[event.key];
      if (event.target !== stage || !direction || event.ctrlKey || event.metaKey || event.altKey) return;
      event.preventDefault();
      step(direction);
    });
    stage.addEventListener("pointerdown", event => {
      if (event.pointerType === "touch" && event.isPrimary && event.target.closest(".art-image") &&
          !event.target.closest("button")) swipe = {id:event.pointerId, x:event.clientX, y:event.clientY};
    });
    stage.addEventListener("pointerup", event => {
      if (swipe?.id !== event.pointerId) return;
      const x = event.clientX - swipe.x;
      const y = event.clientY - swipe.y;
      swipe = null;
      if (Math.abs(x) > 42 && Math.abs(x) > Math.abs(y) * 1.5) step(x < 0 ? 1 : -1);
    });
    stage.addEventListener("pointercancel", () => { swipe = null; });
    for (const [id, button] of saveButtons) {
      button.addEventListener("click", () => {
        if (wanted.has(id)) wanted.delete(id);
        else wanted.add(id);
        writeStorage(key, JSON.stringify([...wanted]));
        show();
        if (id !== active) filterButton("wanted").focus({preventScroll:true});
      });
    }
    activeMenus.set(book, {
      refresh:show,
      reveal(id) {
        const tab = tabs.find(button => button.dataset.menuChoice === id);
        if (!tab) return;
        if (!matches(tab)) filter = "all";
        show(id);
      }
    });
    book.setAttribute("data-menu-ready", "");
    show();
  }

  window.addEventListener("storage", event => {
    if (event.key !== key) return;
    wanted = readChoices();
    for (const menu of activeMenus.values()) menu.refresh();
  });
  return target => {
    const page = target?.closest("[data-menu-page]");
    if (page) activeMenus.get(page.closest("[data-menu-book]"))?.reveal(page.dataset.menuPage);
  };
}
