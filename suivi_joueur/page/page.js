"use strict";
const $ = (id) => document.getElementById(id);
const echapper = (texte) => String(texte ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const secondes = (s) => `${s.toFixed(1).replace(".", ",")} s`;
const minute = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const LETTRES = "ABCDEFGH";
const SPORTS = [["football", "Football"], ["basketball", "Basketball"], ["handball", "Handball"], ["rugby", "Rugby"]];
const COINS = { football: "bas_gauche", rugby: "bas_gauche", basketball: "bas_droite", handball: "bas_droite" };
const COULEURS = { football: "#1d3f94", basketball: "#0f6b57", handball: "#8a4b12", rugby: "#2c5f2e" };
const MOMENTS = {
  verifier: ["À vérifier", "var(--doute)"], entoure: ["3 joueurs ou plus autour", "var(--autour)"],
  seul: ["Personne autour de lui", "var(--vu)"], absent: ["Hors de l'image ou perdu", "var(--gris)"],
};
const ICONES = {
  prendre: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>',
  lire: '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M4 2l12 7-12 7z" fill="currentColor"/></svg>',
  pause: '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M3 2h4v14H3zM11 2h4v14h-4z" fill="currentColor"/></svg>',
};
const ETATS = { extrait: "Passage à choisir", choisir: "Joueur à choisir", suivi: "Calcul en cours", verifier: "À vérifier", rendu: "Calcul en cours", pret: "Vidéo prête" };
const TITRES = {
  accueil: ["Quelle vidéo voulez-vous regarder ?", "Déposez un match, puis gardez le passage qui vous intéresse."],
  extrait: ["Quel passage voulez-vous garder ?", "Choisissez un moment sans changement de caméra. Plus il est court, plus le calcul est rapide."],
  choisir: ["Quel joueur voulez-vous suivre ?", "Mettez la vidéo sur un moment où il est bien visible, puis cliquez sur lui."],
  verifier: ["Est-ce toujours lui ?", "Quand le programme hésite, il préfère demander plutôt que deviner."],
  habiller: ["Que voulez-vous afficher ?", "Gardez seulement ce qui vous sert : la vidéo reste plus facile à regarder."],
  recuperer: ["Ses passages sont prêts", "Le joueur reste en lumière, le reste du match passe dans l'ombre."],
};
const video = $("video");

let match = null;          // état reçu du serveur
let ecran = "accueil";
let numero = 0;            // image affichée
let joueurs = [];          // joueurs cliquables sur cette image
let detection = null;      // joueurs détectés sur l'image à l'étape « Choisir », même mal vus, et confiance demandée par sport
let cible = null;          // joueur choisi : { image, boite }
let saisie = { sport: "football", nom: "", numero: "", equipe: "", poste: "", competition: "", coin: "bas_gauche", contour: true };
let candidat = 0;          // candidat montré en grand pendant une question
let arretA = null;         // image où la lecture s'arrête
let sansRepondre = false;
let montrerSoiMeme = false; // l'utilisateur cherche lui-même le joueur dans l'image  // l'utilisateur a choisi de laisser les questions ouvertes
let enPassages = true;     // écran 3 : sauter les moments sans le joueur
let demande = 0;           // seule la dernière recherche de joueurs compte
let attente = 0;

/* ---------- Échanges avec le programme ---------- */

const adresse = (suite = "") => `api/matchs/${match.id}${suite}`;
const portrait = (vue) => adresse(`/vignette.jpg?n=${vue.image}&b=${vue.boite.map((v) => v.toFixed(1)).join(",")}`);

async function appeler(chemin, corps) {
  const reponse = await fetch(chemin, corps === undefined ? {} : { method: "POST", headers: { "X-Page": "1" }, body: JSON.stringify(corps) });
  const contenu = await reponse.json().catch(() => ({}));
  if (!reponse.ok) throw new Error(contenu.erreur || "Le programme ne répond pas.");
  return contenu;
}

function signaler(message) {
  $("erreur").textContent = message || "";
  $("erreur").hidden = !message;
}

/** Exécute une action et affiche son erreur au lieu de la perdre. */
async function tenter(action) {
  signaler("");
  try {
    await action();
  } catch (erreur) {
    signaler(erreur instanceof TypeError ? "Le programme ne répond plus. Vérifiez qu'il est toujours lancé." : erreur.message);
  }
}

let occupe = false;

/** Demande une action au programme. Un second clic pendant l'attente ne compte pas. */
async function agir(action, corps = {}) {
  if (occupe) return;
  occupe = true;
  document.body.classList.add("occupe");
  await tenter(async () => recevoir(await appeler(adresse(`/${action}`), corps)));
  occupe = false;
  document.body.classList.remove("occupe");
}

/* ---------- Navigation ---------- */

const ECRAN_DE = { extrait: "extrait", choisir: "choisir", suivi: "choisir", verifier: "verifier", rendu: "verifier", pret: "recuperer" };

function recevoir(etat, garderEcran = false) {
  const avant = match && match.id === etat.id ? match.phase : null;
  match = etat;
  history.replaceState(null, "", `#${match.id}`);
  if (etat.joueur && avant === null) Object.assign(saisie, etat.joueur, { sport: etat.sport, contour: etat.contour });
  signaler(etat.erreur);
  if (!(garderEcran && avant === etat.phase)) aller(ECRAN_DE[etat.phase], avant !== etat.phase);
  surveiller();
}

function surveiller() {
  clearTimeout(attente);
  const enCalcul = match && ["suivi", "rendu"].includes(match.phase);
  $("attente").hidden = !enCalcul;
  if (!enCalcul) return;
  const { texte, part } = match.progression;
  if ($("attente-texte").textContent !== texte) $("attente-texte").textContent = texte;
  $("attente-part").style.width = `${Math.round(part * 100)}%`;
  $("attente-note").textContent = "Cela peut prendre plusieurs minutes. Vous pouvez laisser la page ouverte et revenir.";
  attente = setTimeout(async () => {
    try {
      const etat = await appeler(adresse());
      if (match && etat.id === match.id) recevoir(etat, true);
    } catch {
      signaler("Le programme ne répond plus. Vérifiez qu'il est toujours lancé.");
      attente = setTimeout(surveiller, 4000);
    }
  }, 1000);
}

function titrer(nom) {
  [$("titre").textContent, $("sous-titre").textContent] = TITRES[nom];
}

function aller(nouvel, avecFocus = true) {
  const change = nouvel !== ecran;
  ecran = nouvel;
  pause();
  titrer(ecran);
  const surVideo = ["choisir", "verifier", "recuperer"].includes(ecran);
  $("accueil").hidden = surVideo;
  $("travail").hidden = !surVideo;
  document.body.dataset.ecran = ecran;
  colorer();
  for (const id of ["resultats", "heros", "modes"]) $(id).hidden = ecran !== "recuperer";
  $("apercu-bandeau").hidden = ecran !== "choisir";
  $("image").hidden = true;
  $("cherche").hidden = true;
  montrerJoueurs([]);
  dessinerEtapes();
  if (ecran === "accueil") accueil();
  if (ecran === "extrait") choisirExtrait();
  if (surVideo) {
    const { largeur, hauteur, images } = match.extrait;
    $("scene").style.aspectRatio = ecran === "recuperer" ? "16/9" : `${largeur}/${hauteur}`;
    $("position").max = images - 1;
    charger(ecran === "recuperer" ? "joueur_isole.mp4" : "extrait.mp4");
    dessinerBandes();
    ({ choisir: ecranChoisir, verifier: ecranVerifier, recuperer: ecranRecuperer })[ecran]();
  }
  if (ecran !== "verifier") sansRepondre = false;
  if (change && avecFocus) {
    $("titre").focus({ preventScroll: true });
    scrollTo(0, 0);
  }
}

/** La page prend la couleur du sport choisi. */
function colorer() {
  const sport = ecran === "choisir" ? saisie.sport : match?.sport;
  document.documentElement.style.setProperty("--champ", COULEURS[sport] || COULEURS.football);
}

function dessinerEtapes() {
  const rang = match ? { extrait: 0, choisir: 1, suivi: 1, verifier: 2, rendu: 2, pret: 3 }[match.phase] : 0;
  $("etapes").hidden = !match;
  $("etapes").innerHTML = [["extrait", "Vidéo"], ["choisir", "Choisir"], ["verifier", "Vérifier"], ["recuperer", "Récupérer"]]
    .map(([nom, texte], i) => `<button data-ecran="${nom}" ${nom === ecran ? 'aria-current="step"' : ""} ${i > rang || (match && ["suivi", "rendu"].includes(match.phase)) ? "disabled" : ""}>${texte}</button>`).join("");
}
$("etapes").onclick = (e) => e.target.dataset.ecran && aller(e.target.dataset.ecran);

/* ---------- Déposer une vidéo, choisir l'extrait ---------- */

async function accueil() {
  $("accueil").innerHTML = `<div class="depot" id="depot"><strong>Déposez votre vidéo ici</strong><span>ou cliquez pour la choisir sur votre ordinateur</span><input type="file" id="fichier" accept="video/*,.mkv,.avi" aria-label="Choisir une vidéo"></div>
    <section id="anciens" hidden><h2>Vos matchs</h2><ul class="matchs" id="matchs"></ul></section>
    <p class="gris">Les vidéos restent sur la machine où tourne le programme. Demandez l'accord des personnes filmées avant de partager une vidéo, surtout si elles sont mineures.</p>`;
  const depot = $("depot");
  $("fichier").onchange = (e) => e.target.files[0] && envoyer(e.target.files[0]);
  depot.ondragover = (e) => { e.preventDefault(); depot.classList.add("dessus"); };
  depot.ondragleave = () => depot.classList.remove("dessus");
  depot.ondrop = (e) => { e.preventDefault(); depot.classList.remove("dessus"); if (e.dataTransfer.files[0]) envoyer(e.dataTransfer.files[0]); };
  await tenter(async () => {
    const { matchs } = await appeler("api/matchs");
    if (ecran !== "accueil" || !matchs.length || !$("anciens")) return;
    $("anciens").hidden = false;
    $("matchs").innerHTML = matchs.map((m) => {
      const sport = SPORTS.find(([cle]) => cle === m.sport)?.[1], joueur = m.joueur?.nom || (m.joueur?.numero && `N° ${m.joueur.numero}`);
      return `<li style="--c:${COULEURS[m.sport] || "#555d69"}"><a href="#${m.id}"><span class="vue"><img src="api/matchs/${m.id}/affiche.jpg" alt="" loading="lazy"><b>${echapper(sport || "Sport à choisir")}</b></span>${echapper(joueur || m.nom)}</a>
        <p class="gris">${echapper(joueur ? m.nom : ETATS[m.phase])}</p><button class="lien" data-supprimer="${m.id}">Supprimer</button></li>`;
    }).join("");
  });
}

$("accueil").addEventListener("click", (e) => {
  const bouton = e.target.closest("[data-supprimer]");
  if (!bouton) return;
  if (bouton.dataset.sur) return tenter(async () => { await appeler(`api/matchs/${bouton.dataset.supprimer}/supprimer`, {}); accueil(); });
  bouton.dataset.sur = "1";
  bouton.textContent = "Supprimer pour de bon ?";
});

function envoyer(fichier) {
  signaler("");
  $("depot").innerHTML = `<strong>Envoi de la vidéo</strong><div class="jauge"><i id="envoi"></i></div><span>${echapper(fichier.name)}</span>`;
  const requete = new XMLHttpRequest(); // fetch ne dit pas où en est l'envoi
  requete.open("POST", `api/matchs?nom=${encodeURIComponent(fichier.name)}`);
  requete.setRequestHeader("X-Page", "1");
  requete.upload.onprogress = (e) => { $("envoi").style.width = `${(100 * e.loaded) / e.total}%`; };
  requete.onerror = () => { accueil(); signaler("L'envoi a échoué. Vérifiez que le programme est toujours lancé."); };
  requete.onload = () => {
    let contenu = {};
    try { contenu = JSON.parse(requete.responseText); } catch { /* le message par défaut suffit */ }
    if (requete.status === 200) { reinitialiser(); recevoir(contenu); }
    else accueil().then(() => signaler(contenu.erreur || "L'envoi a échoué."));
  };
  requete.send(fichier);
}

function choisirExtrait() {
  const total = match.source.duree;
  const debut = match.extrait?.debut ?? 0;
  const duree = Math.min(total, match.extrait?.duree ?? 20);
  $("accueil").innerHTML = `<div class="decoupe"><img id="vue-source" alt="Image au début du passage"><div style="display:grid;gap:18px">
    <div><h2 style="font-size:27px">${echapper(match.nom)}</h2><p class="gris">Durée totale : ${minute(total)}</p></div>
    <div><label for="debut">Début du passage : <output id="debut-texte"></output></label><input id="debut" type="range" min="0" max="${Math.max(0, total - 1).toFixed(1)}" step="0.1" value="${debut}" style="width:100%"></div>
    <div><label for="duree">Durée : <output id="duree-texte"></output></label><input id="duree" type="range" min="2" max="${Math.min(60, Math.max(2, total)).toFixed(1)}" step="0.5" value="${duree}" style="width:100%"></div>
    <p class="gris">Le nom d'un joueur ou son équipe se saisissent à l'étape suivante.</p>
    <button class="premier" id="garder">Garder ce passage</button></div></div>`;
  let minuterie = 0;
  const montrer = () => {
    const d = Number($("debut").value);
    $("debut-texte").textContent = minute(d);
    $("duree-texte").textContent = secondes(Math.min(Number($("duree").value), total - d));
    clearTimeout(minuterie);
    minuterie = setTimeout(() => { if ($("vue-source")) $("vue-source").src = adresse(`/source.jpg?t=${d}`); }, 150);
  };
  $("debut").oninput = $("duree").oninput = montrer;
  montrer();
  $("garder").onclick = async (e) => {
    e.target.disabled = true;
    e.target.textContent = "Préparation du passage…";
    cible = null;
    numero = 0;
    await agir("extrait", { debut: Number($("debut").value), duree: Number($("duree").value) });
    if (ecran === "extrait" && $("garder")) { $("garder").disabled = false; $("garder").textContent = "Garder ce passage"; }
  };
}

/* ---------- Lecteur ---------- */

const ips = () => match.extrait.ips;
let fichierCharge = "";

function charger(nom) {
  // La version change quand la vidéo est refaite : sinon le navigateur garderait l'ancienne.
  const lien = adresse(`/${nom}?v=${match.phase}-${match.nb_reponses}-${match.extrait.debut}-${match.extrait.images}-${JSON.stringify(match.joueur || {}).length}`);
  if (fichierCharge !== lien) { fichierCharge = lien; video.src = lien; }
  $("temps").textContent = "";
}

function afficher(n) {
  numero = Math.max(0, Math.min(match.extrait.images - 1, Math.round(n)));
  $("position").value = numero;
  $("position").setAttribute("aria-valuetext", minute(numero / ips()));
  $("temps").textContent = `${minute(numero / ips())} / ${minute(match.extrait.images / ips())}`;
  $("tete").style.left = `${(100 * (numero + 0.5)) / match.extrait.images}%`;
  document.querySelectorAll("#liste [data-debut]").forEach((b) => {
    if (numero >= Number(b.dataset.debut) && numero < Number(b.dataset.fin)) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  });
}

/** Va à une image précise. Le milieu de l'image évite les erreurs d'arrondi du navigateur. */
function placer(n) {
  afficher(n);
  video.currentTime = (numero + 0.5) / ips();
}

function lire(jusque = null) {
  arretA = jusque;
  $("image").hidden = true;
  montrerJoueurs([]);
  video.play().catch(() => pause());
}

function pause() {
  arretA = null;
  video.pause();
}

const icone = () => { $("lecture").innerHTML = video.paused ? ICONES.lire : ICONES.pause; $("lecture").setAttribute("aria-label", video.paused ? "Lire" : "Pause"); };
video.onplay = () => { icone(); requestAnimationFrame(suivre); };
video.onemptied = () => icone(); // changer de vidéo pendant la lecture n'envoie pas toujours « pause »
video.onpause = () => {
  icone();
  if (ecran === "choisir") chercher();
  else if (ecran === "verifier" && montrerSoiMeme && arretA === null) montrerSuivis(Math.max(0, Math.floor(video.currentTime * ips())));
};
video.onended = () => { if (ecran === "recuperer") { placer(prochain(0)); lire(); } };

function suivre() {
  if (video.paused || !match?.extrait) return;
  afficher(Math.floor(video.currentTime * ips()));
  if (arretA !== null && numero >= arretA) {
    const fin = arretA;
    pause();
    if (ecran === "verifier") montrerCandidat(candidat); else placer(fin);
    return;
  }
  if (ecran === "recuperer" && enPassages) {
    const suivant = prochain(numero);
    if (suivant !== numero) placer(suivant);
  }
  requestAnimationFrame(suivre);
}

/** Première image, à partir de n, qui appartient à un passage gardé. */
function prochain(n) {
  if (!enPassages) return n;
  const gardes = match.bilan.passages.filter((_, i) => !match.retires.includes(i));
  if (!gardes.length || gardes.some(([a, b]) => n >= a && n <= b)) return n;
  return (gardes.find(([a]) => a > n) || gardes[0])[0];
}

$("lecture").onclick = () => {
  if (!video.paused) return pause();
  if (numero >= match.extrait.images - 2) placer(0);
  lire();
};
$("position").oninput = (e) => { if (!video.paused) pause(); $("image").hidden = true; montrerJoueurs([]); placer(Number(e.target.value)); };
$("position").onchange = () => { if (ecran === "choisir") chercher(); else if (ecran === "verifier" && montrerSoiMeme) montrerSuivis(numero); };
$("vitesse").onclick = () => {
  video.playbackRate = { 1: 2, 2: 0.5, 0.5: 1 }[video.playbackRate] || 1;
  $("vitesse").textContent = `${String(video.playbackRate).replace(".", ",")}×`;
};
$("arreter").onclick = () => agir("arreter");

/** Joueur désigné par un point de l'image : quand deux cadres se couvrent, celui dont le centre est le plus proche, comme dans le programme. */
function sousLePoint(e) {
  const { largeur, hauteur } = match.extrait, cadre = $("scene").getBoundingClientRect();
  const x = ((e.clientX - cadre.left) / cadre.width) * largeur, y = ((e.clientY - cadre.top) / cadre.height) * hauteur;
  const loin = ({ boite: [x1, y1, x2, y2] }) => Math.hypot((x1 + x2) / 2 - x, (y1 + y2) / 2 - y);
  const dessous = joueurs.filter(({ boite: [x1, y1, x2, y2] }) => x >= x1 && x <= x2 && y >= y1 && y <= y2);
  return dessous.sort((a, b) => loin(a) - loin(b))[0];
}
$("cadres").onpointermove = $("cadres").onpointerleave = (e) => {
  const vise = e.type === "pointermove" ? joueurs.indexOf(sousLePoint(e)) : -1;
  [...$("cadres").children].forEach((bouton, rang) => bouton.classList.toggle("vise", rang === vise));
};

function montrerJoueurs(liste, habiller = () => ({})) {
  joueurs = liste;
  const { largeur, hauteur } = match?.extrait || {};
  $("cadres").replaceChildren(...liste.map((vue, rang) => {
    const [x1, y1, x2, y2] = vue.boite;
    const bouton = document.createElement("button");
    const { classe = "", lettre = "", nom = `Joueur ${rang + 1}` } = habiller(vue, rang);
    bouton.className = classe;
    bouton.setAttribute("aria-label", nom);
    if (lettre) bouton.innerHTML = `<b>${lettre}</b>`;
    bouton.style.cssText = `left:${(100 * x1) / largeur}%;top:${(100 * y1) / hauteur}%;width:${(100 * (x2 - x1)) / largeur}%;height:${(100 * (y2 - y1)) / hauteur}%;z-index:${Math.round(y2) + (["choisi", "candidat"].includes(classe) ? 4000 : 0)}`;
    bouton.onclick = (e) => {
      const choisi = (e.detail && sousLePoint(e)) || vue; // au clavier, il n'y a pas de point
      return ecran === "choisir" ? viser(choisi) : repondre(choisi);
    };
    return bouton;
  }));
}

/** Affiche l'image exacte que le programme analyse. Les cadres attendent qu'elle soit là. */
async function montrerImage(n) {
  $("image").src = adresse(`/image.jpg?n=${n}`);
  await $("image").decode().then(() => { $("image").hidden = !video.paused; }, () => {});
}

/** Les trois bandes quand le suivi est fait. Avant, une seule ligne de temps, avec les questions. */
function dessinerBandes() {
  const total = match.extrait.images, bandes = ecran === "recuperer" ? match.bilan.bandes : {};
  $("bandes").classList.toggle("simple", ecran !== "recuperer");
  $("autour").hidden = $("nom-autour").hidden = !bandes.autour?.length;
  $("bandes").style.setProperty("--lignes", ecran !== "recuperer" ? 1 : bandes.autour.length ? 3 : 2);
  for (const cle of ["visible", "douteuse", "autour"]) {
    $(cle).innerHTML = (bandes[cle] || []).map(([debut, fin, valeur]) =>
      `<b style="left:${(100 * debut) / total}%;width:${(100 * (fin - debut)) / total}%;height:${cle === "autour" ? [12, 50, 100][valeur] : 100}%"></b>`).join("");
  }
  $("reperes").innerHTML = ecran === "verifier" && !sansRepondre ? (match.questions || []).map((q) => `<span style="left:${(100 * q.candidats[0].vue.image) / total}%">?</span>`).join("") : "";
}

/* ---------- Étape 1 : choisir ---------- */

function ecranChoisir() {
  detection = null;
  $("panneau").innerHTML = `<div id="qui"></div>
    <p class="gris" id="mal-vus" hidden>Cadre en pointillé : joueur collé à un autre, au bord de l'image ou mal vu. Le suivi est plus sûr si vous le choisissez à un moment où il est seul et entier.</p>
    <div><label for="sport">Sport</label><select id="sport">${SPORTS.map(([cle, nom]) => `<option value="${cle}">${nom}</option>`).join("")}</select></div>
    <div class="deux"><div><label for="nom">Nom</label><input type="text" id="nom" maxlength="40" autocomplete="off"></div><div><label for="numero">Numéro</label><input type="text" id="numero" maxlength="3" inputmode="numeric" autocomplete="off"></div></div>
    <div class="moities"><div><label for="equipe">Équipe</label><input type="text" id="equipe" maxlength="40" autocomplete="off"></div><div><label for="poste">Poste</label><input type="text" id="poste" maxlength="40" autocomplete="off"></div></div>
    <div><label for="competition">Compétition</label><input type="text" id="competition" maxlength="60" autocomplete="off"></div>
    <fieldset><legend>Place du bandeau</legend><div class="choix"><label><input type="radio" name="coin" id="coin-g" value="bas_gauche"><span>À gauche</span></label><label><input type="radio" name="coin" id="coin-d" value="bas_droite"><span>À droite</span></label></div></fieldset>
    <label class="case"><input type="checkbox" id="contour"><span>Détourer le joueur précisément<br><span class="gris">Plus beau, mais plus long sans carte graphique.</span></span></label>
    <button class="premier" id="lancer">Suivre ce joueur</button>`;
  for (const cle of ["sport", "nom", "numero", "equipe", "poste", "competition"]) {
    $(cle).value = saisie[cle] ?? "";
    $(cle).oninput = (e) => {
      saisie[cle] = e.target.value;
      if (cle === "sport") { saisie.coin = COINS[saisie.sport]; cocherCoin(); colorer(); if (detection && video.paused) encadrer(); }
      bandeau();
    };
  }
  const cocherCoin = () => { $(saisie.coin === "bas_droite" ? "coin-d" : "coin-g").checked = true; };
  cocherCoin();
  document.querySelectorAll("[name=coin]").forEach((r) => { r.onchange = () => { saisie.coin = r.value; bandeau(); }; });
  $("contour").checked = saisie.contour;
  $("contour").onchange = (e) => { saisie.contour = e.target.checked; };
  $("lancer").onclick = () => {
    const { sport, contour, ...joueur } = saisie;
    const [x1, y1, x2, y2] = cible.boite;
    agir("suivre", { sport, contour, joueur, image: cible.image, point: [(x1 + x2) / 2, (y1 + y2) / 2] });
  };
  bandeau();
  presenter();
  placer(cible?.image ?? match.cible?.image ?? numero);
  if (match.phase !== "suivi") chercher();
}

function presenter() {
  $("lancer").disabled = !cible;
  $("qui").className = "qui";
  $("qui").innerHTML = cible
    ? `<img src="${portrait(cible)}" alt="Joueur choisi"><div><h2>${echapper(saisie.nom || (saisie.numero ? `N° ${saisie.numero}` : "Joueur choisi"))}</h2><p class="gris">Choisi à ${minute(cible.image / ips())}. Cliquez sur un autre joueur pour changer.</p>${cible.degage === false ? `<p class="conseil">Ce moment est risqué : il est collé à un autre joueur ou au bord de l'image. Allez à un moment où il reste seul quelques secondes, puis cliquez sur lui. Il sera suivi aussi avant ce moment.</p>` : ""}</div>`
    : `<div><h2>Aucun joueur choisi</h2><p class="gris">Cliquez sur un cadre blanc dans l'image.</p></div>`;
}

async function chercher() {
  const n = numero, moi = ++demande;
  $("cherche").hidden = false;
  await tenter(async () => {
    const [trouves] = await Promise.all([appeler(adresse(`/joueurs?n=${n}`)), montrerImage(n)]);
    if (moi !== demande || ecran !== "choisir" || !video.paused) return;
    detection = { ...trouves, image: n };
    encadrer();
    if (!joueurs.length) signaler("Aucun joueur trouvé sur cette image. Avancez un peu la vidéo.");
  });
  if (moi === demande) $("cherche").hidden = true;
}

const memeVue = (a, b) => a && b && a.image === b.image && a.boite.every((v, i) => Math.abs(v - b.boite[i]) < 1);

/** Encadre les joueurs que le programme saura suivre dans ce sport. Ceux qu'il voit mal ont un cadre en pointillé. */
function encadrer() {
  const minimum = detection.seuils[saisie.sport] ?? detection.sur, malVu = (vue) => vue.confiance < detection.sur || !vue.degage;
  if (cible?.confiance < minimum) { cible = null; presenter(); } // le sport a changé : ce joueur ne serait plus suivi
  if (detection.image !== numero) return;
  montrerJoueurs(detection.joueurs.filter((vue) => vue.confiance >= minimum), (vue, rang) => ({
    classe: memeVue(vue, cible) ? "choisi" : malVu(vue) ? "mal-vu" : "",
    nom: memeVue(vue, cible) ? "Joueur choisi" : `Joueur ${rang + 1}${malVu(vue) ? ", à choisir plutôt à un autre moment" : ""}`,
  }));
  $("mal-vus").hidden = !joueurs.some(malVu);
}

function viser(vue) {
  cible = vue;
  encadrer();
  presenter();
}

function bandeau() {
  const { nom, numero: n, equipe, poste, competition, coin } = saisie;
  // Mêmes règles que bandeau.py : sans nom, l'équipe sert de titre.
  const [titre = "", ...infos] = [nom, equipe, poste, competition].filter(Boolean);
  const detail = infos.join(" · ");
  const boite = $("apercu-bandeau");
  boite.hidden = ecran !== "choisir" || !(nom || n);
  boite.className = coin === "bas_droite" ? "droite" : "";
  boite.innerHTML = `${n ? `<div class="n">${echapper(n)}</div>` : ""}<div class="t"><b>${echapper(titre)}</b>${detail ? `<i>${echapper(detail)}</i>` : ""}</div>`;
  if (cible) presenter();
}

/* ---------- Étape 2 : vérifier ---------- */

const nomJoueur = () => match.joueur?.nom || (match.joueur?.numero ? `le n° ${match.joueur.numero}` : "le joueur");
const RAISONS = {
  absence: "Le programme l'a ensuite perdu.",
  retour: "Le programme pense l'avoir retrouvé, sans en être sûr.",
  contact: "Il a ensuite touché un autre joueur qui lui ressemble.",
};

function ecranVerifier() {
  const questions = sansRepondre ? [] : match.questions || [], panneau = $("panneau"), faites = match.nb_reponses;
  const annuler = faites ? '<button class="second" id="annuler">Annuler ma dernière réponse</button>' : "";
  candidat = 0;
  montrerSoiMeme = false;
  dessinerBandes();
  titrer(questions.length ? "verifier" : "habiller");
  if (!questions.length) {
    const reste = (match.questions || []).length;
    const [titre, texte] = reste ? ["Prêt à créer la vidéo", `Il reste ${reste} question${reste > 1 ? "s" : ""} sans réponse. Dans le doute, le programme préfère perdre le joueur que se tromper.`]
      : faites ? ["Merci, tout est vérifié", "Vos réponses sont prises en compte."] : ["Aucun doute à vérifier", "Le programme n'a rien à vous demander."];
    panneau.innerHTML = `<h2>${titre}</h2><p>${texte}</p>${reste ? '<button class="second" id="reprendre">Revenir aux questions</button>' : ""}${perdus()}${affichages()}<button class="premier" id="creer">${match.phase === "pret" ? "Refaire la vidéo" : "Créer la vidéo"}</button>${annuler}`;
    if (reste) $("reprendre").onclick = () => { sansRepondre = false; ecranVerifier(); };
    demande++;
    $("image").hidden = true;
    montrerJoueurs([]);
    placer(match.cible.image);
    panneau.querySelectorAll("[data-absence]").forEach((b) => {
      b.onclick = () => {
        const [debut, fin] = match.absences[Number(b.dataset.absence)];
        montrerSoiMeme = true;
        panneau.querySelectorAll("[data-absence]").forEach((autre) => autre.setAttribute("aria-pressed", autre === b));
        $("consigne").textContent = "Avancez ou reculez si besoin, puis cliquez sur lui dans l'image. S'il n'est pas là, il n'y a rien à faire.";
        pause();
        montrerSuivis(Math.round((debut + fin) / 2));
      };
    });
  } else {
    const q = questions[0];
    panneau.innerHTML = `<div><p class="gris">${questions.length > 1 ? `Encore ${questions.length} questions` : "Dernière question"}</p><h2>Où est ${echapper(nomJoueur())} ?</h2></div>
      <div class="qui"><img src="${portrait(q.reference)}" alt="Dernière vue sûre"><p class="gris">${q.debut < 0 ? "Le voici un peu plus tard. Était-il déjà là au début ?" : `Le voici à ${minute(q.reference.image / ips())}. ${RAISONS[q.genre]}`}</p></div>
      <div class="candidats">${q.candidats.map((c, i) => `<button data-rang="${i}"><img src="${portrait(c.vue)}" alt="">${LETTRES[i]}<small>à ${minute(c.vue.image / ips())}</small></button>`).join("")}</div>
      <div class="rang"><button class="second" id="aucun">Aucun d'eux</button><button class="second" id="revoir">Revoir l'action</button></div>
      <p class="gris">S'il est ailleurs sur l'image, cliquez directement sur lui.</p>
      <div class="rang"><button class="second" id="passer">Continuer sans répondre</button>${annuler}</div>`;
    panneau.querySelectorAll("[data-rang]").forEach((b) => {
      const rang = Number(b.dataset.rang);
      b.onclick = () => repondre(q.candidats[rang].vue);
      b.onpointerenter = b.onfocus = () => { if (rang !== candidat && video.paused) montrerCandidat(rang); };
    });
    $("aucun").onclick = () => repondre(null);
    $("revoir").onclick = () => {
      const fin = q.candidats[candidat].vue.image;
      placer(Math.max(0, q.debut - 1.5 * ips(), fin - 5 * ips()));
      lire(fin);
    };
    montrerCandidat(0);
  }
  if ($("creer")) $("creer").onclick = () => agir("rendre", { affichage: Object.fromEntries([...panneau.querySelectorAll("[data-affichage]")].map((c) => [c.dataset.affichage, c.checked])) });
  if ($("passer")) $("passer").onclick = () => { sansRepondre = true; ecranVerifier(); };
  if (faites) $("annuler").onclick = () => agir("annuler");
}

/** Moments sans le joueur : l'utilisateur peut le montrer s'il est pourtant à l'image. */
function perdus() {
  if (!match.absences?.length) return "";
  return `<div><p><strong>Moments sans lui</strong></p><p class="gris" id="consigne">S'il est pourtant à l'image, ouvrez le moment et montrez-le.</p>
    <div class="moments">${match.absences.map(([a, b], i) => `<button class="second" data-absence="${i}" aria-pressed="false">${minute(a / ips())} à ${minute(b / ips())}</button>`).join("")}</div></div>`;
}

/** Joueurs suivis sur une image, tous cliquables. */
async function montrerSuivis(n) {
  const moi = ++demande;
  placer(n);
  montrerJoueurs([]);
  const [{ joueurs: tous }] = await Promise.all([
    appeler(adresse(`/joueurs?suivis=1&n=${numero}`)).catch(() => ({ joueurs: [] })), montrerImage(numero)]);
  if (moi === demande && ecran === "verifier" && video.paused) montrerJoueurs(tous);
}

/** Cases à cocher de ce que la vidéo peut afficher. Le programme en donne la liste. */
function affichages() {
  if (!match.affichages?.length) return "";
  return `<fieldset><legend>À afficher sur la vidéo</legend><div class="cases">${match.affichages.map((a) => `<label class="case"><input type="checkbox" id="aff-${echapper(a.cle)}" data-affichage="${echapper(a.cle)}" ${a.actif ? "checked" : ""}><span>${echapper(a.texte)}${a.aide ? `<br><span class="gris">${echapper(a.aide).replace("« ", "«\u00a0").replace(" »", "\u00a0»")}</span>` : ""}</span></label>`).join("")}</div></fieldset>`;
}

async function montrerCandidat(rang) {
  const q = match.questions[0], n = q.candidats[rang].vue.image, moi = ++demande;
  candidat = rang;
  placer(n);
  montrerJoueurs([]);
  const [{ joueurs: tous }] = await Promise.all([
    appeler(adresse(`/joueurs?suivis=1&n=${n}`)).catch(() => ({ joueurs: [] })), montrerImage(n)]);
  if (moi !== demande || ecran !== "verifier" || !video.paused) return;
  montrerJoueurs(tous, (vue) => {
    const i = q.candidats.findIndex((c) => memeVue(c.vue, vue));
    return i < 0 ? {} : { classe: "candidat", lettre: LETTRES[i], nom: `Candidat ${LETTRES[i]}` };
  });
}

function repondre(vue) {
  if (montrerSoiMeme) return agir("repondre", { genre: "rappel", choix: vue });
  const { genre, debut, fin } = match.questions[0];
  agir("repondre", { genre, debut, fin, choix: vue });
}

/* ---------- Étape 3 : récupérer ---------- */

function ecranRecuperer() {
  const { passages, moments, visible, a_verifier } = match.bilan, j = match.joueur || {};
  const [titre = "Joueur suivi", ...infos] = [j.nom, j.equipe, j.poste, j.competition].filter(Boolean);
  $("heros").innerHTML = `${j.numero ? `<p id="grand">${echapper(j.numero)}</p>` : ""}<h2>${echapper(titre)}</h2><p>${echapper(infos.join(", "))}</p>
    <dl>${[["à l'écran", visible], ["à vérifier", a_verifier]].map(([nom, valeur]) => `<div><dt>${nom}</dt><dd>${secondes(valeur)}</dd></div>`).join("")}</dl>`;
  $("panneau").innerHTML = `<div><h2>Ses moments</h2><ol id="liste">${moments.map(({ genre, debut, fin }) => {
    const [texte, teinte] = MOMENTS[genre], quand = minute(debut / ips());
    return `<li><button data-debut="${debut}" data-fin="${fin}"><i style="background:${teinte}"></i><time>${quand}</time><span class="quoi">${texte}</span><span class="long">${secondes((fin - debut) / ips())}</span></button><a href="${adresse(`/moment.mp4?debut=${debut}&fin=${fin}`)}" download title="Télécharger cet extrait" aria-label="Télécharger l'extrait : ${texte}, ${quand}">${ICONES.prendre}</a></li>`;
  }).join("")}</ol></div>
    <div class="sans-papier"><h2>Son montage</h2><p class="gris"><b id="compte"></b>. Décochez un passage pour le retirer. Ceux de moins d'une seconde n'y sont pas.</p>
    <ul class="passages">${passages.map(([a, b], i) => `<li><input type="checkbox" data-rang="${i}" aria-label="Garder le passage ${i + 1}" ${match.retires.includes(i) ? "" : "checked"}><button data-debut="${a}" data-fin="${b + 1}"><span>${minute(a / ips())} à ${minute((b + 1) / ips())}</span><span class="long">${secondes((b - a + 1) / ips())}</span></button></li>`).join("")}</ul></div>`;
  $(enPassages ? "mode-p" : "mode-v").checked = true;
  $("panneau").querySelectorAll("[data-debut]").forEach((b) => {
    b.onclick = () => {
      if (b.closest("#liste")) { enPassages = false; $("mode-v").checked = true; } // un moment peut être hors du montage
      placer(Number(b.dataset.debut));
      lire();
    };
  });
  $("panneau").querySelectorAll("[data-rang]").forEach((c) => { c.onchange = retirer; });
  const fichiers = [["passages.mp4", "Son montage"], ["joueur_isole.mp4", "La vidéo entière"], ["journal.csv", "Le tableau image par image"]];
  $("resultats").innerHTML = `<div class="rang sans-papier">${fichiers.map(([nom, texte], i) => `<a class="${i ? "second" : "premier"}" id="lien-${nom.split(".")[0]}" href="${adresse(`/${nom}?telecharger`)}" download>${ICONES.prendre}${texte}</a>`).join("")}</div>
    <div class="rang sans-papier">${match.affichages?.length ? '<button class="second" id="habiller">Changer ce que la vidéo affiche</button>' : ""}<button class="second" id="autre">Suivre un autre joueur</button><button class="second" id="imprimer">Imprimer la fiche</button></div>
    <p class="gris">La fiche décrit la présence du joueur à l'image, sur un extrait de ${secondes(match.bilan.duree)}. Elle ne juge pas son niveau : c'est le travail du recruteur.</p>`;
  if ($("habiller")) $("habiller").onclick = () => { sansRepondre = true; aller("verifier"); };
  $("autre").onclick = () => { cible = null; Object.assign(saisie, { nom: "", numero: "", poste: "" }); aller("choisir"); };
  $("imprimer").onclick = () => print();
  compter();
  placer(prochain(0));
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) lire();
}
$("mode-p").onchange = () => { enPassages = true; placer(prochain(numero)); lire(); };
$("mode-v").onchange = () => { enPassages = false; };

function compter() {
  const gardes = match.bilan.passages.filter((_, i) => !match.retires.includes(i));
  const total = gardes.reduce((somme, [a, b]) => somme + (b - a + 1) / ips(), 0);
  $("compte").textContent = gardes.length ? `${gardes.length} passage${gardes.length > 1 ? "s" : ""}, ${secondes(total)}` : "Aucun passage";
}

async function retirer(e) {
  const cases = [...$("panneau").querySelectorAll("[data-rang]")];
  const retires = cases.filter((c) => !c.checked).map((c) => Number(c.dataset.rang));
  cases.forEach((c) => { c.disabled = true; });
  await tenter(async () => {
    try {
      match = await appeler(adresse("/passages"), { retires });
    } catch (erreur) {
      e.target.checked = !e.target.checked;
      throw erreur;
    }
  });
  cases.forEach((c) => { c.disabled = false; });
  compter();
}

/* ---------- Démarrage ---------- */

function reinitialiser() {
  clearTimeout(attente);
  match = null;
  cible = null;
  numero = 0;
  enPassages = true;
  fichierCharge = "";
  Object.assign(saisie, { nom: "", numero: "", equipe: "", poste: "", competition: "" });
}

async function ouvrir() {
  const id = location.hash.slice(1);
  if (match?.id === id) return;
  reinitialiser();
  if (!id) return aller("accueil");
  await tenter(async () => recevoir(await appeler(`api/matchs/${id}`)));
  if (!match) aller("accueil");
}
new ResizeObserver(() => {
  const scene = $("scene");
  scene.style.setProperty("--h", scene.clientHeight);
  $("travail").style.setProperty("--fond-couleur", `${scene.offsetTop + scene.offsetHeight - 44}px`); // la couleur s'arrête un peu avant le bas de l'image
}).observe($("travail"));
icone();
addEventListener("hashchange", ouvrir);
document.querySelector(".marque").onclick = (e) => { e.preventDefault(); location.hash = ""; };
ouvrir();
