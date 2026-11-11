# Verbs
import datetime
import re

GRADED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/graded"
VERB_CREATED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/created"
VERB_UPDATED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/updated"
VERB_STARTED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/started"
VERB_ASSIGNED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/assigned"
VERB_INSPECTED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/inspected"
VERB_SUBMITTED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/submitted"
VERB_REJECTED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/rejected"
VERB_ACCEPTED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/accepted"
VERB_TRANSITIONED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/transitioned"
VERB_USED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/used"
VERB_STOPPED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/stopped"
VERB_GRADED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/graded"
VERB_OPENED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/opened"
VERB_ANSWERED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/answered"
VERB_EXTENDED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/extended"
VERB_PAUSED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/paused"
VERB_RESUMED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/resumed"
VERB_APPLIED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/applied"
VERB_WITHDREW_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/verbs/withdrew"

# Objects
ITEM_ATTEMPT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-attempt"
ITEM_ELEMENT_ATTEMPT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-element-attempt"
ITEM_SNAPSHOT_VARIANT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-snapshot-variant"
ITEM_SNAPSHOT_ELEMENT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-snapshot-element"
ITEM_SNAPSHOT_CONTAINER_ELEMENT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-snapshot-container-element"
ITEM_SNAPSHOT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-snapshot"
ITEM_REVIEW_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-review"
ITEM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item"
BLUEPRINT_ATTEMPT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint-attempt"
ITEM_ELEMENT_ATTEMPT_MANUAL_GRADING_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-element-attempt-manual-grading"

BLUEPRINT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint"
COHORT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/cohort"
COURSE_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/course"
ORGANISATIONAL_UNIT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/organisational-unit"
TERM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/term"

FACULTY_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/faculty"
ASSESSMENT_SYSTEM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/assessment-system"
INSPECTION_REQUEST_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/inspection-request"

CHECKPOINT_CONTEXT_ID = "central_checkpoint"
# Extensions


EXTENSION_BLUEPRINT_ANSWER_ANSWER_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/answer/answer"
EXTENSION_BLUEPRINT_ANSWER_SHUFFLED_ANSWER_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/answer/shuffled-answer"
EXTENSION_BLUEPRINT_ANSWER_UNSHUFFLED_ANSWER_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/answer/unshuffled-answer"
EXTENSION_BLUEPRINT_ANSWER_BINDABLE_ANSWER_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/answer/bindable-answer"
EXTENSION_BLUEPRINT_ANSWER_INVALID_REASON_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/answer/invalid-reason"

EXTENSION_BLUEPRINT_TYPE_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/type"
BLUEPRINT_TYPE_EXAM = "supervised exam"
BLUEPRINT_TYPE_ASSIGNMENT = "self-paced exam"
BLUEPRINT_TYPE_EXERCISE = "self-paced exercise"
EXTENSION_BLUEPRINT_ATTEMPT_STOP_METHOD_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint-attempt/extensions/stop-method"
EXTENSION_BLUEPRINT_ACTOR_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/actor"
EXTENSION_BLUEPRINT_BLUEPRINT_ID_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/blueprint-id"

EXTENSION_ITEM_ITEM_SNAPSHOT_ID_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/item-snapshot-id"
EXTENSION_ITEM_ITEM_ID_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/item-id"
EXTENSION_ITEM_TAGS_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/tags"
EXTENSION_ITEM_COGNITIVE_LEVEL_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/cognitive-level"
COGNITIVE_LEVEL_MEMORIZATION = "memorization"
COGNITIVE_LEVEL_APPLICATION = "application"
COGNITIVE_LEVEL_UNDERSTANDING = "understanding"
EXTENSION_ITEM_FINGERPRINT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/fingerprint"
EXTENSION_ITEM_INPUT_CATEGORY_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/input-category"
EXTENSION_ITEM_BLOCK_CATEGORY_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/block-category"
BLOCK_CATEGORY_CONTAINER = "container"
BLOCK_CATEGORY_CONTENT = "content"
BLOCK_CATEGORY_INPUT = "input"

EXTENSION_ITEM_ELEMENT_TYPE_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/element-type"
EXTENSION_ITEM_CONTENT_TYPES_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/content-types"
EXTENSION_ITEM_ELEMENT_TEXT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/itemElement/extensions/text"
EXTENSION_ITEM_ELEMENT_OPTIONS_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/itemElement/extensions/options"
EXTENSION_ITEM_ELEMENT_SOLUTIONS_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/itemElement/extensions/solutions"
EXTENSION_ITEM_ELEMENTS_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/elements"
EXTENSION_ITEM_ITEM_SNAPSHOT_SEED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/item-snapshot-seed"

EXTENSION_TERM_TERM_IDENTIFIER_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/term/extensions/term-identifier"
EXTENSION_COURSE_TERM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/course/extensions/term"

EXTENSION_BLUEPRINT_AVAILABLE_TIME_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/available-time"
EXTENSION_BLUEPRINT_BLUEPRINT_STATUS_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/blueprint-status"
BLUEPRINT_STATUS_DEVELOPMENT = "development"
BLUEPRINT_STATUS_PUBLISHED = "published"
BLUEPRINT_STATUS_GRADING = "grading"
BLUEPRINT_STATUS_RESULTS = "results"
BLUEPRINT_STATUS_INSPECTION = "inspection"
BLUEPRINT_STATUS_POST_INSPECTION = "post-inspection"
BLUEPRINT_STATUS_INSPECTION_RESULTS = "inspection-results"
BLUEPRINT_STATUS_COMPLETED = "completed"

EXTENSION_BLUEPRINT_ATTEMPT_SERVERS_INSTANCE_ORIGIN_ID_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint-attempt/extensions/servers/instance/origin-id"
EXTENSION_BLUEPRINT_START_FROM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/execution/extensions/start-from"
EXTENSION_BLUEPRINT_START_UNTIL_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/execution/extensions/start-until"
EXTENSION_BLUEPRINT_VISIBLE_UNTIL_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/execution/extensions/visible-until"
EXTENSION_BLUEPRINT_VISIBLE_FROM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/execution/extensions/visible-from"
EXTENSION_BLUEPRINT_SCORE_RAW_OPEN_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/score-raw-open"
EXTENSION_BLUEPRINT_ATTEMPT_SCORE_RAW_CLOSED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint-attempt/extensions/score-raw-closed"

EXTENSION_ITEM_OPEN_MAX_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/open-max"
EXTENSION_ITEM_ATTEMPT_PROGRESS_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item-attempt/extensions/progress"
EXTENSION_BLUEPRINT_ATTEMPT_PROGRESS_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint-attempt/extensions/progress"
EXTENSION_BLUEPRINT_OPEN_MAX_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/open-max"
EXTENSION_ITEM_CLOSED_MAX_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/item/extensions/closed-max"
EXTENSION_BLUEPRINT_CLOSED_MAX_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/closed-max"
EXTENSION_BLUEPRINT_ATTEMPT_ITEMS_IN_LEARNER_ORDER_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint-attempt/extensions/items-in-learner-order"
EXTENSION_BLUEPRINT_ITEM_POSITION_IN_ATTEMPT_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/blueprint/extensions/item-position-in-attempt"

EXTENSION_INSPECTION_VISIBLE_FROM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/inspection/extensions/visible-from"
EXTENSION_INSPECTION_VISIBLE_UNTIL_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/inspection/extensions/visible-until"
EXTENSION_INSPECTION_POSSIBLE_DURATION_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/inspection/extensions/possible-duration"
EXTENSION_ORGANISATIONAL_UNIT_FACULTY_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/organisational-unit/extensions/faculty"
EXTENSION_INSPECTION_RESULTS_VISIBLE_FROM_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/inspection-results/extensions/visible-from"
EXTENSION_INSPECTION_RESULTS_VISIBLE_UNTIL_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/inspection-results/extensions/visible-until"
EXTENSION_INSPECTION_RESULTS_POSSIBLE_DURATION_URI = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/activities/inspection-results/extensions/possible-duration"

# DEPRECATED extension iris: (they are not adhering to the above naming scheme)
AVAILABLE_TIME_URI = EXTENSION_BLUEPRINT_AVAILABLE_TIME_URI
BLUEPRINT_OPEN_MAX_URI = EXTENSION_BLUEPRINT_OPEN_MAX_URI
BLUEPRINT_CLOSED_MAX_URI = EXTENSION_BLUEPRINT_CLOSED_MAX_URI
ITEM_OPEN_MAX_URI = EXTENSION_ITEM_OPEN_MAX_URI
ITEM_CLOSED_MAX_URI = EXTENSION_ITEM_CLOSED_MAX_URI
COGNITIVE_LEVEL_EXT = EXTENSION_ITEM_COGNITIVE_LEVEL_URI
TAGS_EXT = EXTENSION_ITEM_TAGS_URI

# Short forms of ids, that should be used within engines to denote ids such as blueprint_id
BLUEPRINT_ID = "blueprint_id"
ORGANISATIONAL_UNIT_ID = "organisational_unit_id"
ITEM_ID = "item_id"


####################
#  HELP FUNCTIONS  #
####################
def get_object_in_list_by_type(obj_type: str, lst: list):
    """
    This function searches through a list of dictionaries and returns the dictionary
    where the value of the key 'type' matches the given obj_type.

    Parameters:
    - obj_type (str): The type to search for in the dictionaries.
    - lst (list): A list of dictionaries to search through.

    Returns:
    - dict: The dictionary where 'type' matches obj_type, or None if not found.
    """
    return next((dic for dic in lst if dic.get('definition', {}).get('type') == obj_type), None)


def transform_to_semester(timestamp: str) -> str:
    """Converts an ISO 8601 timestamp to a semester string (WiSe or SoSe)."""
    year = int(timestamp[:4])
    month = int(timestamp[5:7])
    if month in [10, 11, 12]:
        return f"WiSe {year}"
    elif month in [1, 2, 3]:
        return f"WiSe {year - 1}"
    elif month in [4, 5, 6, 7, 8, 9]:
        return f"SoSe {year}"
    else:
        raise ValueError("Invalid month in timestamp.")


def remove_until(url: str, substr: str) -> str:
    """Returns the portion of the URL after the given substring; otherwise, returns the URL."""
    index = url.find(substr)
    if index == -1:
        return url
    return url[index + len(substr):]

# Precompile a regex that matches a single digit hour after 'T' or space before ':'
_hour_pattern = re.compile(r'(?<=[T\s])(\d)(?=:)')

def fix_iso_hour(ts: str) -> str:
    """
    Ensure the hour in an ISO-like timestamp is zero-padded.
    Matches single-digit hours after 'T' or space and adds a leading zero.
    """
    return _hour_pattern.sub(lambda m: f"0{m.group(1)}", ts)


def is_before(ts1: str, ts2: str) -> bool:
    """
   Return True if ts1 represents an earlier instant than ts2.

   Args:
       ts1: First ISO-8601 timestamp string with offset (e.g., '2025-05-07T08:55:59.146178+01:00').
       ts2: Second ISO-8601 timestamp string with offset.

   Returns:
       True if ts1 < ts2 (in absolute UTC), False otherwise.
   """
    dt1 = datetime.datetime.fromisoformat(fix_iso_hour(ts1)).astimezone(datetime.timezone.utc)
    dt2 = datetime.datetime.fromisoformat(fix_iso_hour(ts2)).astimezone(datetime.timezone.utc)
    return dt1 < dt2