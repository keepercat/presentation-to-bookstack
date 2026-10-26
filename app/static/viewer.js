const stage = document.getElementById("stage");
const img = document.getElementById("slide");
const total = +stage.dataset.slides;
const url = n => `/v/${stage.dataset.id}/slide/${n}.webp?v=${stage.dataset.version}`;
let cur = 1;

function show(n) {
  cur = Math.min(Math.max(n, 1), total);
  img.src = url(cur);
  document.getElementById("counter").textContent = `${cur} / ${total}`;
  document.getElementById("prev").disabled = cur === 1;
  document.getElementById("next").disabled = cur === total;
  [cur - 1, cur + 1].forEach(k => { if (k >= 1 && k <= total) new Image().src = url(k); });  // preload the neighbours
}

document.getElementById("prev").onclick = () => show(cur - 1);
document.getElementById("next").onclick = () => show(cur + 1);
img.onclick = e => show(e.offsetX < img.clientWidth / 2 ? cur - 1 : cur + 1);

document.addEventListener("keydown", e => {
  if (["ArrowRight", "PageDown", " "].includes(e.key)) show(cur + 1);
  else if (["ArrowLeft", "PageUp"].includes(e.key)) show(cur - 1);
  else if (e.key === "Home") show(1);
  else if (e.key === "End") show(total);
  else return;
  e.preventDefault();
});

let x0 = null;
stage.addEventListener("touchstart", e => { x0 = e.touches[0].clientX; }, { passive: true });
stage.addEventListener("touchend", e => {
  if (x0 === null) return;
  const dx = e.changedTouches[0].clientX - x0;
  x0 = null;
  if (Math.abs(dx) > 40) show(dx < 0 ? cur + 1 : cur - 1);
});

// no easy download: block the context menu and dragging of images
document.addEventListener("contextmenu", e => e.preventDefault());
document.addEventListener("dragstart", e => e.preventDefault());

const fsBtn = document.getElementById("fs");
const fsEl = document.documentElement;
const fsReq = fsEl.requestFullscreen || fsEl.webkitRequestFullscreen;
if (!fsReq) fsBtn.hidden = true;  // e.g. iPhone Safari cannot show an element fullscreen
fsBtn.onclick = () => {
  if (document.fullscreenElement || document.webkitFullscreenElement)
    (document.exitFullscreen || document.webkitExitFullscreen).call(document);
  else fsReq.call(fsEl);
};

show(1);
