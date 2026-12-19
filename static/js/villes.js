// Champs de ville (attribut data-ville) : pendant la saisie, propose les communes françaises.
// On tape un nom (« lyo ») ou un code postal (« 69003 ») ; le champ garde le NOM de la ville,
// pour qu'une alerte « Lyon » trouve une offre « Lyon ». Service public, sans clé :
// https://geo.api.gouv.fr. Sans réseau ou hors de France, le champ reste une saisie libre.
(function () {
  "use strict";

  var API = "https://geo.api.gouv.fr/communes?fields=nom,codeDepartement&boost=population&limit=8";
  var numero = 0;

  function demander(champ, liste) {
    var texte = champ.value.trim();
    var parametre;
    if (/^\d{5}$/.test(texte)) {
      parametre = "&codePostal=" + texte;
    } else if (texte.length >= 2 && !/\d/.test(texte)) {
      parametre = "&nom=" + encodeURIComponent(texte);
    } else {
      return;
    }
    fetch(API + parametre)
      .then(function (reponse) {
        return reponse.ok ? reponse.json() : [];
      })
      .then(function (communes) {
        liste.textContent = "";
        // Un code postal qui ne désigne qu'une commune : le champ la prend tout seul.
        if (parametre.indexOf("&codePostal=") === 0 && communes.length === 1) {
          if (champ.value.trim() === texte) {
            champ.value = communes[0].nom;
          }
          return;
        }
        communes.forEach(function (commune) {
          var option = document.createElement("option");
          // Pour un code postal, le navigateur ne montre que les options qui contiennent
          // ce qui est tapé : le code reste donc dans le libellé, la valeur est le nom.
          option.value = commune.nom;
          option.label = commune.nom + " (" + commune.codeDepartement + ")";
          if (/^\d{5}$/.test(texte)) {
            option.value = texte + " " + commune.nom;
          }
          liste.appendChild(option);
        });
      })
      .catch(function () {});
  }

  function brancher(champ) {
    if (champ.list) {
      return;
    }
    var liste = document.createElement("datalist");
    liste.id = "villes-" + ++numero;
    champ.after(liste);
    champ.setAttribute("list", liste.id);
    champ.setAttribute("autocomplete", "off");
    var attente;
    champ.addEventListener("input", function () {
      // Une suggestion « 69003 Lyon » choisie : on ne garde que « Lyon ».
      var choisie = champ.value.match(/^\d{5} (.+)$/);
      if (choisie) {
        champ.value = choisie[1];
        return;
      }
      clearTimeout(attente);
      attente = setTimeout(function () {
        demander(champ, liste);
      }, 250);
    });
  }

  function tout_brancher() {
    document.querySelectorAll("input[data-ville]").forEach(brancher);
  }

  document.addEventListener("DOMContentLoaded", tout_brancher);
  // Un formulaire arrivé par HTMX (ligne de parcours ajoutée, filtres rechargés).
  document.addEventListener("htmx:afterSwap", tout_brancher);
})();
