// Messagerie : le fil s'ouvre sur le dernier message, la zone de saisie grandit avec le texte,
// Entrée envoie et Maj + Entrée va à la ligne. Sans JavaScript, tout marche quand même.
(function () {
  "use strict";

  function estEnBas(fil) {
    return fil.scrollHeight - fil.scrollTop - fil.clientHeight < 80;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var fil = document.getElementById("fil");
    if (fil) fil.scrollTop = fil.scrollHeight;

    var zone = document.querySelector(".composer textarea");
    if (!zone) return;
    function ajuster() {
      zone.style.height = "auto";
      zone.style.height = Math.min(zone.scrollHeight, 160) + "px";
    }
    zone.addEventListener("input", ajuster);
    zone.addEventListener("keydown", function (evenement) {
      if (evenement.key === "Enter" && !evenement.shiftKey && !evenement.isComposing) {
        evenement.preventDefault();
        if (zone.value.trim()) zone.form.requestSubmit();
      }
    });
  });

  // Quand HTMX remplace le fil par sa nouvelle version : on reste en bas si on y était,
  // sinon on garde l'endroit où on lisait.
  var avant = null;
  document.addEventListener("htmx:beforeSwap", function (evenement) {
    var fil = evenement.detail.target;
    if (fil.id === "fil") avant = { enBas: estEnBas(fil), position: fil.scrollTop };
  });
  document.addEventListener("htmx:afterSettle", function () {
    var fil = document.getElementById("fil");
    if (!fil || !avant) return;
    fil.scrollTop = avant.enBas ? fil.scrollHeight : avant.position;
    avant = null;
  });
})();
