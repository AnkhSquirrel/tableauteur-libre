// How to do without each poor word (poor.js), a present participle or an adverb in "-ment": the text of the
// bubble on the line above Définition (advice-lines.js) and of the répertoire de conseils (advice.js). Written
// into the code, nothing is fetched. These are ways to rewrite the sentence, not synonyms: the Synonymes panel
// has those. No DOM.
//
// word -> { sum, ways: [[way, before, after, author?], ...], keep }. `author`: whose correction it is, quoted;
// the other examples are written for this page. `keep`: when the word is the right one.
//
// Sources, both in the public domain:
// - Antoine Albalat (1856-1935), L'Art d'écrire enseigné en vingt leçons (1899): the chapter on the auxiliaries
//   "avoir" and "être", whose rewrites are quoted here ("Albalat").
// - Antoine Albalat, Le Travail du style enseigné par les corrections manuscrites des grands écrivains (1904):
//   Flaubert's corrections on the manuscripts of Madame Bovary and Salammbô ("Flaubert"), "faire" and "mettre"
//   called "verbes passe-partout", the adverbs Flaubert struck out, and a page of Louis Veuillot (1813-1883) on
//   the present participles "ayant" and "manquant" and on the adverbs "qui font plouf".
import { norm } from "./util/text.js";

const REWRITES = {
  "être": {
    sum: "Le verbe le plus fréquent : il pose un état sans rien montrer. Suivi d'un participe ou d'un adjectif, " +
      "il cache souvent un verbe plus vivant.",
    ways: [
      ["Rendre l'action au sujet véritable", "L'arbre était criblé de rayons.", "Les rayons criblaient l'arbre.", "Albalat"],
      ["Changer « être + participe » en verbe", "Elle sentit qu'elle était abandonnée du ciel.",
        "Elle sentit que le ciel l'abandonnait.", "Albalat"],
      ["Supprimer « être » derrière un autre verbe", "Son grand œil bleu […] parut être à Emma plus limpide…",
        "Son grand œil bleu […] parut à Emma plus limpide…", "Flaubert"],
      ["Changer « être + adjectif » en verbe", "La rue était silencieuse.", "La rue se taisait."],
      ["Dire la position", "Le château était sur la colline.", "Le château dominait la colline."],
    ],
    keep: "pour poser simplement une identité ou un état (« Il était seul. »), et comme auxiliaire, où rien ne le remplace.",
  },
  "avoir": {
    sum: "Verbe de la possession et auxiliaire de la plupart des temps composés : il porte la phrase sans la colorer.",
    ways: [
      ["Nommer ce qui arrive plutôt que ce qu'on a", "Elle n'avait plus le sentiment de sa dignité.",
        "Elle perdait le sentiment de sa dignité.", "Albalat"],
      ["Laisser agir la chose", "Puisque le hasard lui avait fourni cette occasion, il irait.",
        "Puisque le hasard lui offrait cette occasion, il irait.", "Albalat"],
      ["Changer « avoir + nom » en verbe", "Il avait peur de la nuit.", "Il redoutait la nuit."],
      ["Décrire par un verbe", "La maison avait un toit d'ardoise.", "Un toit d'ardoise coiffait la maison."],
      ["Remplacer « il y avait »", "Il y avait un puits au fond de la cour.", "Un puits se cachait au fond de la cour."],
    ],
    keep: "comme auxiliaire, et quand la possession compte (« Il n'avait plus rien. »).",
  },
  "faire": {
    sum: "Le verbe à tout faire : il peut remplacer presque n'importe quel autre, et c'est son défaut. Le verbe " +
      "exact existe presque toujours.",
    ways: [
      ["Chercher le verbe exact", "Les torches faisaient des taches rouges.", "Les torches jetaient des taches rouges.", "Flaubert"],
      ["Nommer le geste", "Ils faisaient avec leurs doigts des chiffres sur le sable.",
        "Ils dessinaient avec leurs doigts des chiffres sur le sable.", "Flaubert"],
      ["Remplacer « faire semblant »", "Il faisait semblant de se vouloir cacher.", "Il feignait de se vouloir cacher.", "Flaubert"],
      ["Changer « faire + nom » en verbe", "Il fit une promenade le long du quai.", "Il se promena le long du quai."],
      ["Donner le temps qu'il fait à ce qui le fait", "Il faisait du vent sur la lande.", "Le vent balayait la lande."],
    ],
    keep: "dans les tours figés (« faire peur », « faire attention »), pour faire faire (« faire venir le médecin »), " +
      "et dans les dialogues.",
  },
  "dire": {
    sum: "Le verbe des dialogues : neutre, il passe inaperçu, mais répété à chaque réplique il aplatit la scène. " +
      "Ailleurs, un verbe plus précis dit souvent ce qu'il résume.",
    ways: [
      ["Laisser la réplique parler seule", "« Viens », dit-il. « Non », dit-elle.", "« Viens. » Elle secoua la tête : « Non. »"],
      ["Nommer la manière, sans excès", "« Va-t'en », dit-il à voix basse.", "« Va-t'en », souffla-t-il."],
      ["Nommer l'acte de parole", "Il lui dit de partir.", "Il lui ordonna de partir."],
      ["Remplacer « dire que »", "Les journaux disaient que la guerre était proche.", "Les journaux annonçaient la guerre."],
    ],
    keep: "dans l'incise d'un dialogue, où sa neutralité est une qualité : « dit-il » se lit sans bruit, " +
      "quand « vociféra-t-il » attire l'œil.",
  },
  "aller": {
    sum: "Verbe du déplacement sans manière : il dit qu'on bouge, pas comment. Il sert aussi de futur proche.",
    ways: [
      ["Dire la manière", "Il alla vers la porte.", "Il gagna la porte à grands pas."],
      ["Préférer le futur", "Je vais partir demain.", "Je partirai demain."],
      ["Nommer le but", "Elle allait à l'église tous les dimanches.", "Elle ne manquait pas une messe du dimanche."],
      ["Remplacer « aller bien, aller mal »", "Les affaires allaient mal.", "Les affaires périclitaient."],
    ],
    keep: "quand le déplacement compte plus que sa manière (« Il faut y aller. »), et dans les dialogues.",
  },
  "mettre": {
    sum: "Avec « faire », le verbe passe-partout des écrivains pressés : il pose une chose quelque part sans " +
      "dire comment.",
    ways: [
      ["Chercher le verbe exact", "Le soleil mettait une couleur rose sur la plaine.", "Le soleil rosissait la plaine."],
      ["Nommer le geste", "Il mit la lettre dans sa poche.", "Il glissa la lettre dans sa poche."],
      ["Pour un vêtement", "Elle mit son manteau.", "Elle enfila son manteau."],
      ["Pour une durée", "Il mit trois jours à répondre.", "Il laissa passer trois jours avant de répondre."],
    ],
    keep: "dans « mettre la table », « se mettre à », et quand le geste ne compte pas.",
  },
  "prendre": {
    sum: "Verbe aux dizaines de sens (« prendre une décision, prendre l'habitude, prendre froid ») : il sert souvent " +
      "de support à un nom quand un verbe dirait la même chose en un mot.",
    ways: [
      ["Changer « prendre + nom » en verbe", "Il prit la résolution de partir.", "Il résolut de partir."],
      ["Nommer le geste", "Il prit le couteau sur la table.", "Il saisit le couteau sur la table."],
      ["Pour un moyen de transport", "Elle prit le train de nuit.", "Elle monta dans le train de nuit."],
      ["Pour une durée", "La traversée prit deux heures.", "La traversée dura deux heures."],
    ],
    keep: "dans les tours consacrés (« prendre la fuite », « prendre feu ») et quand la prise elle-même compte.",
  },
  "voir": {
    sum: "Le verbe de la perception par défaut : « il vit », « on voyait » placent un témoin entre le lecteur et la scène.",
    ways: [
      ["Montrer la chose vue, sans le regard", "Il vit que la porte était ouverte.", "La porte bâillait."],
      ["Nommer la façon de voir", "Elle vit un homme au bout du quai.", "Elle distingua un homme au bout du quai."],
      ["Remplacer « on voyait »", "On voyait au loin les toits du village.", "Au loin se découpaient les toits du village."],
      ["Pour comprendre", "Il vit qu'elle mentait.", "Il comprit qu'elle mentait."],
    ],
    keep: "quand voir est l'événement (« Elle le vit enfin. »).",
  },
  "pouvoir": {
    sum: "Verbe de la possibilité, qui atténue : la phrase est souvent plus nette sans lui.",
    ways: [
      ["Supprimer l'atténuation", "Elle tâchait de deviner quelles pouvaient être les chambres de tous ceux qu'elle avait remarqués.",
        "Elle tâchait de deviner quelles étaient les chambres de tous ceux qu'elle avait remarqués.", "Flaubert"],
      ["Dire ce qu'on fait", "Il pouvait lire le latin.", "Il lisait le latin."],
      ["Remplacer « ne pas pouvoir »", "Il ne pouvait pas bouger.", "La peur le clouait sur place."],
      ["Pour une permission", "Vous pouvez entrer.", "Entrez."],
    ],
    keep: "quand la possibilité, le doute ou la permission sont le sujet (« Il pouvait encore la sauver. »).",
  },
  "vouloir": {
    sum: "Verbe de la volonté, qui annonce l'action au lieu de la montrer.",
    ways: [
      ["Montrer la tentative", "Il voulut ouvrir la fenêtre.", "Il tira sur l'espagnolette, qui résista."],
      ["Dire la force du désir", "Elle voulait le revoir.", "Elle brûlait de le revoir."],
      ["Nommer l'exigence", "Il voulait qu'on lui obéisse.", "Il exigeait qu'on lui obéît."],
      ["Pour un refus", "Il ne voulut pas répondre.", "Il refusa de répondre."],
    ],
    keep: "quand la volonté contrariée est le ressort de la scène.",
  },
  "donner": {
    sum: "Verbe de l'échange si général qu'il dit à peine quelque chose : « donner un ordre, donner envie, donner " +
      "sur la cour ».",
    ways: [
      ["Changer « donner + nom » en verbe", "Il donna l'ordre de tirer.", "Il ordonna de tirer."],
      ["Nommer le geste", "Elle lui donna la lettre.", "Elle lui tendit la lettre."],
      ["Dire l'effet", "Le vin lui donnait du courage.", "Le vin l'enhardissait."],
      ["Pour une vue", "La fenêtre donnait sur la cour.", "La fenêtre ouvrait sur la cour."],
    ],
    keep: "pour le don lui-même (« Il lui donna tout ce qu'il avait. »).",
  },
  "trouver": {
    sum: "Verbe de la découverte, mais aussi de l'opinion (« je trouve que ») et du lieu (« se trouver ») : trois " +
      "emplois où un mot plus exact existe.",
    ways: [
      ["Pour un lieu", "La ferme se trouvait au bord du fleuve.", "La ferme bordait le fleuve."],
      ["Pour une opinion", "Je trouve qu'il a tort.", "Il a tort, à mon sens."],
      ["Nommer la découverte", "Il trouva la clé sous le paillasson.", "Il dénicha la clé sous le paillasson."],
      ["Pour un état", "Elle se trouvait fatiguée.", "La fatigue la gagnait."],
    ],
    keep: "pour une vraie découverte, surtout attendue (« Il trouva enfin la réponse. »).",
  },
  "sembler": {
    sum: "Verbe de l'apparence et de la prudence : partout, il rend le récit hésitant et met un observateur entre " +
      "le lecteur et la chose.",
    ways: [
      ["Montrer le signe", "Elle semblait en colère.", "Elle serrait les poings."],
      ["Affirmer", "Il semblait épuisé.", "Il bâillait à chaque phrase."],
      ["Dire la ressemblance", "Le lac semblait un miroir.", "Le lac luisait comme un miroir."],
      ["Pour une impression", "Il me semble que la porte a grincé.", "J'ai cru entendre la porte grincer."],
    ],
    keep: "quand le doute est voulu, et que le personnage hésite vraiment.",
  },
  "sentir": {
    sum: "Verbe de la sensation, qui raconte ce que le personnage perçoit au lieu de le donner à percevoir.",
    ways: [
      ["Donner la sensation", "Elle sentit le froid sur ses mains.", "Le froid lui mordait les mains."],
      ["Nommer l'odeur", "La pièce sentait mauvais.", "La pièce empestait le tabac froid."],
      ["Pour un pressentiment", "Il sentait qu'un malheur allait arriver.", "Il pressentait un malheur."],
    ],
    keep: "quand la sensation est l'événement (« Il sentit la lame. »).",
  },
  "tenir": {
    sum: "Verbe de la prise et du maintien aux emplois innombrables (« tenir à, tenir de, se tenir ») : souvent un " +
      "support vide.",
    ways: [
      ["Nommer la prise", "Il tenait un livre.", "Il serrait un livre contre lui."],
      ["Pour « tenir à »", "Elle tenait à venir.", "Elle insistait pour venir."],
      ["Pour « se tenir »", "Il se tenait près de la fenêtre.", "Il guettait près de la fenêtre."],
      ["Pour « tenir de »", "Il tenait de son père.", "Il ressemblait à son père."],
    ],
    keep: "pour tenir bon, tenir parole, et toute prise qui dure.",
  },
  "venir": {
    sum: "Verbe du déplacement aussi vague qu'« aller », et semi-auxiliaire du passé récent (« il vient de partir »).",
    ways: [
      ["Dire la manière", "Il vint vers elle.", "Il s'avança vers elle."],
      ["Pour une origine", "Ce mot vient du latin.", "Ce mot dérive du latin."],
      ["Pour une idée", "Une idée lui vint.", "Une idée le traversa."],
      ["Pour le passé récent", "Le train venait de partir.", "Le train avait quitté le quai depuis une minute."],
    ],
    keep: "quand l'arrivée compte (« Il est venu. »).",
  },
  "finir": {
    sum: "Verbe de la fin, qui annonce au lieu de montrer : « il finit par céder » raconte une durée sans la faire sentir.",
    ways: [
      ["Montrer l'aboutissement", "Il finit par céder.", "Il céda."],
      ["Nommer la façon de finir", "La réunion finit tard.", "La réunion s'éternisa jusqu'à minuit."],
      ["Nommer le dernier geste", "Elle finit sa lettre.", "Elle signa sa lettre."],
    ],
    keep: "quand la longue attente avant la fin est le propos.",
  },
  "commencer": {
    sum: "Verbe du début, qui retarde l'action : « il commença à courir » au lieu de « il courut ».",
    ways: [
      ["Supprimer le semi-auxiliaire", "Elle commença à pleurer.", "Elle fondit en larmes."],
      ["Dire l'action", "Il commença à pleuvoir.", "Une averse creva."],
      ["Nommer le début", "La guerre commença en août.", "La guerre éclata en août."],
    ],
    keep: "quand le début est un moment du récit (« Tout commença un mardi. »).",
  },
  "devoir": {
    sum: "Verbe de l'obligation et de la probabilité, qui rend la phrase indirecte.",
    ways: [
      ["Nommer l'obligation", "Il devait partir avant l'aube.", "L'ordre l'obligeait à partir avant l'aube."],
      ["Pour une probabilité", "Il devait être midi.", "Il était sans doute midi."],
      ["Pour un avenir vu du passé", "Il devait mourir l'année suivante.", "Il mourut l'année suivante."],
    ],
    keep: "pour une dette ou une gratitude (« Je vous dois la vie. »).",
  },
  "paraître": {
    sum: "Comme « sembler », un verbe d'apparence, qui met de la distance et du flou.",
    ways: [
      ["Montrer le signe", "Il paraissait inquiet.", "Il tournait sans cesse sa bague."],
      ["Affirmer", "La maison paraissait abandonnée.", "Les volets de la maison pourrissaient."],
    ],
    keep: "pour une publication ou une apparition (« Le livre parut en 1857. », « Le soleil parut. »).",
  },
  "rester": {
    sum: "Verbe de l'immobilité, qui constate au lieu de montrer.",
    ways: [
      ["Montrer l'attente", "Il resta devant la porte.", "Il attendit devant la porte."],
      ["Nommer l'état", "Elle resta silencieuse.", "Elle se tut."],
      ["Pour un séjour", "Ils restèrent un mois à Venise.", "Ils séjournèrent un mois à Venise."],
      ["Pour un reste", "Il restait un peu de pain.", "Un quignon de pain traînait sur la table."],
    ],
    keep: "quand l'immobilité est l'action même (« Reste là. »).",
  },
  "demeurer": {
    sum: "Forme soutenue de « rester », avec les mêmes faiblesses et un air apprêté en plus.",
    ways: [
      ["Dire l'action", "Il demeura immobile.", "Il ne bougea pas."],
      ["Pour un logement", "Elle demeurait rue de Seine.", "Elle habitait rue de Seine."],
      ["Pour ce qui dure", "Le doute demeurait.", "Le doute persistait."],
    ],
    keep: "dans un registre soutenu voulu.",
  },
  "chose": {
    sum: "Le nom le plus vague : il désigne n'importe quoi, donc rien.",
    ways: [
      ["Nommer l'objet", "Il posa la chose sur la table.", "Il posa le paquet sur la table."],
      ["Nommer l'idée", "C'est une chose importante.", "C'est une question capitale."],
      ["Nommer l'événement", "Une chose étrange arriva.", "Un incident étrange survint."],
      ["Remplacer « quelque chose de »", "Il avait quelque chose d'inquiétant.", "Son regard inquiétait."],
    ],
    keep: "dans les tours figés (« peu de chose », « la chose publique ») et pour ce qu'on ne peut ou ne veut pas nommer.",
  },
  "truc": {
    sum: "Mot familier passe-partout, comme « machin » ou « bidule » : il tient la place du nom qu'on ne trouve pas.",
    ways: [
      ["Nommer l'objet", "Il sortit un truc de sa poche.", "Il sortit un briquet de sa poche."],
      ["Le décrire, s'il est inconnu du personnage", "Elle tenait un machin bizarre.",
        "Elle tenait un petit cylindre de cuivre percé de trous."],
      ["Pour une astuce", "Il a un truc pour ouvrir les serrures.", "Il connaît un procédé pour ouvrir les serrures."],
    ],
    keep: "dans un dialogue familier, où il sonne juste.",
  },
  "toutim": {
    sum: "Mot familier pour « tout le reste » : il clôt une énumération sans la finir.",
    ways: [
      ["Achever l'énumération", "Il avait vendu la maison, les meubles et tout le toutim.",
        "Il avait vendu la maison, les meubles, jusqu'aux rideaux."],
    ],
    keep: "dans un dialogue familier.",
  },
  "personne": {
    sum: "Nom neutre, qui efface le sexe, l'âge et l'allure de celui dont on parle.",
    ways: [
      ["Dire qui c'est", "Une personne attendait devant la porte.", "Une vieille femme attendait devant la porte."],
      ["Nommer le rôle", "Les personnes présentes se levèrent.", "Les témoins se levèrent."],
    ],
    keep: "quand l'anonymat est voulu, et toujours comme pronom (« Personne ne vint. »).",
  },
  "gens": {
    sum: "Nom collectif vague : une foule sans visage.",
    ways: [
      ["Nommer le groupe", "Des gens attendaient l'autobus.", "Des ouvriers attendaient l'autobus."],
      ["Pour « les gens disent »", "Les gens disent qu'il est ruiné.", "Le bruit court qu'il est ruiné."],
      ["Montrer quelqu'un", "Les gens couraient partout.", "Une femme courait, un enfant dans les bras."],
    ],
    keep: "pour une foule vraiment indistincte, et dans les dialogues.",
  },
  "homme": {
    sum: "Nom général, qui dit le sexe et rien d'autre : l'âge, le métier, l'allure manquent.",
    ways: [
      ["Dire l'âge", "Un homme entra.", "Un vieillard entra."],
      ["Nommer le métier", "L'homme posa sa sacoche.", "Le facteur posa sa sacoche."],
      ["Donner un trait", "Un homme était assis au comptoir.", "Un rouquin était assis au comptoir."],
    ],
    keep: "pour l'espèce humaine, et quand l'inconnu doit le rester.",
  },
  "monde": {
    sum: "Nom aux sens multiples (« du monde », « tout le monde ») qui évite de dire qui.",
    ways: [
      ["Pour « du monde »", "Il y avait du monde sur la place.", "La foule envahissait la place."],
      ["Pour « tout le monde »", "Tout le monde le savait.", "Le village entier le savait."],
    ],
    keep: "pour la Terre, ou la société mondaine (« le grand monde »).",
  },
};

// A present participle, the line above Définition for "chuchotant".
export const PARTICIPLE = {
  sum: "Le participe présent suspend l'action au lieu de la faire avancer, et alourdit la phrase dès qu'il se " +
    "répète. Albalat reproche aux Goncourt des participes accrochés « comme un chapelet » ; Veuillot trouve deux " +
    "participes de Gautier « massifs à faire suer ».",
  ways: [
    ["Une relative", "Une femme portant un panier traversa la rue.", "Une femme qui portait un panier traversa la rue."],
    ["Deux verbes coordonnés", "Ouvrant la porte, il entra.", "Il ouvrit la porte et entra."],
    ["Une subordonnée de cause ou de temps", "Étant malade, il resta chez lui.", "Comme il était malade, il resta chez lui."],
    ["Un adjectif", "Il revint, tremblant de froid.", "Il revint, transi."],
    ["Deux phrases", "Laissant tomber sa tête, il s'endormit.", "Sa tête tomba ; il dormait."],
  ],
  keep: "un seul par phrase, pour deux actions simultanées (« Il partit en sifflant. ») ou une cause brève ; jamais en chapelet.",
};

// An adverb in "-ment", the line above Définition for "lentement".
export const ADVERB = {
  sum: "L'adverbe en « -ment » renforce un verbe qui aurait dû suffire. Flaubert efface de ses brouillons " +
    "« délicieusement » et « successivement » ; Veuillot conseille d'éviter « ces adverbes qui font plouf ».",
  ways: [
    ["Supprimer", "elle resta pendant quelques minutes à savourer délicieusement l'agitation de tous ces hommes",
      "elle resta quelques minutes, les paupières closes, à savourer l'agitation de tous ces hommes", "Flaubert"],
    ["Un verbe plus fort", "Il marchait lentement.", "Il traînait le pas."],
    ["Un complément concret", "Elle répondit sèchement.", "Elle répondit sans lever les yeux."],
    ["Un adjectif", "Il la regarda tristement.", "Il lui jeta un regard triste."],
    ["Montrer", "Il ferma violemment la porte.", "La porte claqua."],
  ],
  keep: "quand aucun verbe ne dit la nuance (« Il parlait couramment le russe. ») ; un par page plutôt que trois.",
};

const index = new Map(Object.entries(REWRITES).map(([w, r]) => [norm(w), r]));
for (const w of ["machin", "bidule", "trucmuche", "schmilblick"]) index.set(w, REWRITES.truc);

// The ways to do without a word of poor.js (`word` of poorOf's answer), or null.
export const rewritesOf = word => index.get(norm(word)) || null;
