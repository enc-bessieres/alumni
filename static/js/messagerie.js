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
    var fichier = zone.form.querySelector('input[type="file"]');
    preparerLesEmojis(zone);
    preparerLaPieceJointe(fichier);
    function ajuster() {
      zone.style.height = "auto";
      zone.style.height = Math.min(zone.scrollHeight, 160) + "px";
    }
    zone.addEventListener("input", ajuster);
    zone.addEventListener("keydown", function (evenement) {
      if (evenement.key === "Enter" && !evenement.shiftKey && !evenement.isComposing) {
        evenement.preventDefault();
        if (zone.value.trim() || (fichier && fichier.files.length)) zone.form.requestSubmit();
      }
    });
  });

  // Les émojis les plus courants : un clic les insère là où se trouve le curseur.
  var EMOJIS = "😀 😂 😊 😍 🥰 😎 🤔 😅 😉 🙂 😢 😮 👍 👎 👏 🙏 💪 🤝 👋 🎉 🎓 💼 📚 ✅ ❤️ 🔥 ⭐ ☕ 📅 📍".split(" ");

  function preparerLesEmojis(zone) {
    var bouton = document.querySelector(".composer-emojis");
    var panneau = document.getElementById("emojis");
    if (!bouton || !panneau) return;
    EMOJIS.forEach(function (emoji) {
      var choix = document.createElement("button");
      choix.type = "button";
      choix.textContent = emoji;
      choix.addEventListener("click", function () {
        var debut = zone.selectionStart, fin = zone.selectionEnd;
        zone.setRangeText(emoji, debut, fin, "end");
        zone.focus();
      });
      panneau.appendChild(choix);
    });
    bouton.hidden = false;
    bouton.addEventListener("click", function () {
      var ouvert = bouton.getAttribute("aria-expanded") === "true";
      bouton.setAttribute("aria-expanded", String(!ouvert));
      panneau.hidden = ouvert;
    });
  }

  // L'image choisie s'affiche au-dessus de la zone de saisie, avec de quoi l'enlever.
  function preparerLaPieceJointe(fichier) {
    var piece = document.querySelector(".composer-piece");
    if (!fichier || !piece) return;
    fichier.addEventListener("change", function () {
      piece.textContent = "";
      piece.hidden = !fichier.files.length;
      if (!fichier.files.length) return;
      piece.append("📷 " + fichier.files[0].name + " ");
      var enlever = document.createElement("button");
      enlever.type = "button";
      enlever.textContent = "Retirer";
      enlever.addEventListener("click", function () {
        fichier.value = "";
        fichier.dispatchEvent(new Event("change"));
      });
      piece.appendChild(enlever);
    });
  }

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
