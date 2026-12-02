"""Tests fuer stream_local_file, main (Lokalmodus) und reset_server_data.

Kein Netzwerk: ResultFetcher, save_results und input werden ersetzt.
"""
import contextlib
import io
import json
import os
import tempfile
from unittest import TestCase
from unittest.mock import patch

import main as engine
from main import (
    stream_local_file, passes_filters, reset_server_data, ENGAGEMENT_TYPES,
    BASE_FILTERS, VERB_ACCESSED_URI, COURSE_TYPE_URI,
)

ROLES_KEY = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles"


def stmt(ts, course_id="5", role="student", platform="Moodle"):
    return {
        "timestamp": ts,
        "context": {
            "platform": platform,
            "extensions": {ROLES_KEY: role},
            "contextActivities": {"grouping": [{
                "definition": {"type": COURSE_TYPE_URI},
                "id": f"https://moodle.example.de/course/view.php?id={course_id}",
            }]},
        },
        "verb": {"id": VERB_ACCESSED_URI},
        "object": {"definition": {"type": ENGAGEMENT_TYPES[0]}},
    }


def write_json(directory, payload, name="statements.json"):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return path


def read_json(directory, name):
    with open(os.path.join(directory, name), encoding="utf-8") as fh:
        return json.load(fh)


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


class TestPassesFiltersPlatform(TestCase):
    def test_platform_filter_accepts_and_rejects(self):
        flt = [{"key": "context.platform", "values": ["Moodle"]}]
        self.assertTrue(passes_filters(stmt("2020-03-04T14:30:00Z", platform="Moodle"), flt))
        self.assertFalse(passes_filters(stmt("2020-03-04T14:30:00Z", platform="Other"), flt))


class TestStreamLocalFile(TestCase):
    def process(self, cache, s):
        return engine.process_statement(cache, s, ENGAGEMENT_TYPES, BASE_FILTERS)

    def test_array_file_writes_course_result_and_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp, quiet():
            path = write_json(tmp, [stmt("2020-03-04T14:30:00Z"), stmt("2020-03-04T20:00:00Z")])
            stream_local_file(path, self.process)
            course = read_json(tmp, "result_course_5.json")
            checkpoint = read_json(tmp, "result_central_checkpoint.json")
        self.assertEqual(course["views"]["since_course_begin"], 2)
        self.assertEqual(checkpoint["processed_statement_count"], 2)
        self.assertIn("5", checkpoint["course"])

    def test_object_with_statements_key_is_supported(self):
        with tempfile.TemporaryDirectory() as tmp, quiet():
            path = write_json(tmp, {"statements": [stmt("2020-03-04T14:30:00Z", course_id="9")]})
            stream_local_file(path, self.process)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "result_course_9.json")))

    def test_unsupported_format_raises_value_error(self):
        with tempfile.TemporaryDirectory() as tmp, quiet():
            path = write_json(tmp, {"foo": []})
            with self.assertRaises(ValueError):
                stream_local_file(path, self.process)

    def test_missing_file_raises_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            stream_local_file("/nonexistent/statements.json", self.process)

    def test_checkpoint_is_written_when_threshold_is_reached(self):
        with tempfile.TemporaryDirectory() as tmp, quiet():
            path = write_json(tmp, [stmt("2020-03-04T14:30:00Z") for _ in range(3)])
            stream_local_file(path, self.process, checkpoint_threshold=2)
            checkpoint = read_json(tmp, "result_central_checkpoint.json")
        self.assertEqual(checkpoint["processed_statement_count"], 3)

    def test_ignored_statements_are_counted_but_create_no_course_result(self):
        with tempfile.TemporaryDirectory() as tmp, quiet():
            path = write_json(tmp, [stmt("2020-03-04T14:30:00Z", role="teacher")])
            stream_local_file(path, self.process)
            checkpoint = read_json(tmp, "result_central_checkpoint.json")
            self.assertFalse(os.path.exists(os.path.join(tmp, "result_course_5.json")))
        self.assertEqual(checkpoint["processed_statement_count"], 1)


class TestMainLocalMode(TestCase):
    def test_student_only_by_default(self):
        with tempfile.TemporaryDirectory() as tmp, quiet():
            path = write_json(tmp, [stmt("2020-03-04T14:30:00Z", role="teacher")])
            engine.main("token", "https://polaris.invalid", local_file=path)
            self.assertFalse(os.path.exists(os.path.join(tmp, "result_course_5.json")))

    def test_include_non_students_counts_teacher_events(self):
        with tempfile.TemporaryDirectory() as tmp, quiet():
            path = write_json(tmp, [stmt("2020-03-04T14:30:00Z", role="teacher")])
            engine.main("token", "https://polaris.invalid",
                        include_non_students=True, local_file=path)
            course = read_json(tmp, "result_course_5.json")
        self.assertEqual(course["views"]["since_course_begin"], 1)

    def test_summary_lists_activity_types(self):
        engine.activity_type_counter.clear()
        buffer = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(buffer):
            path = write_json(tmp, [stmt("2020-03-04T14:30:00Z")])
            engine.main("token", "https://polaris.invalid", local_file=path)
        self.assertIn("book", buffer.getvalue())
        engine.activity_type_counter.clear()

    def test_api_mode_delegates_to_stream_statements(self):
        with patch.object(engine, "stream_statements") as streamer, quiet():
            engine.main("token", "https://polaris.invalid")
        streamer.assert_called_once()
        self.assertEqual(streamer.call_args.kwargs["checkpoint_context_id"], "central_checkpoint")

    def test_reset_server_flag_calls_reset_and_skips_processing(self):
        with patch.object(engine, "reset_server_data") as reset, \
                patch.object(engine, "stream_statements") as streamer, quiet():
            engine.main("token", "https://polaris.invalid", reset_server=True)
        reset.assert_called_once_with("https://polaris.invalid", "token")
        streamer.assert_not_called()


class TestResetServerData(TestCase):
    def test_declined_confirmation_changes_nothing(self):
        with patch("builtins.input", return_value="n"), \
                patch.object(engine, "ResultFetcher") as fetcher, \
                patch.object(engine, "save_results") as save, quiet():
            reset_server_data("https://polaris.invalid", "token")
        fetcher.assert_not_called()
        save.assert_not_called()

    def test_confirmed_reset_clears_each_course_and_the_checkpoint(self):
        with patch("builtins.input", return_value="y"), \
                patch.object(engine, "ResultFetcher") as fetcher_cls, \
                patch.object(engine, "save_results") as save, quiet():
            fetcher_cls.return_value.get.return_value = {"course": {"1": {}, "2": {}}}
            reset_server_data("https://polaris.invalid", "token")
        cleared = [call.args[2]["context_id"] for call in save.call_args_list]
        self.assertEqual(cleared, ["course_1", "course_2", "central_checkpoint"])

    def test_errors_are_reported_not_raised(self):
        with patch("builtins.input", return_value="yes"), \
                patch.object(engine, "ResultFetcher", side_effect=RuntimeError("boom")), \
                patch.object(engine, "save_results"):
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                reset_server_data("https://polaris.invalid", "token")
        self.assertIn("Server reset failed", buffer.getvalue())
