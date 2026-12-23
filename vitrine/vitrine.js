/* Vitrine : quatre matchs déjà calculés. Le navigateur pose l'habillage sur la vidéo isolée,
   avec les mêmes dessins et les mêmes places que le programme (scripts/exporter_vitrine.py). */
"use strict";

const $ = (id) => document.getElementById(id);
/* Les matchs peuvent être hébergés ailleurs que la page. La deuxième adresse sert si la première échoue. */
const MATCHS = window.ADRESSES_MATCHS || ["matchs/"];
const SPORTS = {
  football: { nom: "Football", titre: "Football", note: "Contrôlé avec les positions publiées avec la vidéo : le bon joueur est suivi sur les 300 images." },
  basketball: { nom: "Basketball", titre: "Basketball", note: "Contrôlé avec les positions publiées avec la vidéo : le bon joueur est suivi sur les 288 images." },
  handball: { nom: "Handball", titre: "Handball", note: "Contrôlé avec les positions publiées avec la vidéo : le bon joueur est suivi sur les 360 images. Passage facile, car il reste loin des autres." },
  rugby: { nom: "Rugby", titre: "Rugby", note: "Contrôlé à l'œil seulement. Les réglages ont été mis au point sur cette vidéo : elle ne prouve pas que le programme réussit sur un autre match." },
};
const ORANGE = "rgb(247,127,0)"; // celui d'etiquette.py
const APLATISSEMENT = 0.3;       // cercle au sol vu de biais
const RAYONS = { joueur: 0.28, zone: 2, voisin: 0.16 }; // en hauteurs de joueur
const ICONES = {
  lire: '<svg width="16" height="18" viewBox="0 0 16 18" aria-hidden="true"><path d="M1 0l15 9L1 18z" fill="currentColor"/></svg>',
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
const dejaCharges = {};

/* ---------- Chargement ---------- */

async function recuperer(nom, fichier) {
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
  document.querySelectorAll("#sports button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.sport === nom));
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
  coches ??= Object.fromEntries(match.elements.map((e) => [e.cle, e.actif]));
  cases();
  chiffres();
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

function montrerTemps(n) {
  numero = n;
  const minute = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  $("position").value = n;
  $("position").setAttribute("aria-valuetext", minute(n / match.ips));
  $("temps").textContent = `${minute(n / match.ips)} / ${minute(match.images / match.ips)}`;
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
  auSol.strokeStyle = ORANGE;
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
  if (coches.bandeau && n < bandeau.duree) {
    poser(bandeau.dessin, ...bandeau.place, 1, progression(Math.min(n + 1, bandeau.duree - n) / bandeau.mouvement));
  }
  if (coches.bilan && n >= bilan.debut) poser(bilan.dessin, ...bilan.place, 1, progression((n + 1 - bilan.debut) / bilan.mouvement));
  // Le panneau attend la fin de la présentation et s'arrête au bilan, s'ils sont affichés.
  const debut = coches.bandeau ? bandeau.duree : 0, fin = coches.bilan ? bilan.debut : match.images;
  const panneau = direct[[coches.temps_ecran, coches.joueurs_autour, coches.reapparitions].map(Number).join("")];
  if (panneau && n >= debut && n < fin && panneau.dessins[n] >= 0) {
    poser(panneau.dessins[n], ...panneau.place, panneau.forces[n], progression(Math.min(n + 1 - debut, fin - n) / panneau.mouvement));
  }
  if (coches.etiquette && match.etiquette[n]) {
    const [rang, x, y, milieu, tete] = match.etiquette[n], bas = y + match.dessins[rang][3];
    if (tete > bas) {
      ctx.fillStyle = ORANGE;
      ctx.fillRect(milieu - 1, bas, 2, tete - bas);
    }
    poser(rang, x, y);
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
  $("cases").replaceChildren(...match.elements.map(({ cle, texte }) => {
    const ligne = document.createElement("label"), boite = document.createElement("input");
    boite.type = "checkbox";
    boite.checked = coches[cle];
    boite.dataset.cle = cle;
    boite.onchange = () => { coches[cle] = boite.checked; dessiner(numero); };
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

function chiffres() {
  const secondes = (s) => `${s.toFixed(1).replace(".", ",")} s`;
  const { visible, total, a_verifier } = match.stats, { titre, note } = SPORTS[match.nom];
  $("nom-match").textContent = titre;
  $("note").textContent = note;
  ecran.setAttribute("aria-label", `${titre} : vidéo où un seul joueur est en lumière`);
  $("chiffres").replaceChildren(...[["durée du passage", secondes(total)], ["joueur à l'écran", secondes(visible)], ["à vérifier", secondes(a_verifier)]].map(([nom, valeur]) => {
    const bloc = document.createElement("div"), dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = nom;
    dd.textContent = valeur;
    bloc.append(dt, dd);
    return bloc;
  }));
}

$("lecture").innerHTML = ICONES.lire;
$("sports").replaceChildren(...Object.entries(SPORTS).map(([cle, { nom }]) => {
  const bouton = document.createElement("button");
  bouton.textContent = nom;
  bouton.dataset.sport = cle;
  bouton.onclick = () => ouvrir(cle);
  return bouton;
}));
ouvrir(SPORTS[location.hash.slice(1)] ? location.hash.slice(1) : "football");
