(urls) => {
  const blocked = new Set(urls);
  const LABEL = /^\W*(ads?|adverts?|advertisements?|advertising|advertise with us|sponsored|sponsored (ad|content|link|links|post)|promoted|promotion|paid (ad|content|post)|ad ?choices|remove ads|report (this )?ad|why this ad|continue reading below|scroll to continue|article continues below( this ad)?|advertisement\W+(scroll to continue|article continues below( this ad)?|continue reading below))\W*$/i;
  const PART_OF_PAGE = /^(HTML|BODY|MAIN|ARTICLE|HEADER|NAV|FOOTER|FORM|TABLE|THEAD|TBODY|TR|TD|TH|UL|OL|DL|DIALOG|FIELDSET)$/;
  const CONTENT = "img,video,audio,canvas,svg,iframe,object,embed,input,button,select,textarea";
  const LEVELS = 6;
  // Places that a script fills with an ad. When the script is blocked they stay empty.
  const SLOTS = 'ins.adsbygoogle,[id^="div-gpt-ad"],[id^="google_ads_"],[data-ad-slot],[data-ad-client],[data-google-query-id],amp-ad';

  const size = (el) => el.getBoundingClientRect();
  const shown = (el) => {
    const box = size(el);
    return box.width > 3 && box.height > 3 && getComputedStyle(el).visibility !== "hidden";
  };
  const hide = (el) => el.style.setProperty("display", "none", "important");

  // True when nothing but the ad, or a word like "Advertisement", was in it.
  const isLeftover = (box) => {
    if (PART_OF_PAGE.test(box.tagName) || box.shadowRoot || box.isContentEditable) return false;
    if (size(box).height > window.innerHeight * 0.8) return false;
    const text = (box.innerText || "").trim();
    if (text && !LABEL.test(text)) return false;
    if (getComputedStyle(box).backgroundImage !== "none") return false;
    for (const el of box.querySelectorAll(CONTENT)) if (shown(el)) return false;
    return true;
  };

  // If the page later puts something real in the box, the box comes back.
  const close = (box) => {
    const before = box.style.getPropertyValue("display");
    const priority = box.style.getPropertyPriority("display");
    hide(box);
    let waiting = false;
    const observer = new MutationObserver(() => {
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(() => {
        waiting = false;
        box.style.setProperty("display", before, priority);
        if (isLeftover(box)) hide(box);
        else observer.disconnect();
      });
    });
    observer.observe(box, { childList: true, subtree: true, characterData: true });
  };

  const isPixel = (el) => [el.getAttribute("width"), el.getAttribute("height")].some((side) => side !== null && parseFloat(side) <= 3);

  const closeAround = (start) => {
    let box = start;
    for (let level = 0; box && level < LEVELS; level += 1, box = box.parentElement) {
      if (!isLeftover(box)) break;
      if (size(box).height >= 8) close(box);
    }
  };

  const tidy = () => {
    for (const el of document.querySelectorAll("iframe,img,embed,object")) {
      if (!blocked.has(el.currentSrc || el.src || el.data)) continue;
      const pixel = isPixel(el);
      hide(el);
      if (!pixel) closeAround(el.parentElement);
    }
    // Where a filter list hid the place itself, the box around it can still be there.
    for (const el of document.querySelectorAll(SLOTS)) {
      if (el.tagName !== "SCRIPT") closeAround(getComputedStyle(el).display === "none" ? el.parentElement : el);
    }
  };

  if (document.readyState === "complete") tidy();
  else window.addEventListener("load", tidy, { once: true });
}
