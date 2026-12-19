# tri-listes Specification

## Purpose

Définit l'ordre de présentation des listes de choix proposées à l'utilisatrice sur les écrans de saisie et de modification : un ordre alphabétique naturel, insensible à la casse et aux accents, quelle que soit la façon dont les valeurs sont stockées.

## Requirements

### Requirement: Tri alphabétique insensible à la casse et aux accents des listes de choix

Toute liste de choix de référentiels présentée à l'utilisatrice (Statut, Prestation, Action du contact, Canal du contact, Provenance, Action de la photographe, Canal de réponse) MUST être ordonnée alphabétiquement en comparant les valeurs sans tenir compte de la casse ni des accents (diacritiques). Les valeurs sont affichées telles qu'enregistrées : la comparaison ignore les accents, l'affichage les conserve.

#### Scenario: Casse ignorée

- **WHEN** le référentiel contient « Instagram » et « bouche à oreille »
- **THEN** la liste affiche « bouche à oreille » avant « Instagram »

#### Scenario: Accents ignorés

- **WHEN** le référentiel contient « Échantillon » et « Email »
- **THEN** la liste affiche « Email » avant « Échantillon » (comparaison E = É)

#### Scenario: Affichage inchangé

- **WHEN** la valeur « Échantillon » est triée dans la liste
- **THEN** elle s'affiche avec son accent d'origine, non modifié

### Requirement: Tri appliqué sur tous les écrans concernés

L'ordre alphabétique insensible à la casse et aux accents MUST s'appliquer aux listes de choix des écrans : « +Dossier » (Statut, Prestation, Action du contact, Canal du contact, Provenance, Action de la photographe, Canal de réponse), « Modifier le dossier » (Statut, Prestation) et « Modifier un événement » depuis les détails d'un dossier (Action du contact, Canal du contact, Provenance, Action de la photographe, Canal de réponse).

#### Scenario: Écran +Dossier

- **WHEN** l'utilisatrice ouvre le formulaire « +Dossier »
- **THEN** chacune des sept listes (Statut, Prestation, Action du contact, Canal du contact, Provenance, Action de la photographe, Canal de réponse) présente ses valeurs triées alphabétiquement, sans distinction de casse ni d'accent

#### Scenario: Écran Modifier le dossier

- **WHEN** l'utilisatrice ouvre le formulaire « Modifier le dossier » d'un dossier
- **THEN** les listes Statut et Prestation présentent leurs valeurs triées alphabétiquement, sans distinction de casse ni d'accent

#### Scenario: Écran Modifier un événement

- **WHEN** l'utilisatrice ouvre la correction d'un événement depuis les détails d'un dossier
- **THEN** les listes Action du contact, Canal du contact, Provenance, Action de la photographe et Canal de réponse présentent leurs valeurs triées alphabétiquement, sans distinction de casse ni d'accent

### Requirement: Tri des prestations en couples nom — détail

Les prestations présentées en couples « Nom — Détail » MUST être triées par nom (insensible à la casse et aux accents) puis par détail (même règle), un couple par ligne.

#### Scenario: Tri d'un couple prestation

- **WHEN** les prestations contiennent « Séances — grossesse » et « Séances — Famille »
- **THEN** la liste affiche « Séances — Famille » avant « Séances — grossesse »
