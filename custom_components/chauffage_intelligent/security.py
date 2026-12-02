"""Security rules and status computation for Chauffage Intelligent.

L'état de sécurité est désormais calculé par pièce, sans mémoire :
il reflète toujours l'état réel courant (pas de "réarmement" nécessaire).

Niveaux : gris (chauffage éteint) / vert (ok) / orange (pièce trop froide
ou trop chaude) / rouge (panne : le chauffage de la pièce est bloqué).

Seul le défaut « la température ne monte pas » (cf. heating_monitor.py) a
une mémoire : il reste rouge jusqu'au réarmement manuel de la pièce. Toutes
les autres causes sont recalculées en continu.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util

from .calculations import is_room_cold, is_room_hot
from .const import (
    CONF_BOILER_ENTITY,
    CONF_CLIMATE,
    CONF_DOOR_SENSOR,
    CONF_HEATER_ENTITY,
    CONF_TEMP_EXT,
    CONF_TEMP_INT,
    DOMAIN,
    ENTRY_TYPE,
    ENTRY_TYPE_CENTRAL,
    SECURITY_STATE_CRITICAL,
    SECURITY_STATE_OFF,
    SECURITY_STATE_OK,
    SECURITY_STATE_WARNING,
    UNAVAILABLE_GRACE_MINUTES,
    VALVE_CLOSED_TEMP,
)

_LOGGER = logging.getLogger(__name__)

# Problèmes déjà signalés dans le journal : un même problème n'est logué
# qu'une fois tant qu'il persiste (le calcul de sécurité tourne toutes les
# 5 secondes, sans cela le journal serait saturé). L'état reste visible via
# le capteur de sécurité (rouge + attribut "raisons").
_REPORTED: set[str] = set()


def _warn_once(key: str, message: str, *args) -> None:
    """Logue un avertissement une seule fois tant que le problème persiste."""

    if key in _REPORTED:
        return

    _REPORTED.add(key)
    _LOGGER.warning(message, *args)


def _clear_reported(key: str) -> None:
    """Le problème a disparu : il pourra être re-signalé s'il revient."""

    if key in _REPORTED:
        _REPORTED.discard(key)
        _LOGGER.info("[Sécurité] Problème résolu (%s)", key)


# Entités dont la panne ne met pas la pièce en danger : elles donnent une
# alerte orange, pas rouge, et ne bloquent pas le chauffage.
# - capteur extérieur : ne sert qu'à affiner le temps de chauffe ;
# - capteur de fenêtre/porte : indisponible, il ne change déjà rien (ni
#   coupure, ni remise en chauffe).
NON_CRITICAL_KEYS = (CONF_TEMP_EXT, CONF_DOOR_SENSOR)


def _unavailable_too_long(state: State) -> bool:
    """True si l'entité est unknown/unavailable depuis plus du délai de grâce.

    Une micro-coupure (appareil sur pile qui perd la liaison quelques
    secondes) ne déclenche donc plus d'alerte.
    """

    return dt_util.utcnow() - state.last_changed >= timedelta(
        minutes=UNAVAILABLE_GRACE_MINUTES
    )


def _valve_closed_by_integration(
    hass: HomeAssistant, room_entry: ConfigEntry, state: State
) -> bool:
    """True si une vanne en « off » a été fermée par l'intégration elle-même.

    Beaucoup de têtes thermostatiques passent d'elles-mêmes en mode « off »
    quand on leur envoie la consigne de fermeture (VALVE_CLOSED_TEMP). Ce
    n'est alors pas une coupure manuelle. Le scheduler de la pièce mémorise
    s'il a fermé la vanne ; à défaut (scheduler pas encore prêt), une
    consigne égale à la consigne de fermeture suffit.
    """

    scheduler = (
        hass.data.get(DOMAIN, {}).get(room_entry.entry_id, {}).get("scheduler")
    )

    if scheduler is not None and scheduler.valve_closed_by_us is not None:
        return scheduler.valve_closed_by_us

    try:
        return abs(float(state.attributes.get("temperature")) - VALVE_CLOSED_TEMP) < 0.05
    except (TypeError, ValueError):
        return False


def _get_central_boiler_entity(hass: HomeAssistant) -> str | None:
    """Récupère l'entité chaudière déclarée dans la config centrale (si configurée)."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        config = {**entry.data, **entry.options}
        if config.get(ENTRY_TYPE) == ENTRY_TYPE_CENTRAL:
            return config.get(CONF_BOILER_ENTITY)

    return None


def _central_boiler_problem(hass: HomeAssistant) -> str | None:
    """Retourne le problème de la chaudière centrale (si configurée), ou None."""
    boiler_entity = _get_central_boiler_entity(hass)

    if not boiler_entity:
        return None

    state = hass.states.get(boiler_entity)

    if state is None:
        _warn_once(
            f"boiler_missing:{boiler_entity}",
            "[Sécurité] Entité chaudière introuvable dans HA : %s",
            boiler_entity,
        )
        return f"Chaudière introuvable : {boiler_entity}"

    if state.state in ("unknown", "unavailable"):
        if not _unavailable_too_long(state):
            return None

        _warn_once(
            f"boiler_unavailable:{boiler_entity}",
            "[Sécurité] Chaudière indisponible : %s (état : %s)",
            boiler_entity,
            state.state,
        )
        return f"Chaudière indisponible : {boiler_entity}"

    _clear_reported(f"boiler_missing:{boiler_entity}")
    _clear_reported(f"boiler_unavailable:{boiler_entity}")

    return None


def _room_problems(
    hass: HomeAssistant,
    room_entry: ConfigEntry,
    config: dict,
    heating_should_be_active: bool,
) -> tuple[list[str], list[str]]:
    """Problèmes des capteurs, de la vanne/l'interrupteur et du capteur de porte.

    Retourne (problèmes critiques -> rouge, avertissements -> orange).

    La disponibilité (introuvable/unknown/unavailable) est vérifiée en tout
    temps, été comme hiver, pour détecter une panne avant même le premier
    besoin de chauffe. Une indisponibilité n'est signalée qu'au-delà du
    délai de grâce (UNAVAILABLE_GRACE_MINUTES). Le capteur extérieur et le
    capteur de porte ne donnent qu'un avertissement (orange).

    La vanne "coupée manuellement" (hvac_mode off alors qu'elle devrait
    chauffer) n'est un problème que si le chauffage est censé être actif
    ET que ce n'est pas l'intégration qui l'a fermée.
    """
    problems: list[str] = []
    warnings: list[str] = []

    for key in (
        CONF_TEMP_INT,
        CONF_TEMP_EXT,
        CONF_HEATER_ENTITY,
        CONF_DOOR_SENSOR,
    ):
        entity_id = config.get(key)

        if not entity_id:
            continue

        target = warnings if key in NON_CRITICAL_KEYS else problems
        state = hass.states.get(entity_id)

        if state is None:
            _warn_once(
                f"missing:{entity_id}",
                "[Sécurité] Entité introuvable dans HA : %s",
                entity_id,
            )
            target.append(f"Entité introuvable : {entity_id}")
            continue

        if state.state in ("unknown", "unavailable"):
            # Micro-coupure : on attend la fin du délai de grâce.
            if not _unavailable_too_long(state):
                continue

            _warn_once(
                f"unavailable:{entity_id}",
                "[Sécurité] Entité indisponible : %s (état : %s)",
                entity_id,
                state.state,
            )
            target.append(f"Entité indisponible : {entity_id}")
            continue

        # Entité de nouveau disponible : on réinitialise ses signalements.
        _clear_reported(f"missing:{entity_id}")
        _clear_reported(f"unavailable:{entity_id}")

        if key == CONF_HEATER_ENTITY:
            manually_off = (
                heating_should_be_active
                and entity_id.startswith("climate.")
                and state.state == "off"
                and not _valve_closed_by_integration(hass, room_entry, state)
            )

            if manually_off:
                _warn_once(
                    f"manual_off:{entity_id}",
                    "[Sécurité] Vanne coupée manuellement : %s",
                    entity_id,
                )
                problems.append(f"Vanne coupée manuellement : {entity_id}")
            else:
                _clear_reported(f"manual_off:{entity_id}")

    return problems, warnings


def get_room_critical_entities(hass: HomeAssistant, room_entry: ConfigEntry) -> list[str]:
    """Retourne les entités à surveiller pour la sécurité d'une pièce (thermostat, capteurs, vanne, porte, chaudière)."""
    config = {**room_entry.data, **room_entry.options}
    entities: set[str] = set()

    for key in (
        CONF_CLIMATE,
        CONF_TEMP_INT,
        CONF_TEMP_EXT,
        CONF_HEATER_ENTITY,
        CONF_DOOR_SENSOR,
    ):
        entity_id = config.get(key)

        if entity_id:
            entities.add(entity_id)

    boiler_entity = _get_central_boiler_entity(hass)

    if boiler_entity:
        entities.add(boiler_entity)

    entities.add("switch.chauffage_general")

    return list(entities)


def _get_room_monitor(hass: HomeAssistant, room_entry: ConfigEntry):
    """Retourne le suivi de montée en température de la pièce, s'il existe."""
    return hass.data.get(DOMAIN, {}).get(room_entry.entry_id, {}).get("monitor")


def compute_room_security(
    hass: HomeAssistant, room_entry: ConfigEntry
) -> tuple[str, list[str]]:
    """Calcule l'état de sécurité courant d'une pièce et ses raisons.

    Retourne (état gris/vert/orange/rouge, liste des raisons). Aucune
    mémoire, sauf le défaut verrouillé de montée en température, qui reste
    rouge jusqu'au réarmement de la pièce.

    La disponibilité des capteurs/vanne/chaudière est vérifiée en tout
    temps (été comme hiver), pas seulement quand le chauffage tourne, pour
    ne pas découvrir une panne seulement au premier démarrage hivernal.

    Orange : chauffage censé être actif et pièce trop froide (température
    <= consigne - écart froid) ou trop chaude (température > consigne +
    écart chaud, thermostat en chauffe, ou chaudière en chauffe avec la
    vanne de la pièce ouverte).
    """
    config = {**room_entry.data, **room_entry.options}
    climate_entity = config.get(CONF_CLIMATE)
    climate_state = hass.states.get(climate_entity) if climate_entity else None

    if climate_state is None or climate_state.state in ("unknown", "unavailable"):
        _warn_once(
            f"thermostat:{climate_entity}",
            "[Sécurité] Thermostat introuvable ou indisponible : %s",
            climate_entity,
        )
        return (
            SECURITY_STATE_CRITICAL,
            [f"Thermostat introuvable ou indisponible : {climate_entity}"],
        )

    _clear_reported(f"thermostat:{climate_entity}")

    switch_state = hass.states.get("switch.chauffage_general")
    master_on = switch_state is not None and switch_state.state == "on"
    room_on = climate_state.state != "off"
    heating_should_be_active = master_on and room_on

    problems, sensor_warnings = _room_problems(
        hass, room_entry, config, heating_should_be_active
    )

    boiler_problem = _central_boiler_problem(hass)

    if boiler_problem:
        problems.append(boiler_problem)

    monitor = _get_room_monitor(hass, room_entry)

    if monitor is not None and monitor.fault:
        problems.append(monitor.fault_label)

    if problems:
        return SECURITY_STATE_CRITICAL, problems

    # Capteur secondaire en panne (extérieur, porte) : orange, même
    # chauffage éteint, pour ne pas découvrir la panne seulement l'hiver.
    if not heating_should_be_active:
        if sensor_warnings:
            return SECURITY_STATE_WARNING, sensor_warnings

        return SECURITY_STATE_OFF, []

    warnings: list[str] = list(sensor_warnings)

    if is_room_cold(hass, config):
        warnings.append("Pièce froide")

    if is_room_hot(hass, config):
        warnings.append("Pièce chaude")

    if warnings:
        return SECURITY_STATE_WARNING, warnings

    return SECURITY_STATE_OK, []


def compute_room_security_state(hass: HomeAssistant, room_entry: ConfigEntry) -> str:
    """Calcule l'état de sécurité courant d'une pièce (gris/vert/orange/rouge)."""
    return compute_room_security(hass, room_entry)[0]
