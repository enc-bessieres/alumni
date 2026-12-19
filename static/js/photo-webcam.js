// Photo de profil prise avec la webcam (templates/membres/photo.html).
// Le script ne fait que remplir le champ de fichier du formulaire avec l'image prise :
// l'envoi, les contrôles et le recadrage restent ceux du serveur (membres/views.py).
// Sans caméra ou sans JavaScript, le champ de fichier fonctionne seul.
(function () {
  const formulaire = document.querySelector("[data-photo]");
  if (!formulaire || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;

  const champ = formulaire.querySelector("input[type=file]");
  const video = formulaire.querySelector("[data-photo-video]");
  const prise = formulaire.querySelector("[data-photo-prise]");
  const actuelle = formulaire.querySelector(".avatar");
  const ouvrir = formulaire.querySelector("[data-photo-ouvrir]");
  const prendre = formulaire.querySelector("[data-photo-prendre]");
  const message = formulaire.querySelector("[data-photo-message]");
  let flux = null;

  formulaire.querySelector("[data-photo-webcam]").hidden = false;

  function arreter() {
    if (flux) flux.getTracks().forEach((piste) => piste.stop());
    flux = null;
    video.hidden = true;
    prendre.hidden = true;
  }

  function montrer(fichier) {
    prise.src = URL.createObjectURL(fichier);
    prise.hidden = false;
    actuelle.hidden = true;
  }

  ouvrir.addEventListener("click", async function () {
    message.textContent = "";
    try {
      flux = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } });
    } catch (erreur) {
      message.textContent = "La caméra n'est pas disponible ou son accès a été refusé.";
      return;
    }
    video.srcObject = flux;
    video.hidden = false;
    prise.hidden = true;
    actuelle.hidden = true;
    prendre.hidden = false;
    ouvrir.textContent = "Recommencer";
  });

  prendre.addEventListener("click", function () {
    // Un carré pris au centre de l'image de la caméra.
    const cote = Math.min(video.videoWidth, video.videoHeight);
    const toile = document.createElement("canvas");
    toile.width = toile.height = cote;
    toile
      .getContext("2d")
      .drawImage(
        video,
        (video.videoWidth - cote) / 2,
        (video.videoHeight - cote) / 2,
        cote,
        cote,
        0,
        0,
        cote,
        cote,
      );
    toile.toBlob(
      function (image) {
        const fichier = new File([image], "webcam.jpg", { type: "image/jpeg" });
        // Le seul moyen de remplir un champ de fichier depuis un script.
        const depot = new DataTransfer();
        depot.items.add(fichier);
        champ.files = depot.files;
        arreter();
        montrer(fichier);
        message.textContent = "Photo prise : enregistrez-la, ou recommencez.";
      },
      "image/jpeg",
      0.9,
    );
  });

  // Une image choisie sur l'appareil s'affiche aussi avant l'envoi.
  champ.addEventListener("change", function () {
    if (!champ.files.length) return;
    arreter();
    montrer(champ.files[0]);
  });

  window.addEventListener("pagehide", arreter);
})();
