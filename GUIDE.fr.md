# Le site sur ton Mac — mode d'emploi

Comment installer ce qu'il faut, voir le site sur ton ordinateur, et le
modifier. Aucune connaissance technique supposée.

Tu ne taperas qu'une seule ligne dans le Terminal de toute ta vie :
celle de l'étape 1. Tout le reste se fait à la souris.

---

## Ce qu'il faut comprendre d'abord, en trois phrases

Le site **est** un dossier de fichiers sur ton Mac. Les textes que tu y
changes deviennent les textes de la page, et les photographies que tu y
déposes deviennent les photographies des projets.

Il y a deux copies : **celle sur ton Mac**, où tu travailles
tranquillement, et **celle en ligne**, que tout le monde verra. Rien de
ce que tu fais sur ton Mac n'apparaît en ligne tout seul.

Tu peux donc tout essayer sans aucun risque. Si quelque chose te
déplaît, ferme sans enregistrer et recommence.

---

## Étape 1 — installer les deux outils (une seule fois)

### a. Homebrew

Homebrew sert à installer l'outil suivant, et installe au passage les
outils de développement d'Apple dont le panneau d'édition a besoin.

Ouvre **Terminal** (⌘-espace, tape `terminal`, Entrée), colle cette
ligne, Entrée, et suis ce qu'elle demande — elle demandera ton mot de
passe de session, c'est normal :

```
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Cela prend quelques minutes. **C'est la seule commande de tout ce
guide.** À la fin, Homebrew affiche parfois deux ou trois lignes à
coller à leur tour : colle-les.

### b. GitHub Desktop

C'est l'application qui fait l'aller-retour entre ton Mac et
l'hébergeur, sans ligne de commande.

1. va sur <https://desktop.github.com>, télécharge, installe
2. ouvre-la, **Sign in to GitHub.com**, connecte-toi
3. menu **File → Clone repository…**, onglet **URL**, colle l'adresse du
   dépôt qu'on t'a donnée, puis **Clone**

GitHub Desktop te dit où il a mis le dossier — en général
`Documents/GitHub/`. Note-le, c'est là que vit le site.

> **Et Zola ?** C'est le programme qui fabrique les pages. Tu n'as rien
> à faire : la première fois que tu lanceras l'aperçu, il proposera de
> l'installer lui-même et le fera. Compte une minute, une seule fois.

---

## Étape 2 — voir le site

Ouvre le dossier du site dans le Finder et **double-clique
`preview.command`**.

Une fenêtre noire s'ouvre — c'est normal, et elle doit rester ouverte.
Au bout de quelques secondes, deux onglets s'ouvrent dans ton
navigateur :

| | |
|---|---|
| **le site** | la page, exactement comme elle sera |
| **le studio** | la même page, avec une barre en haut pour la modifier |

> **Le panneau est en anglais pour l'instant.** Les quelques phrases
> qu'il affiche sont citées telles quelles dans ce guide, avec leur
> traduction. Le passer en français est prévu.

Si les onglets ne s'ouvrent pas tout seuls, la fenêtre noire affiche les
deux adresses : copie-les dans ton navigateur.

> L'adresse du studio change à chaque fois, exprès : elle contient un
> code à usage unique, pour qu'aucune autre page ouverte dans ton
> navigateur ne puisse atteindre tes fichiers.

**Pour tout arrêter :** reviens sur la fenêtre noire et fais
**Ctrl-C** (la touche Contrôle et la lettre C). Tu peux fermer la
fenêtre ensuite.

---

## Étape 3 — modifier la page

Tout se passe dans l'onglet **studio**, sur la page elle-même. Le bouton
**Everything as a list** en haut à droite montre la même chose sous
forme de liste — pratique pour ajouter ou supprimer un projet. On y
trouve aussi, plus bas, deux listes qui n'existent que là : **words**,
toutes les phrases de la page, et **launch**, l'identité, les contacts,
les couleurs et les mentions légales.

### Le texte

La barre du haut dit *« Click any text on the page to change it »* —
clique sur n'importe quel texte pour le changer.

Passe la souris sur un titre, une phrase, un bouton : il s'éclaire.
**Clique dessus et écris.** La barre affiche alors *« Enter to keep it,
Escape to leave it alone »* :

- **Entrée** pour garder
- **Échap** pour laisser comme c'était

Puis *« Saving… »*, et enfin *« Saved »* — c'est enregistré.
*« Nothing changed »* veut dire que rien n'a été modifié.

La page se reconstruit toute seule et se recharge avec ta modification.
Elle attend que le site soit vraiment reconstruit avant de se recharger,
donc une seconde ou deux peuvent passer : c'est normal.

### Les mots du formulaire de contact

Le formulaire s'ouvre dans une fenêtre, donc ses mots ne sont pas sur la
page : en bas de la section **Contact**, le panneau ajoute un bouton
*« Open the message box »*. Clique dessus — la fenêtre s'ouvre et son
titre, ses étiquettes et ses deux boutons se modifient comme le reste.

**Échap** referme la fenêtre. (Son bouton *Annuler* est devenu un mot à
modifier : il ne referme plus rien tant que le panneau est ouvert.)

Treize de ses phrases ne sont jamais à l'écran : ce que le formulaire
répond pendant l'envoi — *Envoi…*, *Message envoyé*, et les messages
d'erreur. Il n'y a rien à cliquer, donc elles se modifient
dans **Everything as a list → words**, où toutes les phrases de la page
sont rassemblées. Une modification s'enregistre dès que tu quittes le
champ.

### Le logo (l'icône de l'onglet)

Pour l'instant l'onglet du navigateur porte une marque dessinée par le
studio — un point sur un cercle, sans lettre, parce qu'une lettre serait
déjà un logo et que c'est à la graphiste de le dessiner.

Quand il existe, va dans **Everything as a list → the mark** et dépose
trois fichiers :

| fichier | pour quoi | format |
|---|---|---|
| `logo.svg` | l'onglet du navigateur | SVG |
| `logo.png` | l'icône sur un écran d'accueil iPhone | PNG **carré**, 180px minimum |
| `share.png` | l'image sous un lien partagé | PNG **exactement 1200x630** |

Rien n'est converti d'un format à l'autre : demande les trois exports à
la graphiste, c'est ce qu'elle livre de toute façon. Ce qui n'est pas
déposé garde la marque dessinée — tu peux donc commencer par l'onglet
seul.

Un fichier au mauvais format est refusé avec la raison, et rien n'est
remplacé tant qu'il n'est pas accepté. **remove** remet la marque
dessinée.

### La typographie

Deux moitiés, et aucune ne suffit seule.

1. **Le nom** : dans **Everything as a list → launch → extra.theme**,
   écris la pile de polices, la vraie en premier —
   `serif = "Canela, Georgia, serif"`.
2. **Le fichier** : dans **Everything as a list → the typeface**, dépose
   le `.woff2` correspondant.

Écrire le nom sans déposer le fichier ne change **rien** : le navigateur
ne trouve pas la police sur la machine du visiteur et dessine
silencieusement la suivante de la pile (ici Georgia). La liste te le dit
désormais, en clair, à la ligne du fichier manquant.

Trois fichiers possibles : `display.woff2` (la police d'affichage),
`text.woff2` (le texte) et `text-bold.woff2` (le texte en gras).
**woff2 uniquement** — demande-le à la graphiste, c'est le format web.
Un `.otf`, un `.ttf` ou un `.woff` est refusé en te disant quoi exporter.

### Les photographies

Les six emplacements de la section *Selected Work* acceptent une image.

Survole-les : ils affichent *« Drop a photograph here, or click »* s'ils
sont vides, *« Drop a new one, or click to replace »* s'ils ont déjà une
image.

- **Fais glisser** un fichier depuis le Finder directement sur
  l'emplacement, **ou clique** dessus pour choisir un fichier
- une fenêtre s'ouvre, avec l'aperçu de l'image, et la question
  *« What does it show? »*
- **écris ce qu'elle montre** — c'est obligatoire
- **Save** pour valider, **Cancel** ou Échap pour abandonner

> **Pourquoi obligatoire ?** Cette description est ce qu'on lit à voix
> haute aux personnes qui ne voient pas l'image, et ce que lisent les
> moteurs de recherche. Le moment où tu déposes une photographie est le
> seul où tu sais ce qu'elle montre. Le site refuse une image sans
> description, exprès.

JPEG, PNG ou WebP, **entre 1600 et 2000 pixels environ sur le grand côté**.
Le site réduit et convertit tout seul.

> **La taille compte dans les deux sens, et le site refuse les deux excès.**
>
> **En dessous de 1600 px**, une photographie ne peut pas remplir un écran
> de téléphone quand on l'ouvre — et c'est l'ouverture d'une image qui
> structure toute la page.
>
> **Au-dessus de 3000 px, le dépôt refuse le fichier** et explique pourquoi.
> Ce n'est pas une question de poids : le site ne montre jamais une image
> plus large que 2000 px, donc les pixels en plus ne servent à rien — mais
> ils seraient publiés dans le dépôt du code, qui est public pendant la
> phase de mise au point. Autrement dit, déposer un fichier d'appareil tel
> quel publierait un fichier d'appareil.
>
> En pratique : un export pour le web à environ 1600–2000 px, et tout va
> bien. Si un export passe à 2560 px, il est accepté aussi.

Pour changer **seulement la description** d'une image déjà en place :
clique dessus et modifie le texte sans choisir de nouveau fichier.

---

### Un document (PDF) derrière un concept

Chacune des trois fiches de *Formats in development* peut porter **un**
document. Sous chaque fiche, un cadre en pointillés indique
*« Drop a PDF here, or click »* — ou *« Drop a PDF to replace this
document »* s'il y en a déjà un.

- **Fais glisser** le PDF dessus, **ou clique** pour le choisir
- la question posée est *« What is this document? »*
- **écris ce que c'est** — obligatoire, pour la même raison que les
  photographies
- **Save** pour valider

Sur la page, le document apparaît en **miniature**. Un clic l'ouvre en
**pleine page**, et on le fait défiler du doigt comme n'importe quelle
page. Un clic à côté du document le referme.

> **Le PDF n'est jamais mis en ligne.** L'outil le transforme en images
> de pages, et ce sont ces images seules qui partent sur le site. Il n'y
> a donc aucun fichier à télécharger — c'est volontaire. En revanche
> n'importe qui peut toujours faire une capture d'écran : ça, aucun site
> au monde ne peut l'empêcher.

**Seulement de vrais PDF.** Renommer un fichier en `.pdf` ne suffit pas :
l'outil regarde ce qu'il y a *à l'intérieur*, et refuse tout le reste en
disant pourquoi. Maximum **16 pages** — chaque page devient une image que
le visiteur doit charger.

> **Si le site répond qu'il manque `pdfinfo`** : ouvre le Terminal et
> tape `brew install poppler`, puis recommence. C'est l'outil qui sait
> lire un PDF ; Homebrew (étape 1) l'installe en une ligne.

---

## Ce qui ne peut pas casser

Le panneau refuse ce qui abîmerait le site, et te dit pourquoi :

- une photographie sans description
- un fichier qui n'est pas une image, quel que soit son nom
- un texte vide, ou plus long que la place prévue
- les caractères invisibles qui arrivent parfois avec un copier-coller
  depuis Word ou un PDF

Et il ne touche jamais aux informations **vérifiées** — les rôles, les
dates, les preuves. Celles-là se contrôlent sur pièces, pas dans un
navigateur.

Si une modification est refusée, **rien n'a été changé** : le fichier
est remis exactement comme il était.

---

## Quand ça ne marche pas

| ce que tu vois | ce que c'est |
|---|---|
| *« The site is not answering »* dans le studio | la fenêtre noire a été fermée, ou le site se reconstruit. Relance `preview.command` si besoin. Ce que tu as écrit est enregistré. |
| *« Still saving the last one »* | attends une seconde : l'enregistrement précédent n'est pas fini. |
| le studio ne s'ouvre pas, la page oui | il manque Python. La fenêtre noire te donne la ligne à coller. |
| la fenêtre noire se ferme tout de suite | le dossier a été déplacé. Retrouve-le et double-clique à nouveau. |
| une modification ne s'affiche pas | attends deux secondes, le site se reconstruit. Sinon recharge la page. |

En dernier recours, dans GitHub Desktop : **History**, clic droit sur la
dernière ligne, **Revert**. Cela annule la dernière modification sans
rien perdre d'autre.

---

## Publier — pas encore un bouton

Aujourd'hui, mettre le site en ligne passe par le studio qui l'a
construit : les modifications sont relues avant d'être publiées, et un
contrôle automatique vérifie que la page se construit toujours.

Ce n'est pas une limite technique, c'est une précaution pendant que le
contenu définitif arrive — les rôles doivent être vérifiés, les mentions
légales complétées, et le site dit explicitement aux moteurs de
recherche de l'ignorer tant que ce n'est pas fait.

**En attendant : modifie autant que tu veux sur ton Mac.** Rien ne part
en ligne tant que personne ne le publie, et tout ce que tu écris est
conservé.

Quand tu veux faire relire ce que tu as fait : ouvre GitHub Desktop, il
liste tes modifications. Préviens le studio, qui s'occupe du reste.
