import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.api.routes.admin_constants import (
    ALLOWED_AVATAR_HOST_SUFFIXES,
    ATTACHMENT_MESSAGE_TYPES,
    REAL_MESSAGE_FILTER_DATASET_PATH,
)
from app.api.routes.admin_facade import admin_attr
from app.api.routes import (
    admin_auto_reply_actions,
    admin_auto_reply_settings,
    admin_business_resources,
    admin_customers,
    admin_customer_replies,
    admin_dashboard,
    admin_dictionaries,
    admin_dispatch_actions,
    admin_dispatch_map,
    admin_followups,
    admin_geo,
    admin_health,
    admin_match_actions,
    admin_messages,
    admin_message_training,
    admin_match_exports,
    admin_match_reads,
    admin_match_state_actions,
    admin_missing_geo,
    admin_operation_logs,
    admin_runtime_health,
    admin_session_actions,
    admin_session_drafts,
    admin_sessions,
    admin_tools,
)
from app.api.routes.admin_auto_reply_settings import (
    _env_bool,
    _env_value,
    _parse_env_assignment,
    _parse_env_assignment_value,
    _write_env_value,
    get_auto_reply_setting,
    update_auto_reply_setting,
)
from app.api.routes.admin_auto_reply_setting_results import _auto_reply_setting_read
from app.api.routes.admin_auto_advance_results import (
    _AutoAdvanceSummary,
    _auto_advance_log_changes,
    _auto_advance_log_summary,
    _auto_advance_read,
    _auto_advance_summary,
)
from app.api.routes.admin_auto_advance_notice_items import _auto_advance_notice_draft_items
from app.api.routes.admin_auto_advance_completion import _complete_auto_advance_dispatch
from app.api.routes.admin_auto_advance_drafts import (
    _auto_advance_draft_missing_replies,
    _auto_advance_draft_notices,
)
from app.api.routes.admin_auto_advance_matching import _auto_advance_run_matching
from app.api.routes.admin_auto_advance_session_commits import (
    _AutoAdvanceCommitReadyResult,
    _auto_advance_commit_ready_sessions,
)
from app.api.routes.admin_auto_reply_actions import send_follow_up_auto_reply
from app.api.routes.admin_auto_reply_send_context import (
    _AutoReplySendContext,
    _auto_reply_send_context,
)
from app.api.routes.admin_auto_reply_send_failure_actions import (
    _handle_auto_reply_send_failure,
)
from app.api.routes.admin_auto_reply_send_results import (
    _auto_reply_failure_log_changes,
    _auto_reply_failure_summary,
    _auto_reply_failure_status_code,
    _auto_reply_send_read,
    _auto_reply_skip_stale_log_changes,
    _auto_reply_skip_stale_summary,
    _auto_reply_success_log_changes,
    _auto_reply_success_summary,
)
from app.api.routes.admin_auto_reply_send_success_actions import _complete_auto_reply_send
from app.api.routes.admin_auto_reply_send_validation_actions import (
    _validate_auto_reply_before_send,
)
from app.api.routes.admin_auto_reply_markers import (
    _SessionMissingReplyDraftCandidate,
    _auto_reply_advice_prefix,
    _auto_reply_draft_marker_groups,
    _auto_reply_draft_markers,
    _auto_reply_follow_up_suggested_text,
    _auto_reply_metadata_line,
    _content_contains_literal,
    _grouped_missing_fields_text,
    _grouped_missing_reply_content,
    _location_text,
    _match_missing_reply_context,
    _match_missing_reply_marker,
    _missing_reply_fragment,
    _ready_business_session_ids,
    _session_missing_reply_marker,
    _session_missing_reply_marker_session_id,
    _session_missing_reply_marker_session_ids,
)
from app.api.routes.admin_auto_reply_failed_followups import (
    _close_reply_failed_follow_ups,
    _ensure_reply_failed_follow_up,
)
from app.api.routes.admin_auto_reply_notice_block_closures import (
    _close_notice_block_follow_up,
)
from app.api.routes.admin_auto_reply_notice_block_draft_sync import (
    _sync_notice_block_missing_reply_draft,
)
from app.api.routes.admin_auto_reply_notice_block_upserts import (
    _upsert_notice_block_follow_up,
)
from app.api.routes.admin_auto_reply_match_followups import (
    _close_match_missing_reply_draft,
    _ensure_match_missing_reply_draft,
    _ensure_notice_block_follow_up,
)
from app.api.routes.admin_auto_reply_match_missing_payloads import (
    _match_missing_reply_draft_content,
    _match_missing_reply_draft_title,
)
from app.api.routes.admin_auto_reply_match_missing_draft_state import (
    _close_duplicate_match_missing_reply_drafts,
    _open_match_missing_reply_drafts,
    _refresh_match_missing_reply_draft,
)
from app.api.routes.admin_auto_reply_notice_block_payloads import (
    _notice_block_content,
    _notice_block_marker,
    _notice_block_missing_fields,
    _notice_block_target_label,
    _notice_block_title,
)
from app.api.routes.admin_auto_reply_notice_block_prompts import _match_notice_reply_prompt
from app.api.routes.admin_auto_reply_session_drafts import (
    _merge_existing_session_missing_reply_candidates,
    _session_missing_reply_candidate,
)
from app.api.routes.admin_auto_reply_session_draft_context import (
    _SessionMissingReplyDraftContext,
    _session_missing_reply_draft_context,
)
from app.api.routes.admin_auto_reply_session_draft_opening import (
    _open_session_missing_reply_draft_candidates,
)
from app.api.routes.admin_auto_reply_session_draft_payloads import (
    _session_missing_reply_draft_content,
    _session_missing_reply_draft_result_items,
    _session_missing_reply_draft_title,
)
from app.api.routes.admin_auto_reply_post_send import (
    _close_duplicate_auto_reply_drafts,
    _record_sent_auto_reply_history,
    _refresh_partial_auto_reply_drafts_after_send,
)
from app.api.routes.admin_auto_reply_match_sessions import (
    _seed_match_missing_reply_session,
)
from app.api.routes.admin_auto_reply_match_session_state import (
    _match_missing_reply_cargo_session_state,
    _match_missing_reply_driver_session_state,
)
from app.api.routes.admin_auto_reply_match_validation import (
    _validate_match_missing_reply_before_send,
)
from app.api.routes.admin_auto_reply_session_validation import (
    _validate_session_missing_reply_before_send,
)
from app.api.routes.admin_auto_reply_session_validation_state import (
    _active_session_missing_reply_ids,
    _close_session_missing_reply_follow_up,
    _session_missing_reply_target_sessions,
)
from app.api.routes.admin_business_exports import (
    _cargo_export_columns,
    _cargo_export_rows,
    _driver_export_columns,
    _driver_export_rows,
)
from app.api.routes.admin_business_query_filters import (
    _business_search_terms,
    _cargo_search_condition,
    _cargo_status_condition,
    _driver_search_condition,
    _driver_status_condition,
)
from app.api.routes.admin_business_resource_reads import (
    _cargo_export_items,
    _cargo_list_rows,
    _driver_export_items,
    _driver_list_rows,
)
from app.api.routes.admin_business_resource_items import (
    _cargo_list_items,
    _driver_list_items,
)
from app.api.routes.admin_cargo_resource_mutations import (
    _create_cargo_resource,
    _update_cargo_resource,
)
from app.api.routes.admin_driver_resource_mutations import (
    _create_driver_resource,
    _update_driver_resource,
)
from app.api.routes.admin_business_resources import (
    create_cargo,
    create_driver,
    export_cargo,
    export_drivers,
    list_cargo,
    list_drivers,
    update_cargo,
    update_driver,
)
from app.api.routes.admin_customer_resource_mutations import (
    _create_customer_resource,
    _update_customer_resource,
)
from app.api.routes.admin_customers import (
    _customer_stmt,
    _ensure_unique_customer_identity,
    _filter_customers_by_terms,
    _notice_related_matches_for_customer,
    create_customer,
    export_customers,
    get_customer,
    get_customer_summary,
    list_customers,
    list_customer_messages,
    update_customer,
)
from app.api.routes.admin_customer_filter_params import (
    _CustomerFilterParams,
    _CustomerListParams,
    _customer_filter_params,
    _customer_list_params,
)
from app.api.routes.admin_customer_list_results import (
    _customer_list_rows,
    _customer_message_rows,
    _customer_read_rows,
    _filter_customer_rows_by_reply,
)
from app.api.routes.admin_customer_read_items import (
    _customer_export_items,
    _customer_list_items,
    _customer_message_items,
)
from app.api.routes.admin_customer_mutations import (
    _apply_customer_update_data,
    _customer_create_data,
)
from app.api.routes.admin_customer_summary_records import (
    _CustomerSummaryRecords,
    _customer_summary_records,
)
from app.api.routes.admin_customer_summary_results import _customer_summary_read
from app.api.routes.admin_customer_replies import reply_customer
from app.api.routes.admin_customer_reply_results import (
    _customer_reply_failed_log_changes,
    _customer_reply_failed_summary,
    _customer_reply_log_changes,
    _customer_reply_summary,
)
from app.api.routes.admin_dashboard import (
    _dashboard_analytics,
    _match_action_summary,
    _match_geo_quality_summary,
    _percent,
    _route_key,
    _dashboard_response,
    _session_missing_field_summary,
    get_dashboard,
)
from app.api.routes.admin_dashboard_activity_results import _dashboard_sync_error
from app.api.routes.admin_dashboard_analytics_values import (
    _dashboard_ratio_label,
    _dashboard_response_label,
)
from app.api.routes.admin_dashboard_business_counts import _vehicle_status_count
from app.api.routes.admin_dashboard_customer_type_counts import _customer_type_count_item
from app.api.routes.admin_dashboard_match_status_counts import (
    _match_status_counts_for_dashboard,
)
from app.api.routes.admin_dashboard_notice_metric_statuses import (
    _dashboard_notice_metric_status,
    _dashboard_notice_status_counted,
)
from app.api.routes.admin_dashboard_notice_match_selection import _dashboard_notice_queue_matches
from app.api.routes.admin_dashboard_model_counts import _dashboard_model_count
from app.api.routes.admin_dashboard_repeat_customers import _repeat_customer_count
from app.api.routes.admin_dashboard_route_count_items import _dashboard_route_count_item
from app.api.routes.admin_dashboard_route_counter import _add_dashboard_route_count
from app.api.routes.admin_dashboard_percentages import _percent
from app.api.routes.admin_dashboard_route_keys import _route_key
from app.api.routes.admin_dictionaries import get_dictionary, list_dictionaries, update_dictionary
from app.api.routes.admin_dictionary_store import _dictionary_reads
from app.api.routes.admin_dispatch_actions import dedupe_dispatch
from app.api.routes.admin_dispatch_dedupe_results import (
    _dispatch_dedupe_log_changes,
    _dispatch_dedupe_read,
    _dispatch_dedupe_summary,
)
from app.api.routes.admin_dispatch_map import (
    _active_cargo_stmt,
    _active_driver_stmt,
    _active_vehicle_stmt,
    _build_dispatch_map,
    _cargo_pickup_point,
    _dispatch_line_tone,
    _dispatch_map_point_from_geo,
    _dispatch_map_response,
    _dispatch_match_vehicle_ready,
    _driver_current_point,
    _point_coordinate,
    _vehicle_current_point,
    get_dispatch_map,
)
from app.api.routes.admin_geo import (
    _business_locations,
    _geo_point_payload,
    _geo_point_items,
    _geo_route_items,
    _geo_status_payload,
    _geo_status_snapshot,
    _map_provider_plan,
    _sync_geo_locations,
    calculate_geo_route,
    get_geo_status,
    get_map_production_config,
    get_matching_strategy,
    list_geo_points,
    list_geo_routes,
    probe_geo_provider,
    sync_geo_points,
    upsert_geo_point,
)
from app.api.routes.admin_geo_cache_counts import _geo_cache_counts
from app.api.routes.admin_geo_cached_points import _cached_geo_points_by_query
from app.api.routes.admin_geo_operation_logs import (
    _geo_point_upsert_changes,
    _geo_point_upsert_summary,
    _geo_probe_changes,
    _geo_route_calculation_changes,
    _geo_route_calculation_summary,
    _geo_sync_changes,
    _geo_sync_summary,
)
from app.api.routes.admin_geo_sync_selection import _unique_location_texts
from app.api.routes.admin_geo_probe_results import (
    _geo_probe_message,
    _geo_probe_read,
    _geo_probe_summary,
)
from app.api.routes.admin_matching_strategy_cache_counts import _matching_strategy_cache_counts
from app.api.routes.admin_matching_strategy_results import _matching_strategy_read
from app.api.routes.admin_map_config_results import (
    _map_config_counts,
    _map_config_status,
    _map_production_config_read,
)
from app.api.routes.admin_map_config_key_checks import _same_amap_key_configured
from app.api.routes.admin_map_config_request_details import (
    _is_local_map_config_host,
    _map_config_callback_url,
    _map_config_request_host,
)
from app.api.routes.admin_geo_status_resolution import _geo_resolution_counts
from app.api.routes.admin_followup_log_summaries import _follow_up_log_summary
from app.api.routes.admin_alert_models import _alerts_read
from app.api.routes.admin_health import (
    _alert_item,
    _alert_items,
    _build_alerts,
    _build_project_health,
    _project_health_item,
    get_alerts,
    get_project_health,
)
from app.api.routes.admin_project_health_metric_counts import _metric_count
from app.api.routes.admin_project_health_inputs import (
    _ProjectHealthInputs,
    _project_health_inputs,
)
from app.api.routes.admin_project_health_presenters import _project_health_read
from app.api.routes.admin_project_health_readiness import (
    _project_health_ai_ready,
    _project_health_wecom_configured,
)
from app.api.routes.admin_match_actions import (
    _mark_match_notice_manual_sent,
    auto_draft_match_notices,
    create_match_notice_bundle,
    draft_match_notices,
    get_match_notice,
    mark_match_notice_manual_sent,
    mark_match_notices_manual_sent,
    run_matches,
    send_match_notices,
)
from app.api.routes.admin_match_run_results import _match_run_summary
from app.api.routes.admin_match_notice_bundles import _build_notice_bundle
from app.api.routes.admin_match_notice_bundle_results import (
    _match_notice_bundle_counts,
    _match_notice_bundle_read,
)
from app.api.routes.admin_match_notice_action_context import (
    _MatchNoticeActionContext,
    _match_notice_action_context,
    _match_notice_bound_vehicle,
    _match_notice_current_content,
    _match_notice_target_customer,
    _match_notice_target_customer_id,
)
from app.api.routes.admin_match_notice_action_results import (
    _draft_notice_log_changes,
    _draft_notice_summary,
    _match_notice_read,
    _notice_bundle_log_changes,
    _notice_bundle_summary,
)
from app.api.routes.admin_match_notice_single_actions import _draft_single_match_notice
from app.api.routes.admin_match_notice_draft_results import (
    _match_notice_auto_draft_log_changes,
    _match_notice_auto_draft_summary,
    _match_notice_draft_counts,
    _match_notice_draft_log_changes,
    _match_notice_draft_result,
    _match_notice_draft_summary,
    _match_notice_empty_draft_result,
)
from app.api.routes.admin_match_notice_draft_items import (
    _match_notice_draft_blocked_item,
    _match_notice_draft_context_error_item,
    _match_notice_draft_success_item,
)
from app.api.routes.admin_match_notice_draft_item_actions import _draft_match_notice_item
from app.api.routes.admin_match_notice_item_selection import (
    _auto_draft_notice_items,
    _unique_notice_send_items,
)
from app.api.routes.admin_match_notice_manual_results import (
    _manual_notice_batch_counts,
    _manual_notice_batch_log_changes,
    _manual_notice_batch_result,
    _manual_notice_batch_summary,
    _manual_notice_log_changes,
    _manual_notice_read,
    _manual_notice_summary,
)
from app.api.routes.admin_match_notice_manual_items import (
    _manual_notice_batch_error_item,
    _manual_notice_batch_success_item,
    _manual_notice_meta,
)
from app.api.routes.admin_match_notice_manual_item_actions import _mark_match_notice_manual_sent
from app.api.routes.admin_match_notice_manual_precheck import (
    _ManualNoticePrecheckContext,
    _manual_notice_precheck_context,
)
from app.api.routes.admin_match_notice_manual_context import (
    _manual_notice_content,
    _manual_notice_content_context,
    _manual_notice_existing_content,
    _manual_notice_target_customer,
    _manual_notice_target_customer_id,
)
from app.api.routes.admin_match_notice_send_results import (
    _match_notice_send_counts,
    _match_notice_send_log_changes,
    _match_notice_send_result,
    _match_notice_send_summary,
)
from app.api.routes.admin_match_notice_send_items import (
    _match_notice_draft_content_or_error,
    _match_notice_missing_customer_item,
    _match_notice_refreshed_draft_content,
    _match_notice_refreshed_draft_meta,
    _match_notice_send_blocked_item,
    _match_notice_send_context_error_item,
    _match_notice_success_item,
    _match_notice_wecom_failure_item,
    _match_notice_wecom_failure_meta,
)
from app.api.routes.admin_match_notice_send_content_actions import (
    _match_notice_send_content_or_error,
)
from app.api.routes.admin_match_notice_send_item_actions import _send_match_notice_item
from app.api.routes.admin_match_notice_send_wecom_actions import (
    _send_match_notice_wecom_result,
)
from app.api.routes.admin_message_training import (
    _auto_review_filter,
    _is_auto_training_label,
    _message_training_status,
    _message_training_text,
    _training_samples_from_messages,
    _unlabeled_training_messages,
    auto_label_message_training_samples,
    export_message_training_dataset,
    get_message_training_status,
    train_message_filter_from_labeled_messages,
    train_message_filter_from_simulated_messages,
    update_message_training_label,
)
from app.api.routes.admin_message_training_auto_label_stats import (
    _AutoLabelStats,
    _auto_label_log_changes,
    _auto_label_result,
    _auto_label_summary,
    _record_auto_label_change,
    _record_auto_label_skip,
)
from app.api.routes.admin_message_training_dataset_exports import (
    _message_training_dataset_content,
    _message_training_dataset_response,
)
from app.api.routes.admin_message_training_run_execution import _run_message_filter_training
from app.api.routes.admin_message_training_results import (
    _ensure_training_samples_ready,
    _message_training_label_log_changes,
    _message_training_label_summary,
    _message_training_log_changes,
    _message_training_run_read,
    _message_training_summary,
    _message_training_status_read,
    _simulated_message_training_log_changes,
    _simulated_message_training_summary,
    _training_label_counts,
)
from app.api.routes.admin_match_exports import export_match_notices, export_matches
from app.api.routes.admin_match_export_params import (
    _MatchExportParams,
    _match_export_params,
)
from app.api.routes.admin_match_export_filters import _filter_match_export_rows
from app.api.routes.admin_match_export_state_fields import _match_export_state_fields
from app.api.routes.admin_match_notice_export_rows import (
    MATCH_NOTICE_EXPORT_HEADERS,
    _match_notice_export_row,
)
from app.api.routes.admin_match_notice_queue_context import (
    _MatchNoticeQueueContext,
    _match_notice_queue_context,
    _match_notice_queue_context_available,
)
from app.api.routes.admin_match_notice_queue_target_state import (
    _MatchNoticeQueueTargetState,
    _match_notice_queue_notice_for_target,
    _match_notice_queue_target_state,
)
from app.api.routes.admin_match_reads import (
    _match_notice_queue_item_for_match,
    list_match_notices,
    list_matches,
)
from app.api.routes.admin_match_read_models import (
    _match_details_with_effective_notice_statuses,
    _match_read,
    _sync_notice_block_follow_ups,
)
from app.api.routes.admin_match_read_notice_sync import (
    _match_notice_sync_is_final,
    _match_notice_sync_mode,
    _notice_block_sync_source_matches,
)
from app.api.routes.admin_match_read_notice_readiness import (
    _MatchReadNoticeReadiness,
    _match_read_notice_readiness,
)
from app.api.routes.admin_match_read_notice_followups import (
    _sync_match_read_notice_follow_up_state,
)
from app.api.routes.admin_match_read_param_values import (
    _match_limit_param,
    _match_param_value,
    _match_sort_param,
    _match_time_status_param,
)
from app.api.routes.admin_match_read_filter_requirements import (
    _match_list_requires_python_filter,
)
from app.api.routes.admin_match_read_items import (
    _match_read_items,
    _ordered_match_read_items,
    _python_filtered_match_items,
    _recommended_match_read_items,
)
from app.api.routes.admin_match_read_runtime import (
    _MatchListRuntime,
    _match_list_runtime,
)
from app.api.routes.admin_match_read_selection import _match_list_read_items
from app.api.routes.admin_match_read_payloads import _match_read_payload
from app.api.routes.admin_match_lifecycle import (
    _close_match_cancellation_follow_ups,
    _close_match_follow_ups,
    _release_rejected_match_resources,
    _validate_match_status_transition,
)
from app.api.routes.admin_match_reassign_actions import _reassign_match
from app.api.routes.admin_match_status_side_effects import _apply_match_status_side_effects
from app.api.routes.admin_match_update_inputs import (
    _match_status_change_flags,
    _match_update_data,
)
from app.api.routes.admin_match_notice_state import (
    _match_notice_block_summary,
    _match_notice_display_status,
    _match_notice_effective_status,
    _match_notice_failed,
    _match_notice_has_auto_draft_guard,
    _match_notice_is_stale,
    _match_notice_state,
    _match_notice_state_loaded,
    _match_notice_status_prefilter,
    _match_risk_state,
)
from app.api.routes.admin_match_notice_readiness import (
    _match_notice_target_readiness,
    _notice_queue_summary,
    _notice_readiness,
)
from app.api.routes.admin_match_notice_business_readiness import (
    _match_business_notice_readiness,
)
from app.api.routes.admin_match_notice_block_followup_sync import (
    _sync_notice_block_follow_up_for_target,
    _sync_notice_block_follow_ups_for_match,
)
from app.api.routes.admin_match_notice_recommendation_precheck import (
    _commit_if_precheck_changed,
    _match_current_recommendation_readiness,
    _reopen_cargo_if_without_active_match,
)
from app.api.routes.admin_match_notice_readiness_reasons import (
    _match_business_notice_basic_block_reason,
    _match_business_notice_completeness_block_reason,
)
from app.api.routes.admin_match_notice_precheck_helpers import (
    _notice_block_follow_up_customer_id,
    _notice_block_follow_up_should_close,
    _recommendation_hard_block_reason,
)
from app.api.routes.admin_match_queries import (
    DASHBOARD_MATCH_SAMPLE_LIMIT,
    _match_eager_load_options,
    _match_stmt,
    _recent_match_sample,
)
from app.api.routes.admin_match_presenters import (
    _current_match_business_completeness,
    _filter_matches_by_action,
    _filter_matches_by_geo_quality,
    _filter_matches_by_time_status,
    _format_km,
    _format_money,
    _match_action_advice,
    _match_action_payload,
    _match_action_rank,
    _match_auto_notice_ready,
    _match_business_completeness,
    _match_dispatch_advice,
    _match_notice_target_statuses,
    _match_order_clause,
    _match_status_rank,
    _match_summary,
    _missing_geo_locations,
    _sort_matches_for_dispatch,
    _time_advice_text,
    _time_verdict_label,
)
from app.api.routes.admin_match_action_context import (
    _MatchActionContext,
    _match_action_context,
    _match_business_blocking_reason_text,
)
from app.api.routes.admin_match_action_payloads import (
    _match_candidate_action,
    _match_complete_info_action,
    _match_confirm_time_action,
    _match_fill_geo_action,
    _match_manual_review_action,
    _match_notify_now_action,
)
from app.api.routes.admin_match_notice_action_payloads import (
    _match_notice_blocked_after_reach_action,
    _match_notice_failed_action_payload,
    _match_notice_follow_up_action,
    _match_notice_remaining_draft_action,
    _match_notice_stale_action,
    _match_notice_wait_reply_action,
    _match_pending_blocked_notice_action,
    _match_pending_draft_notice_action,
)
from app.api.routes.admin_match_summary_payloads import _match_summary_payload
from app.api.routes.admin_match_dispatch_summary import (
    _match_dispatch_base_summary,
    _match_dispatch_risk_summary,
    _match_dispatch_summary,
    _match_dispatch_summary_with_risks,
)
from app.api.routes.admin_match_state_actions import reassign_match, update_match
from app.api.routes.admin_match_reassign_helpers import (
    _match_reassign_details,
    _match_reassign_log_changes,
    _match_reassign_previous_state,
    _match_reassign_reason,
)
from app.api.routes.admin_match_state_conflicts import _confirmed_match_conflict_records
from app.api.routes.admin_match_state_results import (
    _match_reassign_summary,
    _match_update_summary,
)
from app.api.routes.admin_missing_geo import (
    _missing_match_geo_locations,
    list_missing_match_geo_locations,
    sync_missing_match_geo_locations,
)
from app.api.routes.admin_missing_geo_location_maps import (
    _missing_geo_location_map,
    _record_missing_geo_location,
)
from app.api.routes.admin_missing_geo_read_items import (
    _missing_geo_location_read,
    _sorted_missing_geo_location_reads,
)
from app.api.routes.admin_messages import (
    _latest_messages_by_customer,
    _message_stmt,
    _pending_reply_customer_count,
    _pending_reply_customer_ids,
    export_messages,
    get_message_media,
    list_attachment_messages,
    list_messages,
    list_recent_messages,
    reprocess_message,
    reprocess_messages,
    transcribe_message_media,
    update_message_processed_content,
)
from app.api.routes.admin_message_list_results import _message_list_read
from app.api.routes.admin_message_media_results import (
    _processed_content_reprocess_log_changes,
    _processed_content_reprocess_summary,
    _processed_content_update_log_changes,
    _processed_content_update_summary,
    _transcribe_message_media_log_changes,
    _transcribe_message_media_summary,
)
from app.api.routes.admin_message_processed_content import (
    _normalized_processed_content,
    _processed_content_should_reprocess,
)
from app.api.routes.admin_message_processed_content_actions import (
    _update_message_processed_content,
)
from app.api.routes.admin_message_reprocess_helpers import (
    _reprocessable_message_or_error,
    _reprocess_batch_log_changes,
    _reprocess_batch_summary,
    _reprocess_candidate_message_ids,
    _reprocess_single_log_changes,
    _reprocess_single_summary,
)
from app.api.routes.admin_message_reprocess_selection import (
    _reprocess_candidate_stmt,
    _reprocess_filters_applied,
)
from app.api.routes.admin_message_record_card_builders import (
    _business_records_for_batch_message,
    _business_records_for_single_message,
)
from app.api.routes.admin_message_record_entity_summaries import (
    _cargo_entity_summary,
    _state_entity_id,
    _vehicle_entity_summary,
)
from app.api.routes.admin_message_record_update_scores import (
    _message_update_number_score,
    _message_update_text_score,
)
from app.api.routes.admin_message_record_value_matchers import (
    _as_float,
    _as_int,
    _normalize_text,
    _number_matches_state,
    _parsed_matches_state,
)
from app.api.routes.admin_operation_logs import export_operation_logs, list_operation_logs
from app.api.routes.admin_operation_log_ordering import (
    _operation_log_export_order,
    _operation_log_list_order,
)
from app.api.routes.admin_operation_log_filters import (
    _operation_log_action_condition,
    _operation_log_entity_type_condition,
    _operation_log_search_condition,
)
from app.api.routes.admin_operation_log_reads import (
    _operation_log_export_items,
    _operation_log_list_items,
)
from app.api.routes.admin_operation_log_export_rows import (
    OPERATION_LOG_EXPORT_HEADERS,
    _operation_log_export_row,
)
from app.api.routes.admin_runtime_health import _build_runtime_health, get_runtime_health
from app.api.routes.admin_runtime_health_sync_sources import _latest_runtime_health_syncs
from app.api.routes.admin_runtime_celery_worker import (
    _celery_worker_health_item,
    _celery_worker_online_summary,
)
from app.api.routes.admin_runtime_health_results import (
    _runtime_health_counts,
    _runtime_health_read,
    _runtime_health_status,
)
from app.api.routes.admin_resource_log_summaries import (
    _cargo_log_summary,
    _customer_log_summary,
    _driver_log_summary,
)
from app.api.routes.admin_resource_guards import (
    _cargo_or_404,
    _customer_or_404,
    _driver_or_404,
)
from app.api.routes.admin_driver_update_changes import _driver_update_changes
from app.api.routes.admin_session_actions import (
    _commit_business_session,
    auto_advance_dispatch,
    commit_business_session,
    commit_business_sessions,
    create_session_missing_reply_drafts,
    update_business_session,
)
from app.api.routes.admin_session_update_results import _session_update_summary
from app.api.routes.admin_session_commit_results import (
    _session_batch_commit_counts,
    _session_batch_commit_log_changes,
    _session_batch_commit_read,
    _session_batch_commit_summary,
    _session_commit_read,
    _session_commit_summary,
)
from app.api.routes.admin_session_commit_batch_items import (
    _session_batch_commit_result_items,
)
from app.api.routes.admin_session_commit_items import (
    _session_batch_commit_error_item,
    _session_batch_commit_success_item,
)
from app.api.routes.admin_session_missing_reply_results import (
    _session_missing_reply_counts,
    _session_missing_reply_log_changes,
    _session_missing_reply_read,
    _session_missing_reply_summary,
)
from app.api.routes.admin_session_missing_reply_items import (
    _session_missing_reply_error_items,
    _session_missing_reply_success_items,
)
from app.api.routes.admin_session_missing_reply_candidates import (
    _session_missing_reply_candidates_by_customer,
)
from app.api.routes.admin_session_missing_reply_opening import (
    _session_missing_reply_items_for_customer,
)
from app.api.routes.admin_session_missing_reply_selection import _missing_reply_session_ids
from app.api.routes.admin_session_drafts import (
    _session_reply_draft,
    get_session_reply_draft,
    get_session_reply_drafts,
)
from app.api.routes.admin_session_draft_results import (
    _session_reply_draft_batch_read,
    _session_reply_draft_counts,
    _session_reply_draft_read,
)
from app.api.routes.admin_session_draft_selection import _unique_session_ids
from app.api.routes.admin_sessions import (
    _business_session_stmt,
    _filter_session_reads,
    _session_read,
    _session_read_rows,
    export_sessions,
    list_business_sessions,
)
from app.api.routes.admin_session_list_reads import (
    _business_session_export_rows,
    _business_session_list_rows,
)
from app.api.routes.admin_session_read_items import (
    _business_session_export_items,
    _business_session_list_items,
)
from app.api.routes.admin_session_read_payloads import _session_read_payload
from app.api.routes.admin_session_search_text import _session_search_text
from app.api.routes.admin_tools import debug_message_parser, proxy_avatar
from app.api.routes.admin_message_parser_debug_results import _message_parse_debug_read
from app.api.routes.admin_wecom_error_details import (
    _wecom_missing_external_userid_detail,
    _wecom_missing_open_kfid_detail,
    _wecom_request_failed_detail,
)
from app.api.routes.admin_wecom_send_failures import (
    _wecom_send_exception_result,
    _wecom_send_failure_result,
)
from app.api.routes.admin_wecom_send_helpers import _send_wecom_text_for_customer
from app.api.routes.admin_wecom_send_success import _record_wecom_send_success
from app.api.routes.admin_wecom_sent_messages import _wecom_sent_text_message
from app.api.routes.admin_followups import (
    create_follow_up,
    export_follow_ups,
    follow_up_read as _follow_up_read,
    follow_up_read_rows as _follow_up_read_rows,
    follow_up_stmt as _follow_up_stmt,
    list_customer_follow_ups,
    list_follow_ups,
    sync_follow_up_business_session as _sync_follow_up_business_session,
    update_follow_up,
)
from app.api.routes.admin_followup_ordering import _follow_up_due_order
from app.api.routes.admin_followup_read_results import (
    _customer_follow_up_rows,
    _follow_up_export_read_rows,
    _follow_up_list_rows,
)
from app.api.routes.admin_followup_read_items import (
    _customer_follow_up_items,
    _follow_up_export_items,
    _follow_up_list_items,
)
from app.api.routes.admin_followup_statement_conditions import (
    _follow_up_customer_condition,
    _follow_up_due_conditions,
    _follow_up_search_condition,
    _follow_up_search_terms,
    _follow_up_status_condition,
    _follow_up_type_condition,
)
from app.api.routes.admin_models import (
    AlertItem,
    AlertsRead,
    AutoReplySettingRead,
    AutoReplySettingUpdate,
    CustomerSummaryRead,
    DispatchAutoAdvanceRead,
    DispatchAutoAdvanceRequest,
    DispatchDedupeRead,
    DispatchMapLine,
    DispatchMapPoint,
    DispatchMapRead,
    FollowUpReplySendRead,
    GeoPointUpsert,
    GeoProbeRequest,
    GeoRouteCalculate,
    GeoSyncResult,
    MatchNoticeAutoDraftRequest,
    MatchNoticeBatchDraftResult,
    MatchNoticeBatchDraftResultItem,
    MatchNoticeBatchManualMarkRequest,
    MatchNoticeBatchManualMarkResult,
    MatchNoticeBatchManualMarkResultItem,
    MatchNoticeBatchSendRequest,
    MatchNoticeBatchSendResult,
    MatchNoticeBatchSendResultItem,
    MatchNoticeBundleRead,
    MatchNoticeDraftItem,
    MatchNoticeDraftRequest,
    MatchNoticeManualMarkRequest,
    MatchNoticeQueueItem,
    MatchNoticeRead,
    MatchNoticeSendItem,
    MatchReassignRequest,
    MatchRunResult,
    MessageParseDebugRead,
    MessageParseDebugRequest,
    MessageProcessedContentUpdate,
    MessageTrainingAutoLabelRead,
    MessageTrainingAutoLabelRequest,
    MessageTrainingLabelUpdate,
    MessageTrainingRunRead,
    MessageTrainingRunRequest,
    MessageTrainingSimulatedRunRequest,
    MessageTrainingStatusRead,
    MissingGeoLocationRead,
    ProjectHealthItem,
    ProjectHealthRead,
    ReplyCreate,
    ReprocessResult,
    SessionBatchCommitRequest,
    SessionBatchCommitResult,
    SessionBatchCommitResultItem,
    SessionCommitRead,
    SessionMissingReplyDraftItem,
    SessionMissingReplyDraftRead,
    SessionMissingReplyDraftRequest,
    SessionReplyDraftBatchItem,
    SessionReplyDraftBatchRead,
    SessionReplyDraftBatchRequest,
    SessionReplyDraftRead,
)
from app.api.routes.admin_notice_helpers import (
    build_match_notice as _build_match_notice,
    legacy_match_notice_fingerprint as _legacy_match_notice_fingerprint,
    mark_match_notice as _mark_match_notice,
    match_notice_fingerprint as _match_notice_fingerprint,
    match_notice_context as _match_notice_context,
    notice_queue_item as _notice_queue_item,
)
from app.api.routes.admin_readers import (
    _batch_sessions_by_index,
    _latest_message_bound_session,
    _message_hidden_from_list,
    cargo_read as _cargo_read,
    cargo_read_rows as _cargo_read_rows,
    customer_brief as _customer_brief,
    customer_read as _customer_read,
    driver_read as _driver_read,
    driver_read_rows as _driver_read_rows,
    message_read as _message_read,
    message_read_rows as _message_read_rows,
    visible_message_items as _visible_message_items,
)
from app.api.routes.admin_stats import (
    count_by_status as _count_by_status,
    count_follow_ups_by_type as _count_follow_ups_by_type,
    status_counts as _status_counts,
)
from app.api.routes.admin_utils import (
    change_set as _change_set,
    csv_response as _csv_response,
    json_cell as _json_cell,
    log_operation as _log_operation,
    search_terms as _search_terms,
)
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    BusinessSession,
    Cargo,
    Customer,
    Driver,
    FollowUp,
    GeoPoint,
    GeoRoute,
    MatchRecord,
    Message,
    Vehicle,
)
from app.schemas.business_session import BusinessSessionRead, BusinessSessionUpdate
from app.schemas.customer import CustomerCreate, CustomerRead, CustomerUpdate
from app.schemas.follow_up import FollowUpCreate, FollowUpRead, FollowUpUpdate
from app.schemas.match import MatchRecordRead, MatchRecordUpdate
from app.schemas.message import MessageListRead, MessageRead
from app.services.business_session_service import BusinessSessionService
from app.services.attachment_transcription import AttachmentTranscriptionService
from app.services.auto_reply_service import (
    AutoReplyService,
    acquire_auto_reply_send_locks,
    release_auto_reply_send_locks,
)
from app.services.contextual_understanding import ContextualUnderstandingService
from app.services.dedupe_service import DispatchDedupeService
from app.services.geo_service import GeoService
from app.services.local_message_filter import (
    DEFAULT_REPORT_PATH,
    LABEL_BUSINESS,
    LABEL_OTHER,
    HybridMessageFilter,
    LocalMessageFilter,
    evaluate_filter,
    generate_simulated_samples,
    load_or_train_hybrid_filter,
    save_samples,
    train_evaluate_and_save,
    train_fasttext_model,
)
from app.services.matching_service import (
    close_match_notice_follow_ups,
    ensure_match_confirmed_follow_ups,
)
from app.services.reprocess_service import ReprocessService
from app.services.session_completion import session_completion
from app.services.wecom_client import WeComClient
from app.services.wecom_audit_store import load_latest_audit_sync
from app.services.wecom_sync_store import load_latest_kf_sync
from app.api.routes.wecom_errors import friendly_wecom_error as _friendly_wecom_error

router = APIRouter()
router.include_router(admin_auto_reply_actions.router)
router.include_router(admin_auto_reply_settings.router)
router.include_router(admin_business_resources.router)
router.include_router(admin_customers.router)
router.include_router(admin_customer_replies.router)
router.include_router(admin_dashboard.router)
router.include_router(admin_dictionaries.router)
router.include_router(admin_dispatch_actions.router)
router.include_router(admin_dispatch_map.router)
router.include_router(admin_followups.router)
router.include_router(admin_geo.router)
router.include_router(admin_health.router)
router.include_router(admin_match_actions.router)
router.include_router(admin_messages.router)
router.include_router(admin_message_training.router)
router.include_router(admin_match_exports.router)
router.include_router(admin_match_reads.router)
router.include_router(admin_match_state_actions.router)
router.include_router(admin_missing_geo.router)
router.include_router(admin_operation_logs.router)
router.include_router(admin_runtime_health.router)
router.include_router(admin_session_actions.router)
router.include_router(admin_session_drafts.router)
router.include_router(admin_sessions.router)
router.include_router(admin_tools.router)
