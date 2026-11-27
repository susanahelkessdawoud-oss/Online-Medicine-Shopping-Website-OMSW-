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
