// Also loaded from the shared quiz runtime for legacy static drills.
(() => {
  if (!location.pathname.startsWith("/education/")) return;
  if (!document.querySelector('link[rel="manifest"]')) {
    const link = document.createElement("link");
    link.rel = "manifest";
    link.href = "/education/quiz.webmanifest";
    document.head.append(link);
  }
  if (window.isSecureContext && "serviceWorker" in navigator) {
    navigator.serviceWorker.register("/education/quiz-sw.js", {
      scope: "/education/",
      updateViaCache: "none"
    }).catch(() => {
      // Offline support is optional. The regular quiz remains usable.
    });
  }
})();
