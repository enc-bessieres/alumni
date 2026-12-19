{% load static %}// Service worker de l'application installable. Il fait une seule chose : quand une page ne peut
// pas être chargée faute de réseau, il montre la page « hors ligne » gardée en mémoire.
// Aucune page de membre n'est mise en cache.
const CACHE = "alumni-hors-ligne-1";
const HORS_LIGNE = "{% url 'accueil:hors_ligne' %}";
const FICHIERS = [
  HORS_LIGNE,
  "{% static 'css/site.css' %}",
  "{% static 'images/logo-enc-bessieres.png' %}",
];

self.addEventListener("install", function (evenement) {
  evenement.waitUntil(
    caches.open(CACHE).then(function (cache) {
      return cache.addAll(FICHIERS);
    })
  );
  self.skipWaiting();
});

self.addEventListener("activate", function (evenement) {
  // Une nouvelle version efface les caches des précédentes.
  evenement.waitUntil(
    caches
      .keys()
      .then(function (noms) {
        return Promise.all(
          noms
            .filter(function (nom) {
              return nom !== CACHE;
            })
            .map(function (nom) {
              return caches.delete(nom);
            })
        );
      })
      .then(function () {
        return self.clients.claim();
      })
  );
});

self.addEventListener("fetch", function (evenement) {
  // Seulement l'ouverture d'une page ; les images, feuilles de style et HTMX passent normalement.
  if (evenement.request.mode !== "navigate") return;
  evenement.respondWith(
    fetch(evenement.request).catch(function () {
      return caches.match(HORS_LIGNE);
    })
  );
});
