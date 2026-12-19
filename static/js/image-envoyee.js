// Rend la main à l'éditeur de texte après l'envoi d'une image (images/views.py).
// L'éditeur a ouvert cette fenêtre et attend l'adresse de l'image : on la lui donne,
// avec le texte alternatif et la légende, puis on ferme la fenêtre.
(function () {
  const donnees = document.currentScript.dataset;
  const editeur = window.opener && window.opener.CKEDITOR;
  if (!editeur || !donnees.numero) return;
  editeur.tools.callFunction(donnees.numero, donnees.adresse, {
    alternative_text: donnees.texteAlternatif,
    caption: donnees.legende,
  });
  window.close();
})();
