// Messagerie : le fil s'ouvre sur le dernier message, la zone de saisie grandit avec le texte,
// Entrée envoie et Maj + Entrée va à la ligne. Sans JavaScript, tout marche quand même.
(function () {
  "use strict";

  function estEnBas(fil) {
    return fil.scrollHeight - fil.scrollTop - fil.clientHeight < 80;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var fil = document.getElementById("fil");
    if (fil) {
      fil.scrollTop = fil.scrollHeight;
      // Messages arrivés en direct (#210) : le fil descend au dernier seulement si le membre
      // était déjà en bas ; s'il relit plus haut, il n'est pas dérangé.
      var etaitEnBas = true;
      fil.addEventListener("htmx:beforeSwap", function () {
        etaitEnBas = estEnBas(fil);
      });
      fil.addEventListener("htmx:afterSettle", function () {
        if (etaitEnBas) fil.scrollTop = fil.scrollHeight;
      });
    }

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
})();
