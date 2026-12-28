<div align="center">

# 🔥 Chauffage Intelligent

**Intégration Home Assistant pour un pilotage intelligent du chauffage, pièce par pièce**

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge&logo=homeassistantcommunitystore)](https://github.com/hacs/integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1%2B-41BDF5.svg?style=for-the-badge&logo=home-assistant)](https://www.home-assistant.io/)
[![Version](https://img.shields.io/github/v/release/Blondel76/chauffage-intelligent?style=for-the-badge)](https://github.com/Blondel76/chauffage-intelligent/releases)
[![License](https://img.shields.io/github/license/Blondel76/chauffage-intelligent?style=for-the-badge)](LICENSE)
[![Issues](https://img.shields.io/github/issues/Blondel76/chauffage-intelligent?style=for-the-badge)](https://github.com/Blondel76/chauffage-intelligent/issues)

</div>

---

## 📖 Sommaire

- [Présentation](#-présentation)
- [Aperçu](#-aperçu)
- [Fonctionnalités](#-fonctionnalités)
- [Fonctionnement](#-fonctionnement)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Carte Lovelace](#-carte-lovelace-optionnelle)
- [Entités créées](#-entités-créées)
- [Groupes de pièces](#-groupes-de-pièces)
- [Sécurité](#-sécurité)
- [Exemples d'automatisations](#-exemples-dautomatisations)
- [FAQ](#-faq)
- [Contribuer](#-contribuer)
- [Licence](#-licence)

---

## 🧭 Présentation

**Chauffage Intelligent** est une intégration personnalisée pour [Home Assistant](https://www.home-assistant.io/) qui pilote le chauffage pièce par pièce (gaz ou électrique), en tenant compte :

- de la température intérieure/extérieure de chaque pièce,
- d'un **planning horaire par mode** (jour/nuit/absence/vacances...) piloté par un `input_select` central,
- d'un **coefficient d'inertie thermique auto-apprenant**, propre à chaque pièce,
- de l'**ouverture des fenêtres/portes** (coupure automatique du chauffage),
- d'un **partage de chaleur entre pièces reliées** (groupes de pièces ouvertes entre elles),
- d'une **supervision de sécurité en temps réel** par pièce,
- de la **régulation globale de la chaudière** en fonction des besoins réels des pièces.

> 💡 Pensé pour les logements chauffés au gaz (vannes/thermostats pilotés) comme à l'électrique (radiateurs pilotés par interrupteur), avec une configuration 100 % via l'interface Home Assistant — aucun YAML requis.

---

## 🖼️ Aperçu

<div align="center">

| Vue d'ensemble d'une pièce | Historique de la dérive thermique |
|:---:|:---:|
| ![Dashboard d'une pièce](images/screenshot-dashboard-piece.png) | ![Historique dérive](images/screenshot-historique-derive.png) |

| Configuration centrale | Sécurité en temps réel |
|:---:|:---:|
| ![Configuration centrale](images/screenshot-config-centrale.png) | ![Sécurité pièce](images/screenshot-securite.png) |

</div>


---

## ✨ Fonctionnalités

- 🏠 **Configuration par pièce** : chaque pièce a son propre thermostat, ses capteurs, son planning et son apprentissage.
- 🕓 **Plannings par mode** : autant de plannings que d'options dans votre sélecteur de mode (`input_select`), éditables directement dans l'intégration.
- 🧠 **Coefficient auto-apprenant** : le temps de chauffe estimé s'affine automatiquement à partir de la dérive de température réellement observée.
- ⏱️ **Anticipation du chauffage** : calcule l'heure de démarrage idéale pour atteindre la consigne pile à l'heure du planning.
- 🪟 **Coupure fenêtre/porte** : coupe le chauffage d'une pièce dès qu'une fenêtre/porte s'ouvre (capteur dédié ou interrupteur manuel).
- 🔗 **Groupes de pièces** : les pièces thermiquement ouvertes entre elles (ex. salon + cuisine ouverte) peuvent se réchauffer mutuellement.
- 🔥 **Chaudière centrale pilotée automatiquement** : ne tourne que si au moins une pièce a réellement besoin de chauffer.
- 🛡️ **Sécurité par pièce en temps réel** : un capteur `gris/vert/rouge` détecte immédiatement une panne (capteur indisponible, vanne coupée manuellement, chaudière HS...) et bloque le chauffage de la pièce concernée si besoin.
- 💧 **Aération & humidité** *(optionnel, si vos capteurs le permettent)* : recommandation d'aération basée sur l'humidité absolue intérieure/extérieure, et niveau d'humidité intérieure qualifié.
- 🧩 **100 % config flow** : ajout, modification et suppression des pièces, groupes et de la configuration centrale entièrement via l'UI.

---

## ⚙️ Fonctionnement

```mermaid
flowchart TD
    A["Sélecteur de mode<br/>(input_select)"] --> B["Résolveur de planning<br/>PlanningResolver"]
    B --> C["Heure planning /<br/>Heure anticipée"]
    C --> D["Scheduler de la pièce<br/>ChauffageScheduler"]
    D -->|"applique le preset"| E["Thermostat climate<br/>de la pièce"]
    E -->|"hvac_action = heating ?"| F["Vanne / interrupteur<br/>du radiateur"]
    G["Capteur fenêtre/porte"] -->|"ouverte"| D
    H["Groupe de pièces"] -->|"partage de chaleur"| D
    F --> I["Mise à jour<br/>de la chaudière centrale"]
    J["Sécurité de la pièce"] -->|"rouge = blocage"| F
```

1. Le **sélecteur de mode** central (`input_select`) détermine quel planning est actif pour chaque pièce.
2. Le **résolveur de planning** (`PlanningResolver`) traduit le mode courant en planning horaire pour la pièce.
3. Le **scheduler** de la pièce applique le bon preset au thermostat à l'heure anticipée (calculée à partir du coefficient d'inertie).
4. Dès que le thermostat demande à chauffer (`hvac_action = heating`), le scheduler ouvre la vanne ou l'interrupteur du radiateur — sauf si la pièce est en **alarme sécurité rouge**, ou si une **fenêtre/porte est ouverte**.
5. Si une pièce **idle** est reliée à une pièce en train de chauffer via un **groupe**, elle peut en profiter pour se réchauffer si son écart à la consigne dépasse le seuil du groupe.
6. Le **capteur `derive`** mesure la vitesse réelle de montée en température, ce qui permet au **coefficient** de s'auto-ajuster pour affiner les prochaines estimations.
7. À chaque changement de pièce, la **chaudière centrale** est réévaluée : elle ne tourne que si au moins une pièce chauffe réellement (vanne/interrupteur ouvert).

---

## 📦 Installation

### Via HACS (recommandé)

1. Ouvrez **HACS** dans Home Assistant.
2. Menu **⋮** → **Dépôts personnalisés**.
3. Ajoutez `https://github.com/Blondel76/chauffage-intelligent` en catégorie **Intégration**.
4. Recherchez **Chauffage Intelligent** dans HACS et installez-le.
5. Redémarrez Home Assistant.

### Installation manuelle

1. Téléchargez la dernière release depuis [GitHub Releases](https://github.com/Blondel76/chauffage-intelligent/releases).
2. Copiez le dossier `chauffage_intelligent` dans `config/custom_components/`.
3. Redémarrez Home Assistant.

---

## 🛠️ Configuration

Toute la configuration se fait depuis **Paramètres → Appareils et services → Ajouter une intégration → Chauffage Intelligent**.

### 1. Configuration centrale *(obligatoire, une seule fois)*

| Champ | Description |
|---|---|
| Sélecteur de mode | `input_select` définissant les modes (Jour, Nuit, Absence...) |
| Type de chauffage | Gaz ou Électrique |
| Chaudière | Entité `switch` ou `climate` pilotant la chaudière *(optionnel si électrique)* |

### 2. Ajout d'une pièce

| Champ | Description |
|---|---|
| Zone (area) | Zone Home Assistant correspondant à la pièce |
| Température extérieure | Capteur de température extérieure |
| Température intérieure | Capteur de température de la pièce |
| Thermostat de la pièce | Entité `climate` de la pièce |
| Vanne ou interrupteur du radiateur | `climate` (vanne, chauffage gaz) ou `switch` (chauffage électrique) |
| Capteur de porte/fenêtre *(optionnel)* | Si absent, un interrupteur manuel `switch.fenetre_ouverte_<pièce>` est créé |

Puis, un planning est demandé **pour chaque mode existant** dans votre sélecteur, au format :

```
07h00|confort, 22h30|eco, 23h30|hors_gel
```

#### Réglages de la pièce

Une fois la pièce créée, ses réglages se modifient via **Configurer** sur l'entrée de la pièce :

<div align="center">

![Options d'une pièce](images/screenshot-options-piece.png)

</div>

| Réglage | Défaut | Description |
|---|---|---|
| Écart pièce froide | 1 °C | Sous la consigne, la pièce est signalée « froide » (orange) |
| Écart pièce chaude | 0,5 °C | Au-dessus de la consigne, la pièce est signalée « chaude » (orange) |
| Délai sans montée de température | 30 min | Temps laissé à la pièce pour se réchauffer avant de déclarer un défaut |
| Gain minimal de température | 0,3 °C | Gain attendu pendant ce délai |
| Tolérance basse du thermostat | 0,3 °C | La chauffe démarre à consigne − tolérance basse |
| Tolérance haute du thermostat | 0 °C | La chauffe s'arrête à consigne + tolérance haute |
| Durée minimale entre deux changements chauffe/repos | 2 min | Protège la vanne et le relais des cycles trop courts |
| Seuils d'humidité (élevée / très élevée / excessive) | 60 / 65 / 70 % | Niveaux du capteur `sensor.humidite_<pièce>` |
| Activer le mode boost | non | Ajoute un interrupteur `switch.boost_<pièce>` (preset et durée réglables) |

### 3. Ajout d'un groupe *(optionnel)*

Permet de relier des pièces thermiquement ouvertes (ex. cuisine ouverte sur le salon) afin qu'elles se réchauffent mutuellement.

| Champ | Description |
|---|---|
| Nom du groupe | Nom libre |
| Pièces du groupe | Sélection parmi les pièces déjà configurées |
| Seuil de température | Écart (°C) toléré avant de déclencher le partage de chaleur |

---

## 🃏 Carte Lovelace *(optionnelle)*

Une carte dédiée est disponible dans un dépôt séparé : **[chauffage-intelligent-card](https://github.com/Blondel76/chauffage-intelligent-card)**. Elle s'appuie sur les entités créées par l'intégration et se configure entièrement depuis l'éditeur de tableau de bord.

<div align="center">

![Carte d'une pièce](images/screenshot-dashboard-piece.png)

</div>

### Installation via HACS

1. Dans HACS, menu **⋮ → Dépôts personnalisés**.
2. Ajoutez `https://github.com/Blondel76/chauffage-intelligent-card` avec la catégorie **Dashboard**.
3. Recherchez **Chauffage intelligent card**, installez-la puis rechargez la page du navigateur.

### Les trois cartes

| Carte | Type | Réglages |
|---|---|---|
| **Pièce** — thermostat, consigne, temps de chauffe du jour, humidité, aération, fenêtre | `custom:chauffage-intelligent-card` | `area` : la pièce |
| **Central** — marche/arrêt général, pièces en chauffe, mode de la maison, chaudière | `custom:chauffage-intelligent-central-card` | Aucun : tout est lu dans la configuration centrale |
| **Pièce sans thermostat** — température, humidité, aération et fenêtre | `custom:chauffage-intelligent-sensor-card` | `name`, `area`, `temperature_entity`, `humidity_entity`, `window_entity` |

Exemple en YAML :

```yaml
type: custom:chauffage-intelligent-card
area: bureau_salle_de_jeux
```

`area` est l'identifiant de la pièce, celui qu'on retrouve dans ses entités (`sensor.securite_bureau_salle_de_jeux`...). L'éditeur visuel le propose dans une liste.

> 💡 Les cartes gardent toujours le thème sombre, quel que soit le thème de votre profil.

---

## 📊 Entités créées

### Par pièce

| Entité | Domaine | Description |
|---|---|---|
| `sensor.temps_de_chauffe_<pièce>` | sensor | Temps de chauffe estimé (min) |
| `sensor.derive_<pièce>` | sensor | Vitesse de variation de température (°C/min) |
| `sensor.heure_planning_<pièce>` | sensor | Prochain créneau du planning actif |
| `sensor.heure_planning_precedent_<pièce>` | sensor | Créneau précédent du planning actif |
| `sensor.heure_anticipee_<pièce>` | sensor | Heure de démarrage anticipée du chauffage |
| `sensor.securite_<pièce>` | sensor | État de sécurité : `gris` / `vert` / `rouge` |
| `sensor.aeration_<pièce>` | sensor | Recommandation d'aération *(si capteurs d'humidité disponibles)* |
| `sensor.humidite_<pièce>` | sensor | Niveau d'humidité intérieure *(si capteur d'humidité disponible)* |
| `number.coefficient_<pièce>` | number | Coefficient d'inertie thermique, auto-appris |
| `switch.fenetre_ouverte_<pièce>` | switch | Interrupteur manuel *(si aucun capteur de porte/fenêtre configuré)* |

### Globales

| Entité | Domaine | Description |
|---|---|---|
| `switch.chauffage_general` | switch | Interrupteur maître : coupe/active le chauffage de toutes les pièces |

---

## 🔗 Groupes de pièces

Un groupe permet à une pièce **idle** (qui n'a pas besoin de chauffer selon sa propre consigne) de profiter de la chaleur d'une pièce voisine **en train de chauffer**, tant que l'écart entre sa température et sa consigne dépasse le seuil défini pour le groupe. Idéal pour les espaces ouverts (cuisine américaine, mezzanine, couloir non cloisonné...).

---

## 🛡️ Sécurité

Chaque pièce dispose d'un capteur `sensor.securite_<pièce>` recalculé **en continu**. L'attribut `raisons` donne la cause de l'alerte.

| État | Signification |
|---|---|
| 🔘 **Gris** | Chauffage éteint pour la pièce (normal, pas d'alerte) |
| 🟢 **Vert** | Tout fonctionne normalement |
| 🟠 **Orange** | Pièce trop froide ou trop chaude, ou capteur secondaire (extérieur, fenêtre/porte) en panne — le chauffage continue |
| 🔴 **Rouge** | Problème détecté — le chauffage de la pièce est **automatiquement bloqué** |

Le passage au rouge est déclenché par :
- le capteur de température intérieure introuvable, ou indisponible depuis plus de **5 minutes**,
- une vanne/interrupteur du radiateur introuvable, indisponible depuis plus de 5 minutes, ou coupée manuellement alors que le chauffage devrait être actif,
- une chaudière centrale introuvable ou indisponible depuis plus de 5 minutes,
- un défaut de montée en température (voir ci-dessous), qui reste rouge jusqu'au réarmement de la pièce.

> 💡 Les micro-coupures des appareils Zigbee/Z-Wave (quelques secondes ou minutes) ne déclenchent plus d'alerte. Une vanne que l'intégration a fermée et qui passe d'elle-même en mode `off` n'est pas considérée comme « coupée manuellement » : elle est remise en chauffe automatiquement quand la pièce en a besoin.

**Défaut de montée en température** (réglable par pièce) : une fois la vanne ouverte et la chaudière en marche, la pièce doit gagner au moins **0,3 °C en 30 minutes** (valeurs par défaut). Un défaut « chauffe trop longue » est aussi déclaré si la chauffe dure nettement plus que le temps estimé (1,5 × l'estimation + 20 min).

---

## 🤖 Exemples d'automatisations

**Notifier en cas d'alerte sécurité sur une pièce :**

```yaml
automation:
  - alias: "Alerte sécurité chauffage"
    trigger:
      - platform: state
        entity_id: sensor.securite_salon
        to: "rouge"
    action:
      - service: notify.mobile_app
        data:
          title: "⚠️ Chauffage salon"
          message: "Problème détecté, le chauffage a été coupé automatiquement."
```

**Notifier une recommandation d'aération :**

```yaml
automation:
  - alias: "Aération recommandée"
    trigger:
      - platform: state
        entity_id: sensor.aeration_salle_de_bain
        to: "Aération recommandée"
    action:
      - service: notify.mobile_app
        data:
          message: "Pensez à aérer la salle de bain 🪟"
```

---

## ❓ FAQ

**Puis-je utiliser cette intégration sans chaudière centrale ?**
Oui — laissez le champ « Chaudière » vide dans la configuration centrale (typiquement en chauffage électrique).

**Que se passe-t-il si je n'ai pas de capteur d'humidité ?**
Les capteurs `Aération` et `Humidité` passent simplement à l'état `unknown` ; le reste de l'intégration fonctionne normalement.

**Puis-je modifier le planning d'une pièce après coup ?**
Oui, via **Configurer** sur l'entrée de la pièce concernée dans la liste des intégrations.

---

## 🤝 Contribuer

Les contributions sont les bienvenues !

1. Forkez le dépôt
2. Créez une branche (`git checkout -b feature/ma-fonctionnalite`)
3. Commitez vos changements
4. Ouvrez une **Pull Request**

Pour signaler un bug ou proposer une idée, utilisez les [Issues GitHub](https://github.com/Blondel76/chauffage-intelligent/issues).

---

## 📄 Licence

Distribué sous licence indiquée dans le fichier [LICENSE](LICENSE).

---

<div align="center">

Développé avec ❤️ pour la communauté Home Assistant francophone

</div>
