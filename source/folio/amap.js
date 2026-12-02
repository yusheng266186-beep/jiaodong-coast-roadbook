(() => {
  const dialog = document.getElementById("amap-viewer");
  if (typeof dialog.showModal !== "function") return;

  const app = document.getElementById("amap-open");
  const web = document.getElementById("amap-web");
  const copy = document.getElementById("amap-copy");
  const destination = document.getElementById("amap-destination");
  const address = document.getElementById("amap-address");
  const browserNote = document.getElementById("amap-browser-note");
  const copyField = document.getElementById("amap-link");
  const status = document.getElementById("amap-status");
  const ua = navigator.userAgent;
  const android = /Android/i.test(ua);
  const ios = /iPhone|iPad|iPod/i.test(ua) || (/Macintosh/i.test(ua) && navigator.maxTouchPoints > 1);
  const mobile = ios || android || /Mobile|HarmonyOS/i.test(ua);
  const inWechat = mobile && /MicroMessenger/i.test(ua);
  const handoffParam = "amap";
  const published = "https://yusheng266186-beep.github.io/jiaodong-coast-roadbook/";
  let selected;
  let opener;
  let copyUrl;

  for (const link of document.querySelectorAll("a[data-amap]")) link.setAttribute("aria-haspopup", "dialog");

  function appDestination(url, webUrl) {
    if (url.pathname !== "/search" || (!ios && !android)) return url.href;
    const keyword = url.searchParams.get("keyword");
    if (!keyword) return url.href;
    const city = url.searchParams.get("city");
    const term = city && !/^\d+$/.test(city) && !keyword.includes(city) ? city + " " + keyword : keyword;
    const query = "sourceApplication=jiaodong-roadbook&" + (ios ? "name=" : "keywords=") + encodeURIComponent(term) + "&dev=0";
    if (ios) return "iosamap://poi?" + query;
    if (/Chrome|EdgA|SamsungBrowser/i.test(ua)) {
      return "intent://poi?" + query + "#Intent;scheme=androidamap;package=com.autonavi.minimap;S.browser_fallback_url=" +
        encodeURIComponent(webUrl) + ";end";
    }
    return "androidamap://poi?" + query;
  }

  function handoffUrl(key) {
    const url = new URL(location.protocol === "file:" ? published : location.href);
    url.search = location.search;
    url.hash = location.hash;
    url.searchParams.set(handoffParam, key);
    return url;
  }

  function show(link, originatingLink) {
    const url = new URL(link.href);
    if (url.origin !== "https://uri.amap.com") return false;
    const webUrl = new URL(url);
    webUrl.searchParams.set("callnative", "0");
    selected = link.dataset.amap;
    opener = originatingLink;
    destination.textContent = link.dataset.amapName;
    address.textContent = link.dataset.amapAddress;
    address.hidden = !link.dataset.amapAddress;
    browserNote.hidden = !inWechat;

    web.href = webUrl.href;
    web.target = inWechat ? "_self" : "_blank";
    app.hidden = !mobile || inWechat;
    if (!app.hidden) {
      app.href = appDestination(url, webUrl.href);
      app.target = app.protocol === "https:" ? "_blank" : "_self";
    }
    const handoff = handoffUrl(selected);
    if (inWechat && handoff.origin === location.origin) history.replaceState(history.state, "", handoff);
    copyUrl = inWechat ? handoff.href : url.href;
    copy.textContent = inWechat ? "复制浏览器链接" : "复制地图链接";
    copyField.hidden = true;
    status.textContent = "";

    dialog.showModal();
    const firstAction = app.hidden ? inWechat ? copy : web : app;
    firstAction.focus({preventScroll: true});
    return true;
  }

  document.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest("a[data-amap]");
    if (link && show(link, link)) event.preventDefault();
  });

  copy.addEventListener("click", async () => {
    const value = copyUrl;
    try {
      await navigator.clipboard.writeText(value);
      if (dialog.open && value === copyUrl) status.textContent = "链接已复制";
    } catch {
      if (!dialog.open || value !== copyUrl) return;
      copyField.value = value;
      copyField.hidden = false;
      copyField.focus();
      copyField.select();
      status.textContent = "可长按链接复制";
    }
  });

  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
  dialog.addEventListener("keydown", event => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    dialog.close();
  });
  dialog.addEventListener("cancel", event => {
    event.preventDefault();
    dialog.close();
  });
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    const url = new URL(location.href);
    if (url.searchParams.get(handoffParam) === selected && location.protocol !== "file:") {
      url.searchParams.delete(handoffParam);
      history.replaceState(history.state, "", url);
    }
    opener?.focus({preventScroll: true});
  });

  const pending = new URL(location.href).searchParams.get(handoffParam);
  if (pending && /^[a-z0-9-]{1,100}$/.test(pending)) {
    const matches = [...document.querySelectorAll(`a[data-amap="${pending}"]`)];
    if (matches.length) requestAnimationFrame(() => {
      const visible = matches.find(link => link.getClientRects().length);
      show(visible || matches[0], visible);
    });
  }
})();
