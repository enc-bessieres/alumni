// Partage : sur téléphone, le bouton ouvre le partage du système (Messages, WhatsApp, LinkedIn…) ;
// ailleurs, il copie le lien. Sans JavaScript, le bouton reste caché et les liens suffisent.
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-partager]").forEach(function (bouton) {
      var natif = typeof navigator.share === "function";
      if (!natif && !(navigator.clipboard && navigator.clipboard.writeText)) return;
      if (!natif) bouton.textContent = "Copier le lien";
      bouton.hidden = false;
      var message = bouton.parentNode.querySelector(".partager-message");
      bouton.addEventListener("click", function () {
        var titre = bouton.dataset.titre;
        var adresse = bouton.dataset.adresse;
        if (natif) {
          // Un partage annulé par le membre n'est pas une erreur.
          navigator.share({ title: titre, url: adresse }).catch(function () {});
          return;
        }
        navigator.clipboard.writeText(adresse).then(function () {
          if (message) message.textContent = "Lien copié.";
        });
      });
    });
  });
})();
