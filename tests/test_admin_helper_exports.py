import ast
from collections import Counter
import importlib
import inspect
from pathlib import Path
import unittest

from app.api.routes import admin
from app.api.routes import admin_followups
from app.api.routes.admin_followup_session_sync import sync_follow_up_business_session


SPLIT_HELPER_MODULES = [
    "app.api.routes.admin_alert_models",
    "app.api.routes.admin_alert_collections",
    "app.api.routes.admin_alerts",
    "app.api.routes.admin_auto_advance_notice_items",
    "app.api.routes.admin_auto_advance_completion",
    "app.api.routes.admin_auto_advance_drafts",
    "app.api.routes.admin_auto_advance_matching",
    "app.api.routes.admin_auto_advance_session_commits",
    "app.api.routes.admin_auto_advance_log_results",
    "app.api.routes.admin_auto_advance_read_results",
    "app.api.routes.admin_auto_advance_results",
    "app.api.routes.admin_auto_advance_summary",
    "app.api.routes.admin_auto_reply_setting_results",
    "app.api.routes.admin_auto_reply_duplicate_drafts",
    "app.api.routes.admin_auto_reply_partial_refresh",
    "app.api.routes.admin_auto_reply_sent_history",
    "app.api.routes.admin_auto_reply_send_context",
    "app.api.routes.admin_auto_reply_send_failure_actions",
    "app.api.routes.admin_auto_reply_send_log_results",
    "app.api.routes.admin_auto_reply_send_results",
    "app.api.routes.admin_auto_reply_send_read_results",
    "app.api.routes.admin_auto_reply_send_success_actions",
    "app.api.routes.admin_auto_reply_send_validation_actions",
    "app.api.routes.admin_auto_reply_failed_followups",
    "app.api.routes.admin_auto_reply_grouped_text",
    "app.api.routes.admin_auto_reply_location_text",
    "app.api.routes.admin_auto_reply_marker_parsing",
    "app.api.routes.admin_auto_reply_markers",
    "app.api.routes.admin_auto_reply_notice_block_closures",
    "app.api.routes.admin_auto_reply_notice_block_draft_sync",
    "app.api.routes.admin_auto_reply_notice_block_payloads",
    "app.api.routes.admin_auto_reply_notice_block_prompts",
    "app.api.routes.admin_auto_reply_notice_block_upserts",
    "app.api.routes.admin_auto_reply_match_missing_draft_state",
    "app.api.routes.admin_auto_reply_match_followups",
    "app.api.routes.admin_auto_reply_match_missing_drafts",
    "app.api.routes.admin_auto_reply_match_missing_payloads",
    "app.api.routes.admin_auto_reply_match_sessions",
    "app.api.routes.admin_auto_reply_match_validation",
    "app.api.routes.admin_auto_reply_match_session_state",
    "app.api.routes.admin_auto_reply_session_draft_context",
    "app.api.routes.admin_auto_reply_session_draft_opening",
    "app.api.routes.admin_auto_reply_session_draft_payloads",
    "app.api.routes.admin_auto_reply_session_validation_state",
    "app.api.routes.admin_auto_reply_session_validation",
    "app.api.routes.admin_auto_reply_suggested_text",
    "app.api.routes.admin_business_exports",
    "app.api.routes.admin_business_query_filters",
    "app.api.routes.admin_business_resource_items",
    "app.api.routes.admin_business_resource_reads",
    "app.api.routes.admin_cargo_export_rows",
    "app.api.routes.admin_cargo_resource_mutations",
    "app.api.routes.admin_customer_list_results",
    "app.api.routes.admin_customer_summary_records",
    "app.api.routes.admin_customer_summary_results",
    "app.api.routes.admin_customer_filters",
    "app.api.routes.admin_customer_filter_params",
    "app.api.routes.admin_customer_identity",
    "app.api.routes.admin_customer_mutations",
    "app.api.routes.admin_customer_notice_queries",
    "app.api.routes.admin_customer_reply_results",
    "app.api.routes.admin_customer_read_items",
    "app.api.routes.admin_customer_resource_mutations",
    "app.api.routes.admin_dashboard_activity_results",
    "app.api.routes.admin_dashboard_analytics",
    "app.api.routes.admin_dashboard_analytics_values",
    "app.api.routes.admin_dashboard_business_counts",
    "app.api.routes.admin_dashboard_customer_type_counts",
    "app.api.routes.admin_dashboard_match_status_counts",
    "app.api.routes.admin_dashboard_model_counts",
    "app.api.routes.admin_dashboard_notice_match_selection",
    "app.api.routes.admin_dashboard_notice_metric_statuses",
    "app.api.routes.admin_dashboard_percentages",
    "app.api.routes.admin_dashboard_repeat_customers",
    "app.api.routes.admin_dashboard_response_parts",
    "app.api.routes.admin_dashboard_route_count_items",
    "app.api.routes.admin_dashboard_route_counter",
    "app.api.routes.admin_dashboard_route_keys",
    "app.api.routes.admin_dispatch_dedupe_results",
    "app.api.routes.admin_dispatch_map_builders",
    "app.api.routes.admin_dispatch_map_cargo_points",
    "app.api.routes.admin_dispatch_map_driver_point",
    "app.api.routes.admin_dispatch_map_vehicle_point",
    "app.api.routes.admin_driver_export_rows",
    "app.api.routes.admin_driver_resource_mutations",
    "app.api.routes.admin_driver_update_changes",
    "app.api.routes.admin_geo_cache_counts",
    "app.api.routes.admin_geo_cached_points",
    "app.api.routes.admin_geo_operation_log_payloads",
    "app.api.routes.admin_geo_probe_results",
    "app.api.routes.admin_geo_resource_reads",
    "app.api.routes.admin_geo_status_payloads",
    "app.api.routes.admin_geo_status_resolution",
    "app.api.routes.admin_geo_status_snapshot",
    "app.api.routes.admin_geo_sync_selection",
    "app.api.routes.admin_geo_sync",
    "app.api.routes.admin_map_config_key_checks",
    "app.api.routes.admin_map_config_request_details",
    "app.api.routes.admin_map_config_results",
    "app.api.routes.admin_match_dispatch_summary",
    "app.api.routes.admin_match_action_context",
    "app.api.routes.admin_match_action_payloads",
    "app.api.routes.admin_match_notice_action_payloads",
    "app.api.routes.admin_match_export_filters",
    "app.api.routes.admin_match_export_params",
    "app.api.routes.admin_matching_strategy_cache_counts",
    "app.api.routes.admin_matching_map_provider_plan",
    "app.api.routes.admin_match_export_state_fields",
    "app.api.routes.admin_match_dispatch_advice",
    "app.api.routes.admin_match_distance_formatters",
    "app.api.routes.admin_match_eager_loads",
    "app.api.routes.admin_match_geo_missing",
    "app.api.routes.admin_match_notice_effective_status",
    "app.api.routes.admin_match_notice_action_context",
    "app.api.routes.admin_match_notice_action_results",
    "app.api.routes.admin_match_notice_bundle_results",
    "app.api.routes.admin_match_notice_draft_items",
    "app.api.routes.admin_match_notice_draft_item_actions",
    "app.api.routes.admin_match_notice_draft_results",
    "app.api.routes.admin_match_notice_business_readiness",
    "app.api.routes.admin_match_notice_export_rows",
    "app.api.routes.admin_match_notice_guards",
    "app.api.routes.admin_match_notice_item_selection",
    "app.api.routes.admin_match_notice_manual_items",
    "app.api.routes.admin_match_notice_manual_item_actions",
    "app.api.routes.admin_match_notice_manual_precheck",
    "app.api.routes.admin_match_notice_manual_context",
    "app.api.routes.admin_match_notice_manual_results",
    "app.api.routes.admin_match_notice_queue_context",
    "app.api.routes.admin_match_notice_queue_items",
    "app.api.routes.admin_match_notice_queue_target_state",
    "app.api.routes.admin_match_notice_block_followup_sync",
    "app.api.routes.admin_match_notice_send_content_actions",
    "app.api.routes.admin_match_notice_send_draft_content",
    "app.api.routes.admin_match_notice_send_item_actions",
    "app.api.routes.admin_match_notice_send_items",
    "app.api.routes.admin_match_notice_send_result_items",
    "app.api.routes.admin_match_notice_send_results",
    "app.api.routes.admin_match_notice_send_wecom_actions",
    "app.api.routes.admin_match_notice_single_actions",
    "app.api.routes.admin_match_notice_precheck_helpers",
    "app.api.routes.admin_match_notice_recommendation_precheck",
    "app.api.routes.admin_match_notice_readiness_reasons",
    "app.api.routes.admin_match_run_results",
    "app.api.routes.admin_match_read_filter_requirements",
    "app.api.routes.admin_match_read_items",
    "app.api.routes.admin_match_read_notice_sync",
    "app.api.routes.admin_match_read_notice_readiness",
    "app.api.routes.admin_match_read_notice_followups",
    "app.api.routes.admin_match_read_ordered_items",
    "app.api.routes.admin_match_read_payloads",
    "app.api.routes.admin_match_read_param_values",
    "app.api.routes.admin_match_read_python_filtered_items",
    "app.api.routes.admin_match_read_recommended_items",
    "app.api.routes.admin_match_read_runtime",
    "app.api.routes.admin_match_read_selection",
    "app.api.routes.admin_match_rankings",
    "app.api.routes.admin_match_reassign_actions",
    "app.api.routes.admin_match_reassign_helpers",
    "app.api.routes.admin_match_state_conflicts",
    "app.api.routes.admin_match_state_results",
    "app.api.routes.admin_match_status_side_effects",
    "app.api.routes.admin_match_summary_payloads",
    "app.api.routes.admin_match_summary_presenter",
    "app.api.routes.admin_matching_strategy_results",
    "app.api.routes.admin_match_time_formatters",
    "app.api.routes.admin_match_update_inputs",
    "app.api.routes.admin_message_pending_replies",
    "app.api.routes.admin_message_queries",
    "app.api.routes.admin_message_latest_by_customer",
    "app.api.routes.admin_message_list_results",
    "app.api.routes.admin_message_record_batch_sessions",
    "app.api.routes.admin_message_record_session_selection",
    "app.api.routes.admin_message_visibility",
    "app.api.routes.admin_message_parser_debug_results",
    "app.api.routes.admin_message_media_results",
    "app.api.routes.admin_message_processed_content",
    "app.api.routes.admin_message_processed_content_actions",
    "app.api.routes.admin_message_record_card_builders",
    "app.api.routes.admin_message_record_entity_summaries",
    "app.api.routes.admin_message_record_update_scores",
    "app.api.routes.admin_message_record_value_matchers",
    "app.api.routes.admin_message_reprocess_helpers",
    "app.api.routes.admin_message_reprocess_selection",
    "app.api.routes.admin_message_training_auto_label_stats",
    "app.api.routes.admin_message_training_dataset_exports",
    "app.api.routes.admin_message_training_run_execution",
    "app.api.routes.admin_message_training_sample_queries",
    "app.api.routes.admin_message_training_log_results",
    "app.api.routes.admin_message_training_read_results",
    "app.api.routes.admin_message_training_results",
    "app.api.routes.admin_message_training_sample_results",
    "app.api.routes.admin_message_training_status",
    "app.api.routes.admin_message_training_text",
    "app.api.routes.admin_operation_log_filters",
    "app.api.routes.admin_operation_log_ordering",
    "app.api.routes.admin_operation_log_reads",
    "app.api.routes.admin_operation_log_export_rows",
    "app.api.routes.admin_missing_geo_location_maps",
    "app.api.routes.admin_missing_geo_read_items",
    "app.api.routes.admin_project_health_metric_counts",
    "app.api.routes.admin_project_health_inputs",
    "app.api.routes.admin_project_health_presenters",
    "app.api.routes.admin_project_health_readiness",
    "app.api.routes.admin_project_health",
    "app.api.routes.admin_runtime_celery_worker",
    "app.api.routes.admin_runtime_health_results",
    "app.api.routes.admin_runtime_health_sync_sources",
    "app.api.routes.admin_runtime_health",
    "app.api.routes.admin_session_commit_batch_items",
    "app.api.routes.admin_session_commit_items",
    "app.api.routes.admin_session_commit_results",
    "app.api.routes.admin_session_commits",
    "app.api.routes.admin_session_draft_results",
    "app.api.routes.admin_session_draft_selection",
    "app.api.routes.admin_session_drafts",
    "app.api.routes.admin_session_list_reads",
    "app.api.routes.admin_session_read_items",
    "app.api.routes.admin_session_read_payloads",
    "app.api.routes.admin_session_search_text",
    "app.api.routes.admin_session_missing_reply_candidates",
    "app.api.routes.admin_session_missing_reply_items",
    "app.api.routes.admin_session_missing_reply_opening",
    "app.api.routes.admin_session_missing_reply_results",
    "app.api.routes.admin_session_missing_reply_selection",
    "app.api.routes.admin_session_reads",
    "app.api.routes.admin_session_update_results",
    "app.api.routes.admin_dashboard_session_summaries",
    "app.api.routes.admin_wecom_error_details",
    "app.api.routes.admin_wecom_send_failures",
    "app.api.routes.admin_wecom_send_helpers",
    "app.api.routes.admin_wecom_send_success",
    "app.api.routes.admin_wecom_sent_messages",
    "app.api.routes.admin_followup_log_summaries",
    "app.api.routes.admin_followup_ordering",
    "app.api.routes.admin_followup_read_items",
    "app.api.routes.admin_followup_read_results",
    "app.api.routes.admin_followup_statement_conditions",
    "app.api.routes.admin_resource_guards",
    "app.api.routes.admin_resource_log_summaries",
]


def _private_helpers(module) -> list[str]:
    return sorted(
        name
        for name, value in vars(module).items()
        if name.startswith("_")
        and not name.startswith("__")
        and (inspect.isfunction(value) or inspect.isclass(value))
        and getattr(value, "__module__", None) == module.__name__
    )


def _private_helper_modules():
    for path in sorted(Path("app/api/routes").glob("admin_*.py")):
        module_name = "app.api.routes." + path.stem
        module = importlib.import_module(module_name)
        helpers = _private_helpers(module)
        if helpers:
            yield module_name, module, helpers


class AdminHelperExportTest(unittest.TestCase):
    def test_split_helper_module_list_has_no_duplicates(self) -> None:
        counts = Counter(SPLIT_HELPER_MODULES)
        duplicates = sorted(name for name, count in counts.items() if count > 1)
        self.assertEqual([], duplicates)

    def test_fully_reexported_private_helper_modules_are_listed(self) -> None:
        listed = set(SPLIT_HELPER_MODULES)
        unlisted = []
        for module_name, module, helpers in _private_helper_modules():
            if module_name in listed:
                continue
            if all(getattr(admin, name, None) is getattr(module, name) for name in helpers):
                unlisted.append(module_name)
        self.assertEqual([], unlisted)

    def test_split_helpers_are_reexported_from_admin_module(self) -> None:
        for module_name in SPLIT_HELPER_MODULES:
            module = importlib.import_module(module_name)
            for name in _private_helpers(module):
                with self.subTest(module=module_name, helper=name):
                    self.assertIs(getattr(admin, name), getattr(module, name))

    def test_follow_up_session_sync_keeps_admin_compatibility(self) -> None:
        self.assertIs(admin_followups.sync_follow_up_business_session, sync_follow_up_business_session)
        self.assertIs(admin._sync_follow_up_business_session, sync_follow_up_business_session)


class AdminRouteSplitShapeTest(unittest.TestCase):
    def test_admin_module_stays_facade_only(self) -> None:
        tree = ast.parse(Path("app/api/routes/admin.py").read_text(encoding="utf-8"))
        definitions = [
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        ]
        self.assertEqual([], definitions)

    def test_split_admin_route_modules_stay_small(self) -> None:
        route_dir = Path("app/api/routes")
        oversized = []
        for path in sorted(route_dir.glob("admin*.py")):
            if path.name == "admin.py":
                continue
            line_count = len(path.read_text(encoding="utf-8").splitlines())
            if line_count > 90:
                oversized.append(f"{path}: {line_count} lines")
        self.assertEqual([], oversized)


if __name__ == "__main__":
    unittest.main()
