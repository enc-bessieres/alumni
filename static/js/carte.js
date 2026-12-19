// La carte des membres : un rond par ville, grand comme le nombre de membres.
// Les points viennent de la page (carte/views.py) ; Leaflet dessine, OpenStreetMap fournit le fond.
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var conteneur = document.getElementById("carte");
    var donnees = document.getElementById("points-de-la-carte");
    if (!conteneur || !donnees || !window.L) {
      return;
    }
    var points = JSON.parse(donnees.textContent);
    // Les couleurs sont celles du site (variables de site.css), pas des valeurs écrites ici.
    var style = getComputedStyle(document.documentElement);
    var bordeaux = style.getPropertyValue("--bordeaux").trim();
    var orange = style.getPropertyValue("--orange-enc").trim();

    var carte = L.map(conteneur, { scrollWheelZoom: false });
    L.tileLayer(conteneur.dataset.fond, {
      maxZoom: 12,
      // OpenStreetMap refuse (403 « Access blocked ») une demande qui ne dit pas de quel site
      // elle vient. Le site l'interdit par défaut (Referrer-Policy: same-origin) ; pour les
      // images du fond seulement, on envoie le nom du site, jamais l'adresse de la page.
      referrerPolicy: "strict-origin-when-cross-origin",
      attribution: '© contributeurs <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(carte);

    var plus_grand = Math.max.apply(null, points.map(function (point) { return point.n; }));
    var ronds = points.map(function (point) {
      // La surface du rond suit le nombre de membres : le rayon suit sa racine.
      var rayon = 7 + 23 * Math.sqrt(point.n / plus_grand);
      var rond = L.circleMarker([point.lat, point.lon], {
        radius: rayon,
        color: bordeaux,
        weight: 2,
        fillColor: bordeaux,
        fillOpacity: 0.45,
      }).addTo(carte);
      var bulle = document.createElement("p");
      var titre = document.createElement("strong");
      titre.textContent = point.nom;
      var lien = document.createElement("a");
      lien.href = point.lien;
      lien.textContent = point.n + (point.n > 1 ? " membres" : " membre") + " — voir dans l'annuaire";
      bulle.append(titre, document.createElement("br"), lien);
      rond.bindPopup(bulle);
      rond.bindTooltip(point.nom + " : " + point.n, { direction: "top" });
      rond.on("mouseover", function () { rond.setStyle({ fillColor: orange, color: orange }); });
      rond.on("mouseout", function () { rond.setStyle({ fillColor: bordeaux, color: bordeaux }); });
      return rond;
    });
    carte.fitBounds(L.featureGroup(ronds).getBounds().pad(0.15));
    // La molette fait défiler la page tant qu'on n'a pas cliqué sur la carte.
    carte.on("click", function () { carte.scrollWheelZoom.enable(); });
  });
})();
