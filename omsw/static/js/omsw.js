// Confirmation for destructive actions (NFR-022, NFR-007). Forms carry data-confirm="question".
// The server never relies on this: every destructive endpoint is POST-only and CSRF-protected.
document.addEventListener("submit", function (event) {
  var form = event.target;
  var question = form.getAttribute("data-confirm");
  if (question && !window.confirm(question)) {
    event.preventDefault();
  }
});

// Print buttons (invoice). Inline handlers are not allowed by the Content-Security-Policy.
document.addEventListener("click", function (event) {
  if (event.target.closest("[data-print]")) {
    window.print();
  }
});

// Loading state for every POST form: after a submit that was not cancelled, the form is marked aria-busy and its
// submit buttons are disabled, so a double click sends one request. data-busy="Label…" also replaces the button text.
// The buttons are disabled in a timeout so the clicked button's name/value is still sent. The server is safe either
// way (for example a second checkout finds an empty cart).
document.addEventListener("submit", function (event) {
  var form = event.target;
  if (event.defaultPrevented || (form.getAttribute("method") || "").toLowerCase() !== "post") { return; }
  var busy = form.getAttribute("data-busy");
  setTimeout(function () {
    form.setAttribute("aria-busy", "true");
    form.querySelectorAll('[type="submit"]').forEach(function (button) {
      button.disabled = true;
      if (busy && button === (event.submitter || button)) { button.textContent = busy; }
    });
  }, 0);
});

// A page restored from the back/forward cache must not keep its buttons disabled.
window.addEventListener("pageshow", function (event) {
  if (!event.persisted) { return; }
  document.querySelectorAll('form[aria-busy="true"]').forEach(function (form) {
    form.removeAttribute("aria-busy");
    form.querySelectorAll('[type="submit"]').forEach(function (button) { button.disabled = false; });
  });
});

// Quantity stepper: number inputs marked data-stepper get − and + buttons. Without JavaScript the plain number input
// still works; the server validates every quantity either way.
document.querySelectorAll("input[type=number][data-stepper]").forEach(function (input) {
  var wrap = document.createElement("div");
  wrap.className = "qty-stepper";
  input.parentNode.insertBefore(wrap, input);
  function button(label, delta, path) {
    var b = document.createElement("button");
    b.type = "button";
    b.setAttribute("aria-label", label);
    b.innerHTML = '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="' + path + '"/></svg>';
    b.addEventListener("click", function () {
      var min = Number(input.min || 1), max = Number(input.max || 999), value = Number(input.value || min) + delta;
      input.value = Math.min(max, Math.max(min, value));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    });
    return b;
  }
  wrap.appendChild(button("Remove one", -1, "M5 12h14"));
  wrap.appendChild(input);
  wrap.appendChild(button("Add one", 1, "M12 5v14M5 12h14"));
});
