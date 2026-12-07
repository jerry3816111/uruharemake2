"use strict";

(() => {
  const buttons = [...document.querySelectorAll("[data-chapter]")];
  const chapters = buttons.map((button) => button.dataset.chapter);
  const play = document.getElementById("play");
  const next = document.getElementById("next");
  const interval = [14000, 15000, 12500, 16500, 18000, 19000];
  const params = new URLSearchParams(window.location.search);
  const capture = params.get("capture") === "1";
  document.body.classList.toggle("capture", capture);

  let index = 0;
  let timer;
  let playing = false;

  function stop() {
    window.clearTimeout(timer);
    playing = false;
    play.setAttribute("aria-pressed", "false");
    play.textContent = "自動播放";
  }

  function schedule() {
    clearTimeout(timer);
    if (!playing) return;
    timer = window.setTimeout(() => {
      if (index + 1 === chapters.length) stop();
      else show(index + 1);
    }, interval[index]);
  }

  function show(value, store = true) {
    const position = typeof value === "string" ? chapters.indexOf(value) : value;
    if (!Number.isInteger(position) || position < 0 || position >= chapters.length) return false;
    index = position;
    const active = chapters[index];
    for (const button of buttons) {
      const selected = button.dataset.chapter === active;
      if (selected) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
      document.getElementById(button.dataset.chapter).hidden = !selected;
    }
    next.textContent = index === chapters.length - 1 ? "回到開頭" : "下一章";
    next.setAttribute("aria-label", next.textContent);
    document.body.dataset.chapter = active;
    if (store && !capture && location.protocol !== "file:") {
      const url = new URL(window.location.href);
      url.searchParams.set("chapter", active);
      window.history.replaceState(null, "", url);
    }
    schedule();
    return true;
  }

  for (const button of buttons) button.addEventListener("click", () => {
    stop();
    show(button.dataset.chapter);
  });
  next.addEventListener("click", () => {
    stop();
    show((index + 1) % chapters.length);
  });
  play.addEventListener("click", () => {
    if (playing) {
      stop();
      return;
    }
    playing = true;
    play.setAttribute("aria-pressed", "true");
    play.textContent = "暫停播放";
    if (index === chapters.length - 1) show(0);
    else schedule();
  });
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey ||
        /^(?:INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName) ||
        event.target?.isContentEditable) return;
    const directions = {
      ArrowLeft: Math.max(index - 1, 0),
      ArrowRight: Math.min(index + 1, chapters.length - 1),
      Home: 0,
      End: chapters.length - 1,
    };
    if (!Object.hasOwn(directions, event.key)) return;
    event.preventDefault();
    stop();
    show(directions[event.key]);
  });

  // The exporter changes the active chapter without driving user controls.
  window.uruhaDemo = Object.freeze({
    setChapter(id) {
      stop();
      return show(id, false);
    },
    get chapter() { return chapters[index]; },
    chapters: Object.freeze([...chapters]),
  });
  if (!show(params.get("chapter"), false)) show(0, false);
})();
