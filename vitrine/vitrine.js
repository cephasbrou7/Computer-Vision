/* Vitrine : des passages déjà calculés. Le navigateur pose l'habillage sur la vidéo isolée,
   avec les mêmes dessins et les mêmes places que le programme (scripts/exporter_vitrine.py). */
"use strict";

const $ = (id) => document.getElementById(id);
/* Les matchs peuvent être hébergés ailleurs que la page. La deuxième adresse sert si la première échoue. */
const MATCHS = window.ADRESSES_MATCHS || ["matchs/"];
const SPORTS = {
  football: { nom: "Football", couleur: "#1d3f94" }, basketball: { nom: "Basketball", couleur: "#0f6b57" },
  handball: { nom: "Handball", couleur: "#8a4b12" }, rugby: { nom: "Rugby", couleur: "#2c5f2e" },
};
/* Un passage est un dossier de matchs/. Le premier de chaque sport s'ouvre par défaut.
   La page des vidéos à rendre donne les siens (scripts/page_rendu.py). */
const PASSAGES = window.RENDU || {
  football_difficile: { sport: "football", type: "Passage difficile", note: "Le n° 4 sort de l'image 3 secondes. Le programme ne le reconnaît pas à son retour. Un seul clic le lui redonne, et il le garde jusqu'à la fin, sauf un tiers de seconde pendant le tacle. Sans ce clic, il restait perdu. Mesuré avec les positions publiées avec la vidéo." },
  football: { sport: "football", type: "Joueur dégagé", note: "Le bon joueur est suivi sur les 300 images, d'après les positions publiées avec la vidéo." },
  basketball_difficile: { sport: "basketball", type: "Passage difficile", note: "Le n° 12 est serré par plusieurs joueurs, puis sort 3 secondes de l'image. Le programme le retrouve seul, environ 2 secondes après son retour, car un joueur le cache à moitié. Il n'en suit jamais un autre. Mesuré avec les positions publiées avec la vidéo." },
  basketball: { sport: "basketball", type: "Joueur dégagé", note: "Le bon joueur est suivi sur les 288 images, d'après les positions publiées avec la vidéo." },
  handball_difficile: { sport: "handball", type: "Passage difficile", note: "Le n° 14 sort deux fois presque entièrement de l'image. La première fois, le programme le retrouve tout de suite. La deuxième, il revient au milieu d'un groupe et le programme met 4 secondes à le retrouver, seul et sans suivre un autre joueur. Mesuré avec les positions publiées avec la vidéo." },
  handball: { sport: "handball", type: "Joueur dégagé", note: "Le bon joueur est suivi sur les 360 images, d'après les positions publiées avec la vidéo. Il reste loin des autres." },
  rugby: { sport: "rugby", type: "Passage difficile", note: "Contrôlé à l'œil seulement. Les réglages ont été mis au point sur cette vidéo : elle ne prouve pas que le programme réussit sur un autre match." },
};
const duSport = (sport) => Object.keys(PASSAGES).filter((nom) => PASSAGES[nom].sport === sport);
const MOMENTS = {
  verifier: ["À vérifier", "var(--doute)"], entoure: ["3 joueurs ou plus autour", "var(--autour)"],
  seul: ["Personne autour de lui", "var(--vu)"], absent: ["Hors de l'image ou perdu", "var(--gris)"],
  redonne: ["Redonné d'un clic", "var(--encre)"],
  autre: ["Erreur : un autre joueur est suivi", "var(--erreur)"], manque: ["Erreur : il est là, mais pas retrouvé", "var(--erreur)"],
};
const COULEURS = { Orange: "#f77f00", Blanc: "#ffffff", Bleu: "#39c2ff", Rose: "#ff4fa3" }; // orange : celui d'etiquette.py
const EXTRAIT_MIN_S = 3; // un moment plus court est entouré d'un peu de vidéo
const APLATISSEMENT = 0.3;       // cercle au sol vu de biais
const TRAITS = {   // petit dessin de chaque élément
  bandeau: "M3 14h18v6H3zM8 14v6M3 4h18", etiquette: "M3 5h18v8h-7l-2 4-2-4H3z", cercle: "M12 3v8M4 16c0-2 3.6-4 8-4s8 2 8 4-3.6 4-8 4-8-2-8-4z",
  temps_ecran: "M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM12 9v4l3 2M9 2h6", joueurs_autour: "M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 20c0-3.5 2.5-6 6-6s6 2.5 6 6M4 9v3M20 9v3",
  zone_autour: "M2 12c0-4 4.5-7 10-7s10 3 10 7-4.5 7-10 7-10-3-10-7zM11 12h2", reapparitions: "M4 5v14M9 12h11M16 8l4 4-4 4", frise: "M3 12h18M8 8v8", bilan: "M5 20V10M12 20V4M19 20v-7",
};
const RAYONS = { joueur: 0.28, zone: 2, voisin: 0.16 }; // en hauteurs de joueur
const ICONES = {
  lire: '<svg width="16" height="18" viewBox="0 0 16 18" aria-hidden="true"><path d="M1 0l15 9L1 18z" fill="currentColor"/></svg>',
  prendre: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>',
  arret: '<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M1 1h14v14H1z" fill="currentColor"/></svg>',
  pause: '<svg width="16" height="18" viewBox="0 0 16 18" aria-hidden="true"><path d="M1 0h5v18H1zM10 0h5v18h-5z" fill="currentColor"/></svg>',
};

const ecran = $("ecran"), ctx = ecran.getContext("2d");
const sol = document.createElement("canvas"), auSol = sol.getContext("2d"); // les cercles, avant d'enlever la silhouette
sol.width = ecran.width; sol.height = ecran.height;

let match = null;      // match affiché
let version = "isole"; // ou "origine"
let numero = 0;        // image affichée
let demande = 0;       // seul le dernier sport demandé compte
let coches = null;     // éléments choisis, gardés d'un sport à l'autre
let couleur = COULEURS.Orange;  // étiquette et cercles
let enregistrement = null;      // extrait en cours de téléchargement
const dejaCharges = {};

/* ---------- Chargement ---------- */

/* Une page ouverte depuis le disque n'a pas le droit de lire ses fichiers, mais elle peut charger des scripts :
   la page des vidéos à rendre range donc chaque fichier dans un script, qui appelle deballer(). */
const deballes = {};
window.deballer = (chemin, base64) => { deballes[chemin] = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0)); };

async function deballe(nom, fichier) {
  const script = document.createElement("script"), chemin = `${nom}/${fichier}`;
  script.src = `${MATCHS[0]}${chemin}.js`;
  await new Promise((fait, echec) => { script.onload = fait; script.onerror = () => echec(new Error(chemin)); document.head.append(script); });
  script.remove();
  const contenu = new Response(deballes[chemin]);
  delete deballes[chemin];
  return contenu;
}

async function recuperer(nom, fichier) {
  if (window.RENDU) return deballe(nom, fichier);
  let erreur;
  for (const adresse of MATCHS) {
    try {
      const reponse = await fetch(`${adresse}${nom}/${fichier}`);
      if (reponse.ok) return reponse;
      erreur = new Error(`${fichier} : ${reponse.status}`);
    } catch (panne) { erreur = panne; }
  }
  throw erreur;
}

async function image(nom, fichier) {
  const dessin = new Image();
  dessin.src = URL.createObjectURL(await (await recuperer(nom, fichier)).blob());
  await dessin.decode();
  return dessin;
}

/** Une vidéo entièrement téléchargée : on peut aller à n'importe quelle image sans attendre. */
async function film(nom, fichier) {
  const contenu = await (await recuperer(nom, fichier)).arrayBuffer();
  const video = document.createElement("video");
  Object.assign(video, { muted: true, playsInline: true, loop: true, preload: "auto" });
  video.setAttribute("playsinline", "");
  video.src = URL.createObjectURL(new Blob([contenu], { type: "video/mp4" }));
  await new Promise((fait, echec) => { video.onloadeddata = fait; video.onerror = () => echec(new Error(fichier)); video.load(); });
  video.onplay = video.onpause = () => { if (video === actif()) boutonLecture(); };
  video.onseeked = () => { if (video === actif()) dessiner(imageDe(video.currentTime)); };
  return video;
}

function charger(nom) {
  dejaCharges[nom] ??= (async () => {
    const donnees = await (await recuperer(nom, "donnees.json")).json();
    const [isole, images, masque] = await Promise.all([film(nom, "isole.mp4"), image(nom, "images.webp"), image(nom, "masque.webp")]);
    return { ...donnees, nom, isole, planche: images, silhouettes: masque };
  })().catch((erreur) => { delete dejaCharges[nom]; throw erreur; });
  return dejaCharges[nom];
}

async function ouvrir(nom) {
  const moi = ++demande;
  if (match) actif().pause();
  const { sport } = PASSAGES[nom];
  document.querySelectorAll("[data-sport]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.sport === sport));
  document.querySelectorAll("[data-passage]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.passage === nom));
  $("passages").replaceChildren(...choixPassage(sport, nom));
  $("champ").style.setProperty("--champ", SPORTS[sport].couleur);
  attendre("Chargement de la vidéo…");
  try {
    const nouveau = await charger(nom);
    if (moi !== demande) return;
    match = nouveau;
  } catch (erreur) {
    console.error(erreur);
    if (moi === demande) attendre("La vidéo n'a pas pu être chargée. Vérifiez votre connexion, puis choisissez de nouveau le sport.");
    return;
  }
  attendre("");
  history.replaceState(null, "", `#${nom}`);
  version = "isole";
  boutonsVersion();
  coches = { ...Object.fromEntries(match.elements.map((e) => [e.cle, e.actif])), ...coches };
  cases();
  fiche();
  bandes();
  moments();
  $("avis").textContent = "";
  $("position").max = match.images - 1;
  aller(0);
  lire();
}

function attendre(texte) {
  $("message").textContent = texte;
  $("message").hidden = !texte;
}

/* ---------- Lecteur ---------- */

const actif = () => match[version];
const imageDe = (temps) => Math.max(0, Math.min(match.images - 1, Math.floor(temps * match.ips + 0.01)));

function aller(n) {
  // Le milieu de l'image évite les erreurs d'arrondi du navigateur.
  actif().currentTime = (n + 0.5) / match.ips;
  montrerTemps(n);
}

function lire() {
  const video = actif();
  suivre(video);
  video.play().catch(() => boutonLecture()); // lecture automatique refusée : le bouton reste là
}

/** Redessine à chaque nouvelle image de la vidéo. */
function suivre(video) {
  if (video.suivie) return;
  video.suivie = true;
  const suite = (_, infos) => {
    if (match && video === actif()) dessiner(imageDe(infos?.mediaTime ?? video.currentTime));
    if (video === (match && actif()) || !video.paused) programmer();
    else video.suivie = false;
  };
  const programmer = () => (video.requestVideoFrameCallback ? video.requestVideoFrameCallback(suite) : requestAnimationFrame(suite));
  programmer();
}

function boutonLecture() {
  const arret = actif().paused;
  $("lecture").innerHTML = arret ? ICONES.lire : ICONES.pause;
  $("lecture").setAttribute("aria-label", arret ? "Lire" : "Pause");
}

const minute = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const secondes = (s) => `${s.toFixed(1).replace(".", ",")} s`;

function montrerTemps(n) {
  numero = n;
  $("position").value = n;
  $("position").setAttribute("aria-valuetext", minute(n / match.ips));
  $("tete").style.left = `${100 * (n + 0.5) / match.images}%`;
  $("temps").textContent = `${minute(n / match.ips)} / ${minute(match.images / match.ips)}`;
  document.querySelectorAll("#liste .aller").forEach((b, i) => {
    const { debut, fin } = match.moments[i];
    if (n >= debut && n < fin) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  });
}

$("lecture").onclick = ecran.onclick = () => {
  if (!match || !$("message").hidden) return;
  if (actif().paused) lire(); else actif().pause();
};
$("position").oninput = (e) => { if (match) { actif().pause(); aller(Number(e.target.value)); } };
$("vitesse").onclick = () => {
  if (!match) return;
  const vitesse = { 1: 0.5, 0.5: 0.25, 0.25: 1 }[actif().playbackRate] || 1;
  for (const v of [match.isole, match.origine]) if (v) v.playbackRate = vitesse;
  $("vitesse").textContent = `${String(vitesse).replace(".", ",")}×`;
};

async function changerVersion(nouvelle) {
  if (!match || nouvelle === version) return;
  const ici = match, avant = actif(), enLecture = !avant.paused, vitesse = avant.playbackRate;
  avant.pause();
  if (!ici[nouvelle]) {
    attendre("Chargement de la vidéo d'origine…");
    try {
      ici[nouvelle] = await film(ici.nom, `${nouvelle}.mp4`);
    } catch {
      if (match === ici) { attendre(""); if (enLecture) lire(); }
      return;
    }
    if (match !== ici) return;
    attendre("");
  }
  version = nouvelle;
  actif().playbackRate = vitesse;
  boutonsVersion();
  boutonLecture();
  aller(numero);
  if (enLecture) lire();
}

function boutonsVersion() {
  document.querySelectorAll("[data-version]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.version === version));
  $("panneau").disabled = version === "origine"; // l'habillage n'existe que sur la vidéo isolée
}

/* ---------- Dessin de l'habillage ---------- */

/** Mouvement qui démarre vite et ralentit à l'arrivée, comme dans bandeau.py. */
const progression = (part) => 1 - (1 - Math.min(1, Math.max(0, part))) ** 3;

/** Pose un dessin de la planche. `visible` est la part de sa largeur déjà déroulée. */
function poser(rang, x, y, force = 1, visible = 1) {
  const [sx, sy, largeur, hauteur] = match.dessins[rang], vue = Math.round(largeur * visible);
  if (vue < 1) return;
  ctx.globalAlpha = force;
  ctx.drawImage(match.planche, sx, sy, vue, hauteur, x, y, vue, hauteur);
  ctx.globalAlpha = 1;
}

function tracerCercle([x, y, taille], rayon, opacite) {
  auSol.globalAlpha = opacite;
  auSol.beginPath();
  auSol.ellipse(x, y, Math.max(1, rayon * taille), Math.max(1, APLATISSEMENT * rayon * taille), 0, 0, 2 * Math.PI);
  auSol.stroke();
}

function cercles(n) {
  const pieds = match.sol[n];
  if (!pieds || !(coches.cercle || coches.zone_autour)) return;
  auSol.globalCompositeOperation = "source-over";
  auSol.clearRect(0, 0, sol.width, sol.height);
  auSol.strokeStyle = couleur;
  auSol.lineWidth = 3; // comme cv2.ellipse avec 2 pixels et des bords adoucis
  if (coches.zone_autour) {
    tracerCercle(pieds, RAYONS.zone, 0.45);
    match.zone[n].forEach((autre) => tracerCercle(autre, RAYONS.voisin, 0.9));
  }
  if (coches.cercle) tracerCercle(pieds, RAYONS.joueur, 0.8);
  auSol.globalAlpha = 1;
  if (match.masque[n]) { // les cercles passent derrière le joueur
    const [rang, x, y] = match.masque[n], [sx, sy, l, h] = match.masques[rang], r = match.reduction;
    auSol.globalCompositeOperation = "destination-out";
    auSol.drawImage(match.silhouettes, sx, sy, l, h, x, y, l * r, h * r);
  }
  ctx.drawImage(sol, 0, 0);
}

function habiller(n) {
  cercles(n);
  const { frise, bandeau, bilan, direct } = match, { largeur, hauteur } = match;
  if (coches.frise) {
    const y = hauteur - match.dessins[frise.barre][3], part = (n + 1) / match.images, [, , l, h] = match.dessins[frise.repere];
    poser(frise.barre, 0, y, 0.4);
    poser(frise.barre, 0, y, 1, part);
    poser(frise.repere, Math.floor(Math.min(Math.max(part * largeur - l / 2, 0), largeur - l)), hauteur - h);
  }
  if (coches.bandeau && n < bandeau?.duree) {
    poser(bandeau.dessin, ...bandeau.place, 1, progression(Math.min(n + 1, bandeau.duree - n) / bandeau.mouvement));
  }
  if (coches.bilan && n >= bilan.debut) poser(bilan.dessin, ...bilan.place, 1, progression((n + 1 - bilan.debut) / bilan.mouvement));
  // Le panneau attend la fin de la présentation et s'arrête au bilan, s'ils sont affichés.
  const debut = (coches.bandeau && bandeau?.duree) || 0, fin = coches.bilan ? bilan.debut : match.images;
  const panneau = direct[[coches.temps_ecran, coches.joueurs_autour, coches.reapparitions].map(Number).join("")];
  if (panneau && n >= debut && n < fin && panneau.dessins[n] >= 0) {
    poser(panneau.dessins[n], ...panneau.place, panneau.forces[n], progression(Math.min(n + 1 - debut, fin - n) / panneau.mouvement));
  }
  if (coches.etiquette && match.etiquette[n]) {
    const [rang, x, y, milieu, tete] = match.etiquette[n], bas = y + match.dessins[rang][3];
    ctx.fillStyle = couleur;
    if (tete > bas) ctx.fillRect(milieu - 1, bas, 2, tete - bas);
    poser(rang, x, y);
    ctx.fillStyle = couleur;
    ctx.fillRect(x, bas - match.filet[1], match.filet[0], match.filet[1]);
  }
}

function dessiner(n) {
  const video = actif();
  montrerTemps(n);
  // La vidéo d'origine n'est pas toujours au format 16:9 : garder ses proportions.
  const echelle = Math.min(ecran.width / video.videoWidth, ecran.height / video.videoHeight);
  const l = video.videoWidth * echelle, h = video.videoHeight * echelle;
  if (l < ecran.width || h < ecran.height) { ctx.fillStyle = "#0a1b11"; ctx.fillRect(0, 0, ecran.width, ecran.height); }
  ctx.drawImage(video, (ecran.width - l) / 2, (ecran.height - h) / 2, l, h);
  if (version === "isole") habiller(n);
}

/* ---------- Choix et textes ---------- */

function cases() {
  $("cases").replaceChildren(...match.elements.map(({ cle, texte, aide }) => {
    const ligne = document.createElement("label"), boite = document.createElement("input");
    boite.type = "checkbox";
    boite.checked = coches[cle];
    boite.dataset.cle = cle;
    boite.onchange = () => { coches[cle] = boite.checked; dessiner(numero); };
    ligne.insertAdjacentHTML("afterbegin", `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${TRAITS[cle] || ""}"/></svg>`);
    ligne.title = aide;
    ligne.append(boite, texte);
    return ligne;
  }));
}

function toutCocher(oui) {
  if (!match) return;
  for (const cle in coches) coches[cle] = oui;
  cases();
  dessiner(numero);
}
$("tout").onclick = () => toutCocher(true);
$("rien").onclick = () => toutCocher(false);
document.querySelectorAll("[data-version]").forEach((b) => { b.onclick = () => changerVersion(b.dataset.version); });

function creer(balise, texte = "", classe = "") {
  const element = document.createElement(balise);
  element.textContent = texte;
  if (classe) element.className = classe;
  return element;
}

function fiche() {
  const { visible, a_verifier } = match.stats, { sport, note } = PASSAGES[match.nom], { numero: no, equipe, competition } = match.joueur;
  $("numero").textContent = no;
  $("numero").hidden = !no;
  $("equipe").textContent = equipe;
  $("competition").textContent = competition;
  $("note").textContent = note;
  ecran.setAttribute("aria-label", `${SPORTS[sport].nom} : ${no ? `le numéro ${no}` : "le joueur choisi"} en lumière, le reste du match assombri`);
  $("chiffres").replaceChildren(...[["à l'écran", visible], ["à vérifier", a_verifier]].map(([texte, valeur]) => {
    const bloc = creer("div");
    bloc.append(creer("dt", texte), creer("dd", secondes(valeur)));
    return bloc;
  }));
  $("fichiers").replaceChildren(...[["joueur_isole.mp4", "Vidéo isolée"], ["journal.csv", "Journal de suivi"]].map(([fichier, texte]) => {
    const lien = creer("a", texte), { nom: passage } = match, nom = `${passage}_${fichier}`;
    lien.href = `${window.RENDU ? "" : MATCHS[0]}${passage}/${fichier}`;
    lien.download = nom;
    lien.target = "_blank"; // page ouverte depuis le disque : le navigateur ouvre le fichier au lieu de le télécharger
    lien.insertAdjacentHTML("afterbegin", ICONES.prendre);
    if (!window.RENDU) lien.onclick = async (e) => { // fichiers sur un autre site : sans cela, le journal s'ouvrirait comme un texte
      e.preventDefault();
      $("avis").textContent = "Téléchargement…";
      try {
        enregistrer(await (await recuperer(passage, fichier)).blob(), nom);
        $("avis").textContent = "Fichier téléchargé.";
      } catch { $("avis").textContent = "Le fichier n'a pas pu être téléchargé. Vérifiez votre connexion."; }
    };
    return lien;
  }));
}

function enregistrer(contenu, nom) {
  const lien = creer("a");
  lien.href = URL.createObjectURL(contenu);
  lien.download = nom;
  lien.click();
  setTimeout(() => URL.revokeObjectURL(lien.href), 60000);
}

function bandes() {
  const { erreurs = [] } = match.bandes; // connues seulement si les vraies positions sont publiées
  $("erreurs").hidden = $("nom-erreurs").hidden = !erreurs.length;
  $("bandes").style.setProperty("--lignes", erreurs.length ? 4 : 3);
  for (const cle of ["visible", "douteuse", "autour", "erreurs"]) {
    $(cle).replaceChildren(...(match.bandes[cle] || []).map(([debut, fin, valeur]) => {
      const morceau = creer("b");
      morceau.style.left = `${100 * debut / match.images}%`;
      morceau.style.width = `${100 * (fin - debut) / match.images}%`;
      if (cle === "autour") morceau.style.height = ["12%", "50%", "100%"][valeur];
      return morceau;
    }));
  }
}

/* ---------- Moments et extraits ---------- */

const format = window.MediaRecorder && ecran.captureStream
  && ["video/mp4;codecs=avc1.4D401F", "video/mp4", "video/webm;codecs=vp9", "video/webm"].find((type) => MediaRecorder.isTypeSupported(type));

function moments() {
  $("liste").replaceChildren(...match.moments.map((moment) => {
    const { debut, fin, genre } = moment, [texte, teinte] = MOMENTS[genre];
    const ligne = creer("li"), vers = creer("button", "", "aller"), pastille = creer("i");
    pastille.style.background = teinte;
    vers.append(pastille, creer("time", minute(debut / match.ips)), creer("span", texte, "quoi"), creer("span", secondes((fin - debut) / match.ips), "long"));
    vers.onclick = () => { aller(debut); lire(); };
    ligne.append(vers);
    if (format) {
      const prendre = creer("button", "", "prendre");
      prendre.innerHTML = ICONES.prendre;
      prendre.title = "Télécharger cet extrait";
      prendre.setAttribute("aria-label", `Télécharger l'extrait : ${texte}, ${minute(debut / match.ips)}`);
      prendre.onclick = () => (enregistrement ? enregistrement.abandonner() : telecharger(moment, prendre));
      ligne.append(prendre);
    }
    return ligne;
  }));
}

/** Rejoue le moment et enregistre ce que montre l'écran, avec les éléments cochés. */
async function telecharger({ debut, fin, genre }, bouton) {
  const ajout = Math.max(0, Math.ceil((EXTRAIT_MIN_S * match.ips - (fin - debut)) / 2));
  const depart = Math.max(0, debut - ajout), arrivee = Math.min(match.images, fin + ajout), duree = (arrivee - depart) / match.ips;
  if (version !== "isole") await changerVersion("isole");
  const video = match.isole, vitesse = video.playbackRate, morceaux = [];
  video.pause();
  video.loop = false;
  video.playbackRate = 1;
  await new Promise((fait) => { video.addEventListener("seeked", fait, { once: true }); aller(depart); });
  const appareil = new MediaRecorder(ecran.captureStream(), { mimeType: format, videoBitsPerSecond: 8e6 });
  appareil.ondataavailable = (e) => morceaux.push(e.data);
  let garder = true;
  enregistrement = { abandonner: () => { garder = false; finir(); } };
  document.body.classList.add("occupe");
  bouton.classList.add("arret");
  bouton.innerHTML = ICONES.arret;
  $("avis").textContent = `Préparation de l'extrait, ${Math.ceil(duree)} secondes…`;
  const surveiller = setInterval(() => { if (video.ended || imageDe(video.currentTime) >= arrivee - 1) finir(); }, 15);
  const finir = () => {
    clearInterval(surveiller);
    if (appareil.state !== "inactive") appareil.stop();
  };
  appareil.onstop = () => {
    video.pause();
    video.loop = true;
    video.playbackRate = vitesse;
    enregistrement = null;
    document.body.classList.remove("occupe");
    bouton.classList.remove("arret");
    bouton.innerHTML = ICONES.prendre;
    $("avis").textContent = garder ? "Extrait téléchargé." : "Extrait annulé.";
    if (!garder) return;
    const type = format.split(";")[0];
    enregistrer(new Blob(morceaux, { type }), `repere-${match.nom}-${match.joueur.numero}-${genre}-${Math.floor(debut / match.ips)}s.${type.split("/")[1]}`);
  };
  appareil.start();
  lire();
}

// Pendant l'enregistrement, seul le bouton d'arrêt répond : tout autre réglage finirait dans l'extrait.
for (const genre of ["click", "input"]) {
  document.addEventListener(genre, (e) => {
    if (!enregistrement || e.target.closest(".arret, footer")) return;
    e.preventDefault();
    e.stopPropagation();
  }, true);
}

/* ---------- Mise en place ---------- */

function boutonPassage(nom, contenu) {
  const bouton = creer("button");
  bouton.append(...contenu);
  bouton.dataset.passage = nom;
  bouton.onclick = () => ouvrir(nom);
  return bouton;
}

function ongletSport(sport) {
  const bouton = creer("button", SPORTS[sport].nom);
  bouton.dataset.sport = sport;
  bouton.onclick = () => ouvrir(duSport(sport)[0]);
  return bouton;
}

/** Les passages d'un même sport, sous le nom du joueur. */
function choixPassage(sport, choisi) {
  const noms = duSport(sport);
  if (noms.length < 2) return [];
  return noms.map((nom) => {
    const bouton = boutonPassage(nom, [PASSAGES[nom].type]);
    bouton.setAttribute("aria-pressed", nom === choisi);
    return bouton;
  });
}

function vignette(nom) {
  const dessin = new Image(), adresses = MATCHS.map((adresse) => `${adresse}${nom}/vignette.webp`);
  dessin.alt = "";
  dessin.onerror = () => { if (adresses.length) dessin.src = adresses.shift(); };
  dessin.src = adresses.shift();
  const { sport, type } = PASSAGES[nom], legende = creer("span", SPORTS[sport].nom);
  legende.append(creer("small", type));
  const bouton = boutonPassage(nom, [dessin, legende]);
  bouton.style.setProperty("--c", SPORTS[sport].couleur);
  bouton.addEventListener("click", () => scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }));
  return bouton;
}

$("lecture").innerHTML = ICONES.lire;
$("onglets").replaceChildren(...Object.keys(SPORTS).filter((sport) => duSport(sport).length).map(ongletSport));
$("vignettes").replaceChildren(...Object.keys(PASSAGES).map(vignette));
$("couleurs").append(...Object.entries(COULEURS).map(([nom, valeur]) => {
  const ligne = creer("label"), choix = creer("input");
  Object.assign(choix, { type: "radio", name: "couleur", checked: valeur === couleur, title: nom });
  choix.setAttribute("aria-label", nom);
  choix.style.setProperty("--c", valeur);
  choix.onchange = () => { couleur = valeur; if (match) dessiner(numero); };
  ligne.append(choix);
  return ligne;
}));
const demandee = location.hash.slice(1);
ouvrir(PASSAGES[demandee] ? demandee : Object.keys(PASSAGES)[0]);
