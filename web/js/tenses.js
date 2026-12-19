// When to use each tense: the text of the bubble on the current tense of Conjugaison's shortcuts (tense-tip.js),
// and of the répertoire de conseils (advice.js). Written into the code, nothing is fetched; the examples are
// written for this page. No DOM.
//
// Sources: none is needed for these facts of grammar.
//
// mood id -> { label, tenses: { tense id -> { label, sum, uses: [[use, example], ...], note? } } }. The ids are
// those of the shortcuts (tableauteur_libre/lookup/conjugation.py); the passive voice uses the tenses the same way,
// so it has no entries of its own.
const USAGE = {
  indicatif: { label: "Indicatif", tenses: {
    "present": { label: "Présent",
      sum: "Le temps du moment où l'on parle, et bien au-delà : vérités générales, habitudes, récit au présent.",
      uses: [
        ["Ce qui a lieu au moment où l'on parle", "Il pleut sur la ville."],
        ["Une habitude", "Chaque soir, elle ferme les volets."],
        ["Une vérité générale", "L'eau gèle à zéro degré."],
        ["Le présent de narration : un passé rendu proche", "Soudain, la porte s'ouvre ; un homme entre."],
        ["Un futur ou un passé tout proches", "Je pars demain. Il sort d'ici."],
        ["Après « si », une condition", "Si tu viens, je t'attendrai."],
      ],
      note: "Passer du passé simple au présent de narration est un effet : à réserver aux moments forts." },
    "imparfait": { label: "Imparfait",
      sum: "Le temps de l'arrière-plan : ce qui dure, se répète ou se décrit pendant que les actions du récit avancent.",
      uses: [
        ["Le décor, la description", "La lune éclairait la cour."],
        ["Une action en cours, qu'une autre interrompt", "Il lisait quand on frappa."],
        ["Une habitude passée", "Le dimanche, ils allaient au bord de la mer."],
        ["Après « si », une hypothèse", "Si j'étais riche, je voyagerais."],
        ["La politesse, l'atténuation", "Je voulais vous demander un service."],
        ["Le discours indirect libre", "Elle relut la lettre. Il l'aimait donc encore."],
        ["Un fait ponctuel étiré, à la fin d'un récit", "Deux jours plus tard, il mourait."],
      ],
      note: "Avec le passé simple, il fait le relief du récit : l'un pour le fond, l'autre pour ce qui s'en détache." },
    "passe-simple": { label: "Passé simple",
      sum: "Le temps du récit écrit : des actions achevées, vues d'un bloc, qui se suivent et font avancer l'histoire.",
      uses: [
        ["Une action du récit", "Il ouvrit la fenêtre."],
        ["Une suite d'actions", "Elle se leva, prit son manteau et sortit."],
        ["Ce qui surgit sur un fond à l'imparfait", "Il dormait quand l'orage éclata."],
        ["Une durée vue comme close", "Il vécut vingt ans à Lyon."],
      ],
      note: "Réservé à l'écrit. « Nous prîmes », « vous prîtes » sonnent vite affectés ; dans un dialogue, on lui " +
        "préfère le passé composé." },
    "futur": { label: "Futur simple",
      sum: "Ce qui n'a pas encore eu lieu, présenté comme certain.",
      uses: [
        ["Un fait à venir", "Demain, il neigera."],
        ["Un ordre adouci", "Tu fermeras la porte en partant."],
        ["Une supposition", "On sonne : ce sera le facteur."],
        ["Le futur historique : la suite d'un récit passé, vue depuis lui", "Il quitte Paris en 1830 ; il n'y reviendra jamais."],
        ["Après « quand », « lorsque », tournés vers l'avenir", "Quand tu seras grand, tu comprendras."],
      ],
      note: "Après le « si » d'une condition, pas de futur : « si tu viens », jamais « si tu viendras »." },
    "passe-compose": { label: "Passé composé",
      sum: "Un passé achevé, encore lié au moment où l'on parle ; le passé de l'oral et des dialogues.",
      uses: [
        ["Un fait passé dont le résultat dure", "J'ai perdu mes clés."],
        ["Le récit oral, le dialogue", "« Hier, j'ai vu ton frère. »"],
        ["Un récit à la première personne, proche du parlé", "Ce matin, je me suis levé tard."],
        ["Ce qui précède un présent", "Quand il a fini, il sort."],
      ],
      note: "Dans un récit au passé simple, on le garde pour les dialogues et les réflexions du narrateur." },
    "plus-que-parfait": { label: "Plus-que-parfait",
      sum: "Le passé du passé : ce qui a eu lieu avant un moment déjà passé.",
      uses: [
        ["Ce qui précède une autre action passée", "Il comprit qu'elle était partie."],
        ["Le retour en arrière dans un récit", "Dix ans plus tôt, il avait quitté ce village."],
        ["Après « si », l'irréel du passé", "Si j'avais su, je serais venu."],
        ["Une habitude, avant une autre", "Quand il avait dîné, il sortait fumer."],
      ],
      note: "Pour un long retour en arrière, deux ou trois verbes au plus-que-parfait suffisent à le poser ; le récit " +
        "peut ensuite revenir au passé simple." },
    "passe-anterieur": { label: "Passé antérieur",
      sum: "Ce qui s'est achevé juste avant une action au passé simple ; un temps de l'écrit.",
      uses: [
        ["Après « quand », « dès que », « après que », « à peine… que »", "Dès qu'il eut fini, il partit."],
        ["Une action vite accomplie", "En un instant, il eut traversé la place."],
      ],
      note: "Il va avec un passé simple ; avec un imparfait, on prend le plus-que-parfait." },
    "futur-anterieur": { label: "Futur antérieur",
      sum: "Ce qui sera accompli avant un moment à venir.",
      uses: [
        ["Ce qui précède une autre action future", "Quand tu auras fini, nous partirons."],
        ["Ce qui sera accompli à une date", "Demain, j'aurai terminé."],
        ["Une supposition sur le passé", "Il n'est pas là : il aura manqué son train."],
        ["Un bilan", "Il aura tout essayé."],
      ] },
  } },
  subjonctif: { label: "Subjonctif", tenses: {
    "present": { label: "Présent",
      sum: "Le mode de ce qui est envisagé plutôt qu'affirmé : volonté, sentiment, doute, possibilité.",
      uses: [
        ["Après un verbe de volonté", "Je veux qu'il vienne."],
        ["Après un sentiment", "Je crains qu'il ne pleuve."],
        ["Après un doute, une opinion niée", "Je ne crois pas qu'il soit là."],
        ["Après « bien que », « pour que », « avant que », « sans que »", "Partons avant qu'il fasse nuit."],
        ["Un ordre à la troisième personne", "Qu'il entre !"],
      ],
      note: "Dans la langue courante, il remplace l'imparfait du subjonctif après un passé : « Je voulais qu'il vienne »." },
    "imparfait": { label: "Imparfait",
      sum: "Le subjonctif de la concordance des temps, après un verbe au passé, dans la langue littéraire.",
      uses: [
        ["Après un passé, une action simultanée ou à venir", "Il fallait qu'il partît."],
        ["Après « bien que », « pour que »… dans un récit au passé", "Bien qu'il fût malade, il travaillait."],
        ["« Dût-il », « fût-ce » : une concession", "Je le ferai, dût-il m'en coûter."],
      ],
      note: "Hors de la troisième personne du singulier (« qu'il fût »), ses formes (« que nous fussions ») sonnent " +
        "archaïques : la plupart des écrivains modernes les évitent." },
    "passe": { label: "Passé",
      sum: "Le subjonctif d'une action accomplie.",
      uses: [
        ["Une action achevée, envisagée", "Je doute qu'il ait compris."],
        ["Ce qui doit être accompli avant un moment", "Il faut que tu aies fini avant midi."],
      ] },
    "plus-que-parfait": { label: "Plus-que-parfait",
      sum: "Le subjonctif passé de la langue littéraire, après un verbe au passé ; c'est aussi la deuxième forme du " +
        "conditionnel passé.",
      uses: [
        ["Après un passé, une action antérieure", "Il regrettait qu'elle fût partie."],
        ["Le conditionnel passé, deuxième forme", "S'il l'eût voulu, il l'eût fait."],
      ],
      note: "Dans la langue courante, le subjonctif passé le remplace : « qu'elle soit partie »." },
  } },
  conditionnel: { label: "Conditionnel", tenses: {
    "present": { label: "Présent",
      sum: "Le mode de l'hypothèse ; c'est aussi le futur vu du passé.",
      uses: [
        ["Une conséquence imaginée, après « si » + imparfait", "Si j'avais le temps, je lirais davantage."],
        ["Le futur dans le passé", "Il promit qu'il reviendrait."],
        ["La politesse", "Pourriez-vous m'aider ?"],
        ["Un fait rapporté, non confirmé", "Le ministre serait malade."],
        ["Un souhait, un rêve", "J'aimerais tant la revoir."],
      ],
      note: "Pas de conditionnel après le « si » d'une condition : « si j'avais », jamais « si j'aurais »." },
    "passe": { label: "Passé",
      sum: "L'hypothèse dans le passé : ce qui aurait eu lieu, et n'a pas eu lieu.",
      uses: [
        ["L'irréel du passé, après « si » + plus-que-parfait", "Si tu étais venu, tu l'aurais vu."],
        ["Le regret, le reproche", "Tu aurais dû me le dire."],
        ["Le futur antérieur vu du passé", "Il assura qu'il aurait fini à midi."],
        ["Un fait passé rapporté, non confirmé", "L'incendie aurait été allumé volontairement."],
      ],
      note: "Sa deuxième forme est le subjonctif plus-que-parfait : « il eût fallu »." },
  } },
  imperatif: { label: "Impératif", tenses: {
    "present": { label: "Présent",
      sum: "L'ordre, la prière, le conseil, adressés à quelqu'un.",
      uses: [
        ["Un ordre", "Sortez !"],
        ["Une prière, un conseil", "Reposez-vous un peu."],
        ["Une condition, dans une phrase brève", "Parle, et tu le regretteras."],
      ],
      note: "À la deuxième personne du singulier, les verbes en « -er » perdent leur « s », sauf devant « en » et " +
        "« y » : « Mange ! Manges-en. »" },
    "passe": { label: "Passé",
      sum: "Un ordre qui doit être accompli avant un moment donné.",
      uses: [["Avant une échéance", "Ayez fini avant ce soir."]],
      note: "Rare." },
  } },
  infinitif: { label: "Infinitif", tenses: {
    "present": { label: "Présent",
      sum: "Le verbe sans personne ni temps : il nomme l'action.",
      uses: [
        ["Après un autre verbe", "Il veut partir."],
        ["Comme un nom", "Partir, c'est mourir un peu."],
        ["Un ordre impersonnel", "Agiter avant emploi."],
        ["Une question qu'on se pose", "Que faire ?"],
        ["L'infinitif de narration, après « et »", "Et chacun de rire."],
      ],
      note: "Quand le sujet est le même, il évite une subordonnée : « Il croit avoir raison » plutôt que « Il croit " +
        "qu'il a raison »." },
    "passe": { label: "Passé",
      sum: "L'action accomplie, sans personne.",
      uses: [
        ["Après « après »", "Après avoir dîné, il sortit."],
        ["Ce qui précède l'action du verbe principal", "Il regrette d'avoir parlé."],
      ] },
  } },
  participe: { label: "Participe", tenses: {
    "present": { label: "Présent",
      sum: "Le verbe employé comme un adjectif, sans accord : une action en cours, liée à un nom.",
      uses: [
        ["Une action simultanée, liée à un nom", "On voyait des enfants courant sur la plage."],
        ["Une cause", "Craignant la pluie, il prit un parapluie."],
        ["Avec son propre sujet", "La nuit tombant, ils rentrèrent."],
      ],
      note: "L'adjectif verbal, lui, s'accorde : « des enfants obéissant à leur mère », mais « des enfants obéissants ». " +
        "Voir aussi le conseil sur le participe présent." },
    "passe": { label: "Passé",
      sum: "Le participe des temps composés et du passif ; seul, il s'emploie comme un adjectif.",
      uses: [
        ["Dans les temps composés", "Elle est partie. Il a pris le train."],
        ["Comme adjectif", "Une porte fermée."],
        ["Avec son propre sujet", "Le repas terminé, ils sortirent."],
      ],
      note: "Avec « avoir », il s'accorde avec le complément d'objet direct placé avant : « les lettres qu'il a écrites »." },
    "passe-compose": { label: "Passé composé",
      sum: "« Ayant » ou « étant » suivi du participe passé : une action achevée avant une autre.",
      uses: [["Une action antérieure, liée au sujet", "Ayant fini son travail, il partit."]],
      note: "Lourd : un infinitif passé le remplace souvent (« Après avoir fini son travail, il partit. »)." },
  } },
  gerondif: { label: "Gérondif", tenses: {
    "present": { label: "Présent",
      sum: "« En » suivi du participe présent : une action qui en accompagne une autre, faite par le même sujet.",
      uses: [
        ["La simultanéité", "Il chantait en travaillant."],
        ["La manière, le moyen", "Il s'est blessé en tombant."],
        ["La condition", "En partant tôt, tu arriveras à l'heure."],
      ],
      note: "Son sujet doit être celui du verbe principal : « En entrant, la porte grinça » est fautif." },
    "passe": { label: "Passé",
      sum: "« En ayant » suivi du participe passé : une action accomplie, faite par le même sujet.",
      uses: [["Ce qui précède, souvent avec une nuance de cause", "En ayant tout vendu, il se retrouva sans rien."]],
      note: "Rare et lourd." },
  } },
};

// The uses of the tense `tense` of the mood `mood` (the shortcuts' ids: "indicatif", "passe-simple"), or null.
export const usageOf = (mood, tense) => USAGE[mood]?.tenses[tense] || null;

// "subjonctif" -> "Subjonctif".
export const moodLabel = mood => USAGE[mood]?.label || mood;

// Every mood and its tenses, in the order above: [[mood label, [[tense label, rules], ...]], ...].
export const tenseUsages = () => Object.values(USAGE).map(m => [m.label, Object.values(m.tenses).map(t => [t.label, t])]);
