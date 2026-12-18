# WinterShift — Database Schema (PostgreSQL + Alembic)

All tables use explicit primary keys, foreign key constraints, UTC `TIMESTAMPTZ` timestamps (`created_at`, `updated_at`), and appropriate indexes on tenant (`organization_id`), `site_id`, `worker_id`, and `recorded_at`/`created_at` fields.

## Entity Overview

1. `organizations`: Multi-tenant root (`id`, `name`, `industry_type`, `risk_config_json`, `created_at`).
2. `roles`: Normalized roles (`id`, `name` [`admin`, `manager`, `supervisor`, `worker`], `description`).
3. `users`: Authentication identities (`id`, `organization_id`, `role_id`, `email` [unique], `full_name`, `password_hash`, `preferred_language` [`en`, `hi`, `hinglish`], `is_active`).
4. `sites`: Work locations (`id`, `organization_id`, `name`, `code`, `city`, `latitude`, `longitude`, `industry_type`, `elevation_m`, `protection_mode_active`, `risk_level`).
5. `workers`: Worker profiles linked to `users` and `sites` (`id`, `organization_id`, `user_id`, `site_id`, `employee_code`, `role_title`, `max_shift_hours`, `cold_tolerance_level`, `max_continuous_exposure_min`, `current_exposure_min`, `ppe_compliance_status`, `protection_restricted`, `is_active`).
6. `worker_skills`: Certifications & qualifications (`id`, `worker_id`, `skill_name`, `certification_code`, `verified`, `expires_at`).
7. `worker_availability`: Shift availability windows (`id`, `worker_id`, `day_of_week`, `start_hour`, `end_hour`, `is_available`).
8. `tasks`: Work tasks (`id`, `organization_id`, `site_id`, `title`, `description`, `task_type`, `priority` [1–5], `estimated_duration_min`, `min_staff_required`, `outdoor_exposure_level`, `machinery_involved`, `depends_on_task_id`, `allowed_window_start`, `allowed_window_end`, `status`, `is_safety_restricted`).
9. `task_requirements`: Required skills, PPE, equipment per task (`id`, `task_id`, `required_skill`, `required_ppe_json`, `required_equipment`, `min_visibility_m`, `max_wind_kmh`, `min_temp_c`).
10. `weather_records`: Observed, cached, and explicitly tagged simulated weather (`id`, `site_id`, `recorded_at`, `temperature_c`, `feels_like_c`, `wind_chill_c`, `wind_speed_kmh`, `humidity_pct`, `visibility_m`, `precipitation_mm`, `snowfall_cm`, `ice_risk_index`, `aqi`, `condition_summary`, `data_source` [`live`, `cached`, `demo`, `simulated`], `is_forecast`, `forecast_horizon_hr`, `raw_payload_json`).
11. `risk_assessments`: Explainable risk results (`id`, `organization_id`, `site_id`, `worker_id`, [nullable], `task_id` [nullable], `scope` [`site`, `worker`, `task`], `deterministic_score`, `risk_band`, `ml_predicted_band`, `ml_confidence`, `ml_model_version`, `factor_breakdown_json`, `recommendations_json`, `assessed_at`).
12. `schedules`: Generated schedule runs (`id`, `organization_id`, `site_id`, `created_by_user_id`, `approved_by_user_id`, `solver_status`, `status` [`draft`, `approved`, `rejected`, `superseded`, `infeasible`], `baseline_avg_risk`, `optimized_avg_risk`, `risk_reduction_pct`, `utilization_pct`, `explanation_summary`, `diagnostics_json`, `approved_at`).
13. `schedule_assignments`: Individual worker-task or warming-break blocks (`id`, `schedule_id`, `worker_id`, `task_id` [nullable for break], `assignment_type` [`task`, `warming_break`, `postponed`], `start_time`, `end_time`, `risk_score_at_assignment`, `acknowledged_by_worker`, `acknowledged_at`, `notes`).
14. `exposure_logs`: Cumulative cold exposure & break records (`id`, `worker_id`, `site_id`, `log_type` [`exposure_increment`, `warming_break`, `hydration_break`], `duration_minutes`, `ambient_temp_c`, `recorded_at`, `notes`).
15. `ppe_records`: PPE checklist submissions & missing-PPE flags (`id`, `worker_id`, `site_id`, `checklist_json`, `all_required_present`, `missing_items_json`, `verified_by_user_id`, `recorded_at`).
16. `protection_events`: Protection Mode activations & clearances (`id`, `organization_id`, `site_id`, `worker_id` [nullable], `trigger_type`, `severity`, `rule_violated`, `description`, `restricted_tasks_json`, `status` [`active`, `cleared`], `activated_at`, `cleared_at`, `cleared_by_user_id`, `clearance_notes`).
17. `safety_recommendations`: Actionable protective guidance (`id`, `site_id`, `worker_id`, `category`, `priority`, `message_en`, `message_hi`, `acknowledged`, `created_at`).
18. `incidents`: Hazard, missing-PPE, and safety incident reports (`id`, `organization_id`, `site_id`, `reported_by_user_id`, `worker_id`, `incident_type`, `severity`, `title`, `description`, `status` [`open`, `investigating`, `resolved`], `created_at`, `resolved_at`).
19. `alerts`: Operational alerts for workers/supervisors (`id`, `organization_id`, `site_id`, `target_role`, `target_user_id`, `severity`, `title`, `message`, `is_acknowledged`, `acknowledged_by_user_id`, `created_at`).
20. `notifications`: User notification inbox (`id`, `user_id`, `channel` [`in_app`, `sns`], `title`, `body`, `is_read`, `delivery_status`, `created_at`).
21. `audit_logs`: Immutable security & operational audit trail (`id`, `organization_id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `details_json`, `created_at`).
22. `ml_model_runs`: Model training metrics & version tracking (`id`, `model_version`, `dataset_source`, `sample_count`, `precision_score`, `recall_score`, `f1_score`, `accuracy_score`, `confusion_matrix_json`, `feature_importances_json`, `artifact_path`, `trained_at`).
