// Upload / replace: submit the form as soon as a file is chosen or dropped in
document.querySelectorAll("form.autosubmit").forEach(form => {
  const input = form.querySelector("input[type=file]");
  input.addEventListener("change", () => {
    if (!input.files.length) return;
    form.querySelector(".drop-text").textContent = "Uploading: " + input.files[0].name + " …";
    form.submit();
  });
});

const drop = document.querySelector(".drop");
["dragenter", "dragover"].forEach(e => drop.addEventListener(e, () => drop.classList.add("over")));
["dragleave", "drop"].forEach(e => drop.addEventListener(e, () => drop.classList.remove("over")));

document.querySelectorAll("form.delete").forEach(form => form.addEventListener("submit", e => {
  if (!confirm(`Really delete "${form.dataset.title}"?\nThe iframe in BookStack will no longer show anything afterwards.`))
    e.preventDefault();
}));

document.querySelectorAll("button.copy").forEach(btn => btn.addEventListener("click", async () => {
  const ta = btn.previousElementSibling;
  try { await navigator.clipboard.writeText(ta.value); }
  catch { ta.select(); document.execCommand("copy"); }  // without HTTPS there is no clipboard API
  btn.textContent = "Copied ✔";
  setTimeout(() => btn.textContent = "Copy iframe code", 2000);
}));
