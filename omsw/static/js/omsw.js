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

// In-flight guard: forms marked data-busy="Label…" disable their submit button after a confirmed submit,
// so a double click sends one request. The server is safe either way (the second checkout finds an empty cart).
document.addEventListener("submit", function (event) {
  var form = event.target;
  var busy = form.getAttribute("data-busy");
  if (!busy || event.defaultPrevented) { return; }
  var button = form.querySelector('[type="submit"]');
  if (button) {
    setTimeout(function () { button.disabled = true; button.textContent = busy; }, 0);
  }
});
