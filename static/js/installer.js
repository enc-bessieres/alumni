// Application installable : enregistre le service worker (page « hors ligne ») et propose
// l'installation sur l'écran d'accueil. Sans JavaScript, le site marche comme avant.
(function () {
  "use strict";

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    });
  }

  var CLE = "installer-plus-tard";

  function deja_refuse() {
    try {
      return window.localStorage.getItem(CLE) === "1";
    } catch (erreur) {
      return false;
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var zone = document.querySelector("[data-installer]");
    if (!zone || deja_refuse()) return;
    var bouton = zone.querySelector("[data-installer-bouton]");
    var aide = zone.querySelector("[data-installer-iphone]");
    var invitation = null;

    zone.querySelector("[data-installer-fermer]").addEventListener("click", function () {
      zone.hidden = true;
      try {
        window.localStorage.setItem(CLE, "1");
      } catch (erreur) {}
    });

    // Android et ordinateur : le navigateur signale que le site est installable.
    window.addEventListener("beforeinstallprompt", function (evenement) {
      evenement.preventDefault();
      invitation = evenement;
      bouton.hidden = false;
      zone.hidden = false;
    });
    bouton.addEventListener("click", function () {
      if (!invitation) return;
      invitation.prompt();
      invitation = null;
      zone.hidden = true;
    });
    window.addEventListener("appinstalled", function () {
      zone.hidden = true;
    });

    // iPhone et iPad : pas d'invitation automatique, on explique le geste.
    var iphone = /iphone|ipad|ipod/i.test(navigator.userAgent);
    var installee =
      navigator.standalone === true || window.matchMedia("(display-mode: standalone)").matches;
    if (iphone && !installee) {
      aide.hidden = false;
      zone.hidden = false;
    }
  });
})();
