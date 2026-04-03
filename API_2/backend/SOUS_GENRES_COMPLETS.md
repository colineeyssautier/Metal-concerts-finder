# Liste Complète des Sous-genres Metal

## 🎸 Sous-genres recherchables (19 catégories)

### Liste alphabétique :

1. **alternative-metal** - Metal alternatif (System of a Down, Deftones)
2. **black-metal** - Black metal (Mayhem, Darkthrone)
3. **death-metal** - Death metal (Cannibal Corpse, Obituary)
4. **deathcore** - Deathcore (Lorna Shore, Thy Art Is Murder)
5. **djent** - Djent (Spiritbox, Northlane, Periphery)
6. **doom-metal** - Doom metal (Electric Wizard, Candlemass)
7. **folk-metal** - Folk metal (Eluveitie, Korpiklaani)
8. **grindcore** - Grindcore (Napalm Death, Pig Destroyer)
9. **hardcore** - Hardcore (Knocked Loose, Hatebreed)
10. **heavy-metal** - Heavy metal traditionnel (Iron Maiden, Judas Priest)
11. **industrial-metal** - Industrial metal (Rammstein, Ministry)
12. **melodic-death-metal** - Melodic death metal (In Flames, Arch Enemy)
13. **metal** - Metal général (tout ce qui ne rentre pas dans les autres catégories)
14. **metalcore** - Metalcore (Architects, Parkway Drive)
15. **nu-metal** - Nu metal (Linkin Park, Limp Bizkit)
16. **power-metal** - Power metal (DragonForce, Helloween)
17. **progressive-metal** - Progressive metal (Dream Theater, Opeth)
18. **symphonic-metal** - Symphonic metal (Nightwish, Epica)
19. **thrash-metal** - Thrash metal (Metallica, Slayer)

## 📋 Catégorie "metal" (général)

Tous les autres sous-genres qui ne correspondent pas aux 18 catégories ci-dessus :

- **Groove metal** (Pantera, Lamb of God)
- **Sludge metal** (Mastodon, Eyehategod)
- **Stoner metal** (Sleep, Electric Wizard)
- **Gothic metal** (Paradise Lost, Type O Negative)
- **Neoclassical metal** (Yngwie Malmsteen)
- **Avant-garde metal** (Gorguts, Ulver)
- **Extreme metal** (genre très large)
- **Speed metal** (Motörhead)
- **Glam metal** (Mötley Crüe)
- **Viking metal** (Amon Amarth)
- **Pagan metal** (Moonsorrow)
- **Pirate metal** (Alestorm)
- **Christian metal** (Stryper)
- Et tout autre sous-genre metal non listé

## 🔍 Détection dans le scraper

### Méthode de détection par ordre de priorité :

1. **Mots-clés dans le nom du groupe**
   - Exemple : "Deathcore" → deathcore
   - Exemple : "Architects" → metalcore

2. **Combinaisons de mots**
   - "melodic" + "death" + "metal" → melodic-death-metal
   - "folk" + "metal" → folk-metal

3. **Mots-clés génériques metal**
   - Si détecté comme metal mais aucun sous-genre spécifique → "metal"

### Exemples de classification :

| Nom du groupe            | Sous-genre détecté      | Explication                          |
|--------------------------|-------------------------|--------------------------------------|
| Architects               | metalcore               | Mot-clé "arch"                       |
| Lorna Shore              | deathcore               | Nom connu + thème sombre             |
| Spiritbox                | djent                   | Nom connu                            |
| Iron Maiden              | heavy-metal             | "iron" + "maiden"                    |
| Amon Amarth              | metal                   | Viking metal → catégorie générale    |
| Nightwish                | symphonic-metal         | "symphonic" détecté                  |
| Slayer                   | thrash-metal            | "slayer" keyword                     |
| Electric Wizard          | doom-metal              | "doom" dans recherches               |
| Rammstein                | industrial-metal        | "industrial" détecté                 |
| Mastodon                 | metal                   | Sludge → catégorie générale          |

## ✅ Format standardisé

Tous les sous-genres utilisent le format avec tirets :
- ✅ `death-metal` (correct)
- ❌ `death metal` (incorrect)
- ❌ `deathmetal` (incorrect)

Cela permet une recherche cohérente dans l'API et la base de données.

## 🎯 Utilisations

### Dans le frontend (Metal website.html)
- Liste déroulante avec 19 options
- Recherche par sous-genre exact
- Affichage du genre sur les cartes de concert

### Dans le backend (API)
- Stockage en JSON dans `concerts.db`
- Recherche via paramètre `?subgenre=metalcore`
- Filtrage dans les résultats

### Dans le scraper
- Détection automatique lors du scraping
- Classification intelligente
- Pas besoin de liste hardcodée de groupes
