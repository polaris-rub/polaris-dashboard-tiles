from typing import Dict, Any, Set, Tuple


def get_relevant_entity_ids(
    latest_checkpoint: Dict[str, Any],
    base_level_checkpoint: Dict[str, Dict[str, Any]],
    base_level_engine_name: str,
    *,
    entity_key: str = "blueprints",
    fresh_start: bool = False,
    primary_last_ids_key: str = "last_object_ids",
    secondary_last_id_key: str = "last_object_id",
) -> Tuple[Set[str], Dict[str, Set[str]], Dict[str, Dict[str, Any]]]:
    """
    Determines which entity IDs need to be (re)calculated based on checkpoint comparisons.

    :param latest_checkpoint: A checkpoint dict containing key `entity_key` mapping to a dict of:
        entity_id -> { primary_last_ids_key: { base_level_name: last_id, ... } }
    :param base_level_checkpoint: Mapping from base_level_name to a checkpoint dict containing key `entity_key`
        mapping to a dict of: entity_id -> { secondary_last_id_key: last_id }
    :param fresh_start: If True, all IDs from base-level checkpoints are considered for recalculation.
    :param entity_key: The top-level key for entities in the checkpoint dict.
    :param primary_last_ids_key: The key under each entity in latest_checkpoint for the last IDs map.
    :param secondary_last_id_key: The key under each entity in base_level_checkpoints for the single last ID.
    :return:
        - Dict mapping each base_level_name to its mapping of entity_id -> last_id (from base_level_checkpoints).
    """
    # Extract own checkpoint mapping for entities
    own_entities = latest_checkpoint.get(entity_key, {}) if latest_checkpoint else {}
    # Map entity_id -> its last_ids dict for each base level
    base_level_entities = base_level_checkpoint.get(entity_key, {})
    all_ids_that_need_update ={}
    for key, entity in base_level_entities.items():
        if key not in own_entities.keys():
            all_ids_that_need_update[key] = entity.get("last_object_id", {})
        else:
            last_object_ids = own_entities[key]
            dbg = last_object_ids.get("last_object_ids",{})
            base_level_key= dbg.get(base_level_engine_name, None)
            if base_level_key is None or base_level_key != base_level_entities[key]["last_object_id"]:
                all_ids_that_need_update[key] = entity.get("last_object_id", {})

    return all_ids_that_need_update
