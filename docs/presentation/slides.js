"use strict";
const deck = document.querySelector("#deck");
const slides = Array.from(deck.children);
const count = slides.findIndex(s => s.classList.contains("extra"));
const controls = document.querySelector("#controls");
const menu = document.querySelector("#menu");
const motion = document.querySelector("#motion");
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
motion.checked = !reducedMotion.matches;
reducedMotion.addEventListener("change", () => {
  motion.checked = !reducedMotion.matches;
  delete deck.dataset.play;
});
const pad = n => String(n).padStart(2, "0");
const clock = seconds => pad(Math.floor(seconds/60)) + ":" + pad(seconds%60);
const label = i => i < count ? pad(i+1) : String.fromCharCode(65+i-count);
const stages = slides.map(s => s.querySelector("[data-stage]") ? 2 : 1);
const durations = slides.map(s => Number(s.dataset.seconds || 0));
const contents = [];
let current = 0, step = 0, lastMain = 0, lastStep = 0;
let speaker, controlsTimer;
let elapsed = 0, started = null;

function resize() {
  const scale = Math.min(innerWidth/1600, innerHeight/900);
  deck.style.transform = "scale(" + scale + ")";
  deck.style.left = (innerWidth - 1600*scale)/2 + "px";
  deck.style.top = (innerHeight - 900*scale)/2 + "px";
}

slides.forEach((slide, i) => {
  if (i !== 0 && i !== count-1) {
    const page = document.createElement("span");
    page.className = "folio";
    page.textContent = i < count ? label(i) + " / " + count : "答疑 " + label(i);
    slide.append(page);
  }
  slide.setAttribute("aria-label", label(i) + " " + slide.dataset.title);
  const link = document.createElement("button");
  const index = document.createElement("span");
  index.textContent = label(i);
  link.append(index, slide.dataset.title);
  link.onclick = () => {
    menu.close();
    show(i);
  };
  document.querySelector(i < count ? "#main-links" : "#extra-links").append(link);
  contents.push(link);
});

function hasNext() {
  return step + 1 < stages[current] || (current !== count-1 && current !== slides.length-1);
}

function zoom(on) {
  if (on) delete deck.dataset.play;
  const button = controls.querySelector('[data-do="zoom"]');
  button.hidden = !slides[current].matches(".console,.requests,.revision") && !(slides[current].matches(".opening") && step);
  deck.classList.toggle("zoomed",on && !button.hidden);
  button.textContent = deck.classList.contains("zoomed") ? "还原" : "放大";
}

function show(index, frame = 0, advance = false) {
  if (!Number.isInteger(index) || !slides[index]) return;
  current = index;
  step = frame === 1 && stages[current] > 1 ? 1 : 0;
  if (advance && motion.checked) deck.dataset.play = step ? "step" : "enter";
  else delete deck.dataset.play;
  if (current < count) { lastMain = current; lastStep = step; }
  zoom(false);
  slides.forEach((slide,i) => {
    slide.classList.toggle("active",i === current);
    if (i === current) contents[i].setAttribute("aria-current","page");
    else contents[i].removeAttribute("aria-current");
  });
  slides[current].querySelectorAll("[data-stage]").forEach(node => {
    node.classList.toggle("shown", Number(node.dataset.stage) === step);
  });
  controls.querySelector('[data-do="next"]').disabled = !hasNext();
  controls.querySelector('[data-do="back"]').disabled = current === 0;
  const hash = "#" + (current+1) + (step ? ".2" : "");
  if (location.hash !== hash) location.replace(hash);
  updatePresenter();
}

function fromHash() {
  const match = /^#(\d+)(\.2)?$/.exec(location.hash);
  if (slides[current].classList.contains("active") && location.hash === "#" + (current+1) + (step ? ".2" : "")) return;
  if (match && slides[Number(match[1])-1]) show(Number(match[1])-1,match[2] ? 1 : 0);
  else show(0);
}

function action(name) {
  switch (name) {
    case "next":
      if (step+1 < stages[current]) show(current,step+1,true);
      else if (hasNext()) show(current+1,0,true);
      break;
    case "back":
      if (step) show(current,step-1);
      else if (current > 0) show(current-1,stages[current-1]-1);
      break;
    case "first": show(0); break;
    case "last": show(count-1); break;
    case "extra": current < count ? show(count) : show(lastMain,lastStep); break;
    case "zoom": zoom(!deck.classList.contains("zoomed")); break;
    case "menu":
      if (menu.open) menu.close();
      else {
        delete deck.dataset.play;
        menu.showModal();
        contents[current].focus();
      }
      break;
    case "full":
      if (document.fullscreenElement) document.exitFullscreen();
      else if (document.documentElement.requestFullscreen)
        document.documentElement.requestFullscreen().catch(() => alert("浏览器未允许全屏，请用浏览器的全屏功能。"));
      else alert("请用浏览器的全屏功能。");
      break;
    case "speaker": openPresenter(); break;
  }
}

function key(e) {
  if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing || e.target.tagName === "SELECT") return;
  const k = e.key.toLowerCase();
  if (menu.open && k !== "m") return;
  if (k === "escape" && deck.classList.contains("zoomed")) { zoom(false); return; }
  if (["BUTTON","SUMMARY"].includes(e.target.tagName) && (k === " " || k === "enter")) return;
  const name = ({
    arrowright:"next", arrowdown:"next", pagedown:"next", " ":e.shiftKey ? "back" : "next",
    enter:"next", arrowleft:"back", arrowup:"back", pageup:"back", backspace:"back",
    home:"first", end:"last", q:"extra", m:"menu", n:"speaker", f:"full", z:"zoom", "?":"menu"
  })[k];
  if (!name) return;
  e.preventDefault();
  if (!e.repeat) action(name);
}

function bindActions(doc) {
  doc.querySelectorAll("button[data-do]").forEach(button => {
    button.onclick = e => {
      if (e.detail) button.blur();
      action(button.dataset.do);
    };
  });
  doc.addEventListener("keydown",key);
}

function showControls() {
  controls.classList.add("show");
  clearTimeout(controlsTimer);
  controlsTimer = setTimeout(() => controls.classList.remove("show"),2300);
}

// 一次触控板滚动可产生许多带惯性的事件。停顿或明确反向后才允许再翻一步。
let lastWheel = -Infinity, wheelDistance = 0, wheelDirection = 0;
addEventListener("wheel", e => {
  if (menu.open || e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
  const {deltaMode, deltaX, deltaY, timeStamp} = e;
  if (Math.abs(deltaY) <= Math.abs(deltaX)) return;
  e.preventDefault();

  if (timeStamp - lastWheel > 180) {
    wheelDistance = 0;
    wheelDirection = 0;
  }
  lastWheel = timeStamp;
  const direction = Math.sign(deltaY);
  if (wheelDistance * direction < 0) wheelDistance = 0;
  if (wheelDirection === direction) return;
  wheelDistance += deltaY;
  if (deltaMode === WheelEvent.DOM_DELTA_PIXEL && Math.abs(wheelDistance) < 28) return;
  wheelDirection = direction;
  wheelDistance = 0;
  action(direction > 0 ? "next" : "back");
}, {passive:false});

let down;
deck.addEventListener("dragstart",e => e.preventDefault());
deck.addEventListener("pointerdown",e => {
  if (e.isPrimary && e.button === 0) down = e;
  else down = null;
});
deck.addEventListener("pointercancel",() => down = null);
deck.addEventListener("pointerup",e => {
  if (!down || down.pointerId !== e.pointerId) return;
  const dx = e.clientX-down.clientX, dy = e.clientY-down.clientY;
  down = null;
  if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) action(dx < 0 ? "next" : "back");
  else if (Math.hypot(dx,dy) < 10) {
    const box = deck.getBoundingClientRect();
    if (deck.classList.contains("zoomed")) zoom(false);
    else if (e.clientY > box.bottom - Math.min(45,box.height*.12) && e.clientX > innerWidth*.25 && e.clientX < innerWidth*.75) showControls();
    else action(e.clientX < box.left + box.width*.22 ? "back" : "next");
  }
});
addEventListener("pointermove", e => {
  if (e.pointerType === "mouse" && e.clientY >= innerHeight-64) showControls();
});
controls.addEventListener("pointerenter",() => clearTimeout(controlsTimer));
controls.addEventListener("pointerleave",showControls);
menu.addEventListener("click",e => {
  if (e.target === menu) {
    const r = menu.getBoundingClientRect();
    if (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom) menu.close();
  }
});

function updateClock() {
  if (!speaker || speaker.closed) return;
  const time = speaker.document.querySelector("time");
  const seconds = Math.floor((elapsed + (started === null ? 0 : Date.now()-started))/1000);
  time.textContent = clock(seconds);
  time.classList.toggle("over",seconds >= 480);
  speaker.document.getElementById("timer").textContent = started === null ? (elapsed ? "继续计时" : "开始计时") : "暂停计时";
}

function updatePresenter() {
  if (!speaker || speaker.closed) return;
  const doc = speaker.document;
  const slide = slides[current];
  const duration = durations.slice(0,current+1).reduce((sum,d) => sum+d,0);
  const main = current < count;
  const detail = stages[current] > 1 ? "　分步 " + (step+1) + "/" + stages[current] : "";
  doc.getElementById("status").textContent = main ?
    "本页 " + durations[current] + " 秒　计划讲至 " + clock(duration) + " / 08:00" : "答疑备页";
  doc.querySelector("h1").textContent = label(current) + "　" + slide.dataset.title + detail;
  const notes = slide.querySelector("aside").cloneNode(true);
  if (stages[current] > 1) notes.querySelectorAll("p")[step].className = "current";
  const reference = notes.querySelector("small");
  if (reference) {
    const panel = doc.createElement("details");
    const summary = doc.createElement("summary");
    summary.textContent = "资料与演示提示";
    panel.append(summary, reference);
    notes.append(panel);
  }
  doc.querySelector("article").replaceChildren(...notes.childNodes);
  doc.getElementById("next").textContent = step+1 < stages[current] ?
    "下一步　" + slide.dataset.next :
    hasNext() ? "下一页　" + slides[current+1].dataset.title :
    main ? "主讲结束。按 Q 打开答疑备页，或直接选页。" : "答疑结束。按 Q 返回主讲。";
  doc.querySelector("select").value = String(current);
  doc.querySelector('[data-do="back"]').disabled = current === 0;
  doc.querySelector('[data-do="next"]').disabled = !hasNext();
  doc.defaultView.scrollTo(0,0);
  updateClock();
}

function openPresenter() {
  if (speaker && !speaker.closed) { speaker.focus(); return; }
  speaker = window.open("","_blank","popup,width=850,height=780");
  if (!speaker) { alert("请允许此文件打开演讲者窗口，然后重新按 N。"); return; }
  const doc = speaker.document;
  doc.documentElement.lang = "zh-CN";
  doc.body.append(document.querySelector("#presenter").content.cloneNode(true));
  doc.title = "AgentOS 演讲者视图";
  const select = doc.querySelector("select");
  slides.forEach((s,i) => select.add(new Option(label(i) + "　" + s.dataset.title,i)));
  select.onchange = () => { show(Number(select.value)); select.blur(); };
  doc.getElementById("timer").onclick = e => {
    if (started === null) started = Date.now();
    else { elapsed += Date.now()-started; started = null; }
    e.target.blur();
    updateClock();
  };
  doc.getElementById("reset").onclick = e => {
    elapsed = 0; started = null; e.target.blur(); updateClock();
  };
  bindActions(doc);
  updatePresenter();
}

bindActions(document);
resize();
fromHash();
addEventListener("resize",resize);
addEventListener("hashchange",fromHash);
addEventListener("pagehide",() => { if (speaker && !speaker.closed) speaker.close(); });
setInterval(updateClock,500);
