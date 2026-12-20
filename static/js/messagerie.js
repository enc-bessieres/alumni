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
        // Un envoi et un rafraîchissement peuvent se croiser et rapporter le même message :
        // on ne garde que le premier exemplaire de chaque bulle.
        var vues = {};
        fil.querySelectorAll(".bulle[id], #suite").forEach(function (ligne) {
          if (vues[ligne.id]) ligne.remove();
          vues[ligne.id] = true;
        });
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
    // Un message tout prêt remplit la zone avant l'affichage : elle prend sa hauteur tout de suite.
    if (zone.value) ajuster();

    // Envoi sans recharger la page (HTMX) : on dit au serveur quel est le dernier message
    // affiché, puis on vide la zone de saisie et le fil descend sur le message envoyé.
    var formulaire = zone.form;
    formulaire.addEventListener("htmx:configRequest", function (evenement) {
      var suite = document.getElementById("suite");
      evenement.detail.parameters.apres = suite ? suite.dataset.dernier : "";
      evenement.detail.parameters.vu = suite && suite.classList.contains("fil-suite--vu") ? "1" : "0";
    });
    formulaire.addEventListener("htmx:afterRequest", function (evenement) {
      if (!evenement.detail.successful) return;
      zone.value = "";
      ajuster();
      zone.focus();
      if (fil) fil.scrollTop = fil.scrollHeight;
    });
    zone.addEventListener("keydown", function (evenement) {
      if (evenement.key === "Enter" && !evenement.shiftKey && !evenement.isComposing) {
        evenement.preventDefault();
        if (zone.value.trim()) zone.form.requestSubmit();
      }
    });
  });
})();
