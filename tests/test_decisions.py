"""Validate concrete source-backed decisions and case-specific degradation."""
from service.domain import decisions
from tests.test_cycle import EvidenceCase


class SharedDecisionTests(EvidenceCase):
    def test_validation_rejects_bad_fixture_document(self):
        with self.assertRaises(ValueError):
            decisions.validate(self.sample["initial"]["rows"][-1]["record"])

    def test_foreign_question_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            decisions.query(self.sample["request"]["query"] | {"secret": "not-a-question"})

    def test_issued_quotes_are_exact_indexed_text(self):
        self.seed()
        result = self.find()
        originals = {entry["document"]: entry["record"] for entry in self.sample["initial"]["rows"]}
        self.assertEqual(result["decision"], self.sample["first"])
        self.assertTrue(result["citations"])
        for citation in result["citations"]:
            with self.subTest(document=citation["document"]):
                self.assertEqual(citation["quotation"], originals[citation["document"]]["quotation"])
                self.assertEqual(len(citation["reference"]), 64)
                self.assertEqual(citation["edition"], "morning-edition")

    def test_business_constraints_cannot_be_replaced_with_keywords(self):
        self.seed()
        value = self.find(words="unrelated lexical wording")
        self.assertEqual(value["decision"], self.sample["first"])
        self.action("stage", self.sample["revised"])
        self.publish(self.sample["revised"])
        current = self.find(words="unrelated lexical wording")
        self.assertEqual(current["decision"], self.sample["second"])

    def test_first_query_and_follow_up_differ_after_refinement(self):
        self.seed()
        request = self.sample["request"]
        result = self.call("compare-evidence-questions", request | {"against": request["query"] | self.sample["changes"]})
        self.assertNotEqual(result["first"], result["second"])


class CaptionControlTests(EvidenceCase):
    def test_exact_firmware_upper_boundary_is_excluded(self):
        self.seed()
        self.assertTrue(self.find(firmware=44)["decision"]["issuable"])
        self.assertEqual(self.find(firmware=45)["decision"]["state"], "evidence_unavailable")

    def test_device_specific_step_beats_generic_control_note(self):
        self.seed()
        self.amend("generic-entry", {"control": "generic", "instruction": "进入设置列表。"})
        current = self.find()["decision"]
        self.assertEqual(current["instructions"][0]["instruction"], "按遥控器的字幕键。")

    def test_similar_stage_needs_its_own_operating_steps(self):
        self.seed()
        self.assertEqual(self.find(stage="restoring-captions")["decision"]["state"], "evidence_unavailable")

    def test_distinct_release_tracks_cannot_patch_missing_step(self):
        self.seed()
        replacement = self.sample["initial"]["rows"][2]
        altered = replacement["record"] | {"track": "morning-run"}
        self.patch("change-track", [replacement | {"record": altered}])
        result = self.find()["decision"]
        self.assertEqual(result["state"], "layout_guide_incomplete")
        self.assertEqual(result["missing"], ["confirm"])

    def test_narrower_firmware_window_outranks_broad_same_step_note(self):
        self.seed()
        basis = self.sample["initial"]["rows"][2]
        self.patch("broad-window-edition", [
            basis | {"document": "broad-confirm", "record": basis["record"] | {"phase": [20, 90],
                                                                                "instruction": "宽区间确认。"}}])
        self.patch("narrow-window-edition", [
            basis | {"document": "narrow-confirm", "record": basis["record"] | {"phase": [20, 30],
                                                                                 "instruction": "窄区间确认。"}}])
        current = self.find()["decision"]
        self.assertEqual(current["state"], "self_service_path")
        self.assertEqual(current["instructions"][-1]["instruction"], "窄区间确认。")

    def test_missing_preferred_step_switches_whole_row_to_one_backup_language(self):
        self.seed()
        # A complete English fallback guide for the same question.
        for offset, step in enumerate(("open", "select", "confirm")):
            basis = self.sample["initial"]["rows"][offset]
            self.amend(f"en-{step}", {"locale": "en", "instruction": f"English {step}."}, source_index=offset)
        request = self.sample["request"]
        # Remove the preferred-locale confirm step: the guide must fall back wholesale.
        self.patch("drop-preferred-confirm", [{"operation": "remove", "document": "bulletin-3"}])
        decision = self.call("find-caption-control-playbook", request)["decision"]
        self.assertEqual(decision["state"], "self_service_path")
        self.assertTrue(decision["issuable"])
        self.assertEqual(decision["locale"], "en")
        self.assertTrue(decision["fallback"])
        self.assertEqual(len(decision["instructions"]), 3)
        self.assertTrue(all("English" in item["instruction"] for item in decision["instructions"]))

    def test_preferred_locale_step_conflict_holds_card_even_with_full_fallback(self):
        self.seed()
        # A complete English fallback guide for the same question.
        for offset, step in enumerate(("open", "select", "confirm")):
            basis = self.sample["initial"]["rows"][offset]
            self.amend(f"en-{step}", {"locale": "en", "instruction": f"English {step}."}, source_index=offset)
        request = self.sample["request"] | {"query": self.sample["request"]["query"]}
        before = self.call("find-caption-control-playbook", request)["decision"]
        self.assertEqual(before["state"], "self_service_path")
        self.assertEqual(before["locale"], "zh-cn")
        # Two distinct equal-precision preferred-locale corrections for one step.
        basis = self.sample["initial"]["rows"][2]
        slip_a = basis | {"document": "slip-a", "record": basis["record"] | {"instruction": "确认键甲版。"}}
        slip_b = basis | {"document": "slip-b", "record": basis["record"] | {"instruction": "确认键乙版。"}}
        self.patch("double-correction", [slip_a, slip_b])
        decision = self.call("find-caption-control-playbook", request)["decision"]
        self.assertEqual(decision["state"], "layout_steps_conflict")
        self.assertFalse(decision["issuable"])
        self.assertEqual(decision["locale"], "zh-cn")
        self.assertEqual(decision["conflicts"], ["confirm"])
