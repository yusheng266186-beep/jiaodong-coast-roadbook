function setupFieldPopup(control, minimumWidth, prepare) {
  const trigger = control.parentElement.querySelector(".field-trigger");
  const panel = document.getElementById(trigger.getAttribute("popovertarget"));
  if (typeof panel.showPopover !== "function") return null;
  const viewport = window.visualViewport;
  const value = trigger.querySelector("span");
  const isOpen = () => panel.matches(":popover-open");
  const pixel = number => number + "px";

  function fitPopup() {
    const bounds = trigger.getBoundingClientRect();
    if (!bounds.width) {
      if (isOpen()) panel.hidePopover();
      return;
    }
    const edge = 10;
    const gap = 7;
    const left = (viewport?.offsetLeft ?? 0) + edge;
    const top = (viewport?.offsetTop ?? 0) + edge;
    const right = left + (viewport?.width ?? innerWidth) - edge * 2;
    const bottom = top + (viewport?.height ?? innerHeight) - edge * 2;
    const width = Math.min(right - left, Math.max(bounds.width, minimumWidth));
    const above = Math.max(0, Math.min(bounds.top - gap, bottom) - top);
    const below = Math.max(0, bottom - Math.max(bounds.bottom + gap, top));
    const needed = Math.min(panel.scrollHeight || 260, 328);
    const useTop = below < needed && above > below;
    const useViewport = Math.max(above, below) < 110;
    panel.style.setProperty("--popup-width", pixel(width));
    panel.style.setProperty("--popup-left", pixel(Math.min(Math.max(bounds.left, left), right - width)));
    panel.style.setProperty("--popup-room", pixel(useViewport ? bottom - top : useTop ? above : below));
    panel.style.setProperty("--popup-top", useViewport ? pixel(top) : useTop ? "auto" : pixel(Math.max(bounds.bottom + gap, top)));
    panel.style.setProperty("--popup-bottom", !useViewport && useTop ? pixel(innerHeight - Math.min(bounds.top - gap, bottom)) : "auto");
  }

  panel.addEventListener("beforetoggle", ({newState}) => {
    const opening = newState === "open";
    trigger.setAttribute("aria-expanded", String(opening));
    if (opening) {
      prepare(panel);
      fitPopup();
    }
  });
  panel.addEventListener("toggle", () => {
    if (isOpen()) fitPopup();
  });
  const repositionIfOpen = () => { if (isOpen()) fitPopup(); };
  window.addEventListener("scroll", repositionIfOpen, {passive: true});
  window.addEventListener("resize", repositionIfOpen);
  viewport?.addEventListener("resize", repositionIfOpen);
  viewport?.addEventListener("scroll", repositionIfOpen);
  control.labels[0].htmlFor = trigger.id;
  control.hidden = true;
  trigger.hidden = false;
  panel.hidden = false;
  return {
    panel,
    setValue: text => { value.textContent = text; },
    close: () => {
      panel.hidePopover();
      trigger.focus({preventScroll: true});
    },
  };
}

function setupDayPicker(select) {
  const popup = setupFieldPopup(select, 218, panel => {
    panel.replaceChildren(...[...select.options].filter(option => !option.hidden && !option.disabled).map(option => {
      const button = document.createElement("button");
      button.type = "button";
      button.value = option.value;
      button.textContent = option.textContent;
      button.setAttribute("aria-pressed", String(option.selected));
      return button;
    }));
  });
  if (!popup) return () => {};
  const {panel} = popup;
  const sync = () => popup.setValue(select.selectedOptions[0]?.textContent ?? "");
  panel.addEventListener("toggle", ({newState}) => {
    if (newState !== "open") return;
    const choice = panel.querySelector('[aria-pressed="true"]');
    choice?.focus({preventScroll: true});
    panel.scrollTop = choice ? choice.offsetTop - (panel.clientHeight - choice.offsetHeight) / 2 : 0;
  });
  panel.addEventListener("click", ({target}) => {
    const choice = target.closest("button");
    if (!choice) return;
    select.value = choice.value;
    select.dispatchEvent(new Event("change", {bubbles: true}));
    popup.close();
  });
  panel.addEventListener("keydown", event => {
    const buttons = [...panel.children];
    const index = buttons.indexOf(event.target);
    const next = {ArrowUp: index - 1, ArrowDown: index + 1, Home: 0, End: buttons.length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    buttons[Math.max(0, Math.min(next, buttons.length - 1))].focus();
  });
  sync();
  return sync;
}

function setupTimePicker(control) {
  const popup = setupFieldPopup(control, 304, panel => {
    const time = (control.value || control.defaultValue).split(":");
    for (const [index, input] of [...panel.querySelectorAll("input")].entries()) {
      input.value = time[index];
      input.removeAttribute("aria-invalid");
    }
    panel.querySelector("output").textContent = "";
    panel.scrollTop = 0;
  });
  if (!popup) return () => {};
  const {panel} = popup;
  const inputs = [...panel.querySelectorAll("input")];
  const error = panel.querySelector("output");
  const twoDigits = value => String(value).padStart(2, "0");
  const sync = (value = control.value) => popup.setValue(value || control.defaultValue);
  control.addEventListener("change", () => sync());
  panel.addEventListener("click", ({target}) => {
    const button = target.closest("[data-clock-adjust]");
    if (!button) return;
    const input = document.getElementById(button.getAttribute("aria-controls"));
    const period = Number(input.max) + 1;
    const current = input.validity.valid ? input.valueAsNumber : 0;
    input.value = twoDigits((current + Number(button.dataset.clockAdjust) + period) % period);
    input.dispatchEvent(new Event("input", {bubbles: true}));
  });
  panel.addEventListener("input", () => {
    for (const input of inputs) if (input.validity.valid) input.removeAttribute("aria-invalid");
    if (inputs.every(input => input.validity.valid)) error.textContent = "";
  });
  panel.addEventListener("submit", event => {
    event.preventDefault();
    const invalid = inputs.filter(input => !input.validity.valid);
    if (invalid.length) {
      error.textContent = "小时填 0–23，分钟填 0–59。";
      for (const input of invalid) input.setAttribute("aria-invalid", "true");
      invalid[0].focus();
      return;
    }
    control.value = inputs.map(input => twoDigits(input.valueAsNumber)).join(":");
    control.dispatchEvent(new Event("input", {bubbles: true}));
    control.dispatchEvent(new Event("change", {bubbles: true}));
    popup.close();
  });
  sync();
  return sync;
}
