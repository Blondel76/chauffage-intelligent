# Changelog

## [1.8.0] - 2026-11-30

Moins de fausses alertes rouges.

### Modifié
- **Défaut « la température ne monte pas »** : nouvelles valeurs par défaut
  **30 min / 0,3 °C** (au lieu de 10 min / 0,2 °C), plus réalistes pour un
  chauffage gaz (ouverture de la vanne, radiateur froid, capteurs Zigbee qui
  remontent peu souvent). Les pièces qui avaient encore exactement les anciennes
  valeurs par défaut sont migrées automatiquement ; une valeur réglée à la main
  est conservée.
- **Défaut « chauffe trop longue »** : le temps de chauffe estimé vise
  désormais consigne + tolérance haute (comme le thermostat), et la marge
  fixe passe de 10 à 20 min.
- **Indisponibilité d'une entité** : une alerte n'est levée qu'après
  **5 minutes** d'indisponibilité continue (les micro-coupures Zigbee/Z-Wave
  n'alertent plus).
- **Capteur extérieur et capteur de fenêtre/porte** : en panne, ils donnent
  une alerte **orange** (le chauffage continue) au lieu de rouge.

### Corrigé
- Fausse alerte **« Vanne coupée manuellement »** avec les têtes
  thermostatiques qui passent d'elles-mêmes en mode `off` quand
  l'intégration les ferme (consigne 7 °C). Une telle vanne est désormais
  remise en mode chauffe automatiquement quand la pièce en a besoin.
- Une commande refusée par une vanne ou un interrupteur ne fait plus
  remonter d'erreur en boucle : elle est loguée et renvoyée à la passe
  suivante.

## [1.7.3] et antérieures

Voir les releases GitHub.
