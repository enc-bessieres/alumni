// Le bouton « Smiley » : posé sous chaque zone de texte et sous l'éditeur d'articles, il ouvre
// un panneau de smileys rangés par famille. Un clic insère le smiley là où était le curseur.
// La liste (smileys-liste.js) n'est chargée qu'au premier clic.
(function () {
  const adresseDeLaListe = document.currentScript.dataset.liste;
  // Une zone de texte ordinaire, ou la zone de saisie de l'éditeur d'articles.
  const CHAMPS = 'textarea, .ProseMirror[contenteditable="true"]';
  const CLE_RECENTS = "smileys-recents";
  const deja = new WeakSet();
  let panneau = null;
  let cible = null;
  let liste = null;

  function recents() {
    try {
      return JSON.parse(localStorage.getItem(CLE_RECENTS)) || [];
    } catch {
      return [];
    }
  }

  function retenir(smiley) {
    const suite = [smiley, ...recents().filter((autre) => autre !== smiley)].slice(0, 24);
    try {
      localStorage.setItem(CLE_RECENTS, JSON.stringify(suite));
    } catch {
      // Navigation privée : pas de smileys récents, le reste marche.
    }
  }

  function charger() {
    liste ??= new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = adresseDeLaListe;
      script.onload = () => resolve(window.SMILEYS);
      script.onerror = reject;
      document.head.append(script);
    });
    return liste;
  }

  function inserer(smiley) {
    if (!cible) return;
    cible.focus();
    // insertText passe par l'annulation du navigateur (Ctrl+Z) et par l'éditeur d'articles.
    if (!document.execCommand("insertText", false, smiley) && "setRangeText" in cible) {
      cible.setRangeText(smiley, cible.selectionStart, cible.selectionEnd, "end");
      cible.dispatchEvent(new Event("input", { bubbles: true }));
    }
    retenir(smiley);
  }

  function montrer(familles, rang) {
    const [, smileys] = familles[rang];
    panneau.querySelectorAll(".smileys-onglets button").forEach((onglet, numero) => {
      onglet.setAttribute("aria-pressed", numero === rang ? "true" : "false");
    });
    const grille = panneau.querySelector(".smileys-grille");
    grille.replaceChildren(
      ...smileys.split(" ").map((smiley) => {
        const bouton = document.createElement("button");
        bouton.type = "button";
        bouton.textContent = smiley;
        return bouton;
      }),
    );
    grille.scrollTop = 0;
  }

  async function ouvrir(bouton, champ) {
    const dejaOuvertIci = panneau && panneau.previousElementSibling === bouton;
    fermer();
    if (dejaOuvertIci) return;
    cible = champ;
    const familles = [...(await charger())];
    if (recents().length) familles.unshift(["Récents", recents().join(" ")]);

    panneau = document.createElement("div");
    panneau.className = "smileys";
    panneau.setAttribute("role", "group");
    panneau.setAttribute("aria-label", "Choisir un smiley");
    const onglets = document.createElement("div");
    onglets.className = "smileys-onglets";
    familles.forEach(([nom, smileys], rang) => {
      const onglet = document.createElement("button");
      onglet.type = "button";
      onglet.textContent = nom === "Récents" ? "🕘" : smileys.split(" ")[0];
      onglet.title = nom;
      onglet.setAttribute("aria-label", nom);
      onglet.addEventListener("click", () => montrer(familles, rang));
      onglets.append(onglet);
    });
    const grille = document.createElement("div");
    grille.className = "smileys-grille";
    grille.addEventListener("click", (clic) => {
      if (clic.target.tagName === "BUTTON") inserer(clic.target.textContent);
    });
    panneau.append(onglets, grille);
    // Un clic dans le panneau ne doit pas faire perdre le curseur à la zone de texte.
    panneau.addEventListener("mousedown", (appui) => appui.preventDefault());
    bouton.after(panneau);
    bouton.setAttribute("aria-expanded", "true");
    // Le panneau s'ouvre sur les visages ; les récents restent à un clic, dans le premier onglet.
    montrer(familles, familles[0][0] === "Récents" ? 1 : 0);
  }

  function fermer() {
    if (!panneau) return;
    panneau.previousElementSibling?.setAttribute("aria-expanded", "false");
    panneau.remove();
    panneau = null;
  }

  function poser() {
    // L'éditeur d'articles cache sa zone de texte après coup : son bouton part avec elle.
    document.querySelectorAll(".smiley-bouton").forEach((bouton) => {
      if (getComputedStyle(bouton.champ).display === "none") bouton.remove();
    });
    document.querySelectorAll(CHAMPS).forEach((champ) => {
      // L'éditeur d'articles garde une zone de texte cachée : le bouton va sous l'éditeur.
      const suivant = champ.nextElementSibling;
      if (deja.has(champ) || suivant?.classList.contains("smiley-bouton")) return;
      if (champ.hidden || getComputedStyle(champ).display === "none") return;
      deja.add(champ);
      const bouton = document.createElement("button");
      bouton.type = "button";
      bouton.className = "smiley-bouton";
      bouton.champ = champ;
      bouton.textContent = "😀 Smiley";
      bouton.setAttribute("aria-expanded", "false");
      bouton.addEventListener("mousedown", (appui) => appui.preventDefault());
      bouton.addEventListener("click", () => ouvrir(bouton, champ));
      champ.after(bouton);
    });
  }

  document.addEventListener("keydown", (touche) => {
    if (touche.key === "Escape") fermer();
  });
  document.addEventListener("click", (clic) => {
    if (panneau && !clic.target.closest(".smileys, .smiley-bouton")) fermer();
  });
  // L'éditeur d'articles et les morceaux de page apportés par HTMX arrivent après le chargement.
  let attente = null;
  new MutationObserver(() => {
    clearTimeout(attente);
    attente = setTimeout(poser, 100);
  }).observe(document.body, { childList: true, subtree: true });
  poser();
})();
