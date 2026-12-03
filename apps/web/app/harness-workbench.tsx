"use client";

import "./evidence-choice.css";
import "./copilot-boundaries.css";
import { WorkflowTree, normalizeWorkflow, type WorkflowGraph } from "./workflow-tree";
import { projectCopilotBoundaries } from "./capability-boundaries";

import { type ReactNode, type RefObject, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { OfficeActionWorkbench, normalizeOfficeAction, type OfficeAction } from "./office-action-workbench";
import { UnifiedWorkbench, runSpace, type WorkbenchSpace } from "./unified-workbench";
import { TodoBatch, type MinutesSeed } from "./todo-batch";
import { MinutesIntake } from "./minutes-intake";
import { workerStages } from "./worker-stages";
import { OFFICE_EXAMPLES, officeTaskTitle } from "./task-journey";
import { TaskBoard, TaskSteer, type SteerRequest } from "./task-board";
import { simulatedBody } from "./demo-mode";
import {
  IconAlertTriangle,
  IconArrowLeft,
  IconArrowRight,
  IconAdjustments,
  IconCheck,
  IconChevronDown,
  IconChevronRight,
  IconCircleCheck,
  IconCircleDot,
  IconClock,
  IconDatabase,
  IconDownload,
  IconEye,
  IconFile,
  IconFileDescription,
  IconFolder,
  IconFolderOpen,
  IconGitCommit,
  IconInfoCircle,
  IconLoader2,
  IconPlayerPause,
  IconPlayerPlay,
  IconPlayerStop,
  IconPlus,
  IconRefresh,
  IconRoute,
  IconRobot,
  IconSearch,
  IconSend,
  IconShieldCheck,
  IconSparkles,
  IconX,
  IconListCheck,
} from "@tabler/icons-react";

type ConnectionState = "connecting" | "available" | "live" | "reconnecting" | "offline";
type WorkspaceStatus = "checking" | "online" | "unavailable";
type WorkspaceView = "data" | "loop" | "result" | "actions";
type FileTypeFilter = string;
type PreviewKind = "table" | "document" | "pdf" | "text" | "unavailable";
type LoopPhase = "observe" | "plan" | "act" | "verify" | "evidence_gate" | "commit";
type LoopCommand = "pause" | "resume" | "steer" | "stop" | "rollback" | "decision" | "topology_override";
type LoopControlOptions = {
  instruction?: string;
  branchId?: string;
  artifactVersion?: number;
  decisionAction?: "accept" | "decline" | "defer" | "cancel";
  findingId?: string;
  resolutionId?: string;
  selectedOptionId?: FindingDecisionOption["option_id"];
  selectedCandidateId?: string;
  decisionRequestId?: string;
  sourceRevision?: string;
  feedback?: string;
  topologyMode?: "single_controller";
};
type EvidenceRole = "expected" | "observed" | "support" | "contradiction" | "context";
type EvidenceAnchor = {
  file_ref: string;
  role: EvidenceRole;
  label: string;
  locator_kind: "text_lines" | "table_rows";
  start: number;
  end: number;
  excerpt: string;
};
type EvidenceCandidate = {
  candidate_id: string;
  file_ref: string;
  locator_kind: EvidenceAnchor["locator_kind"];
  start: number;
  end: number;
  excerpt: string;
  source_revision?: string | null;
  context_before?: string | null;
  context_after?: string | null;
};
type DecisionRequest = {
  request_id: string;
  finding_id: string;
  resolution_id: string | null;
  branch_id: string | null;
  source_revision: string | null;
  expected_version: number | null;
  idempotency_ref: string | null;
  candidate_ids: string[];
  consequence: string;
  state: "pending" | "deferred" | "accepted" | "declined" | "cancelled" | "rejected" | "stale" | null;
};
type EvidenceResolution = {
  resolution_id: string;
  finding_id: string;
  finding_title: string;
  fact_summary: string | null;
  impact: string | null;
  branch_id: string | null;
  file_ref: string;
  role: EvidenceRole;
  label: string;
  query_excerpt: string;
  status: "exact" | "ambiguous" | "unavailable" | "stale" | "rejected";
  reason: string;
  candidates: EvidenceCandidate[];
  selected_candidate_id: string | null;
  source_revision?: string | null;
  decision_request?: DecisionRequest | null;
  decision_status?: DecisionRequest["state"];
};
type FindingDecisionOption = {
  option_id: "A" | "B" | "C";
  label: string;
  meaning: string;
  agent_next_step: string;
  next_instruction: string;
  affected_branch_ids: string[];
  required_file_refs: string[];
  estimated_additional_rounds: number;
  external_action: "none";
};
type FindingReview = {
  requires_human_decision: boolean;
  question: string;
  why_human: string;
  options: FindingDecisionOption[];
  recommended_option_id: FindingDecisionOption["option_id"] | null;
  recommendation_reason: string;
  after_confirmation: string;
};

type WorkspaceTreeFolder = {
  path: string;
  label: string;
  summary: string;
  availability: HarnessFolder["availability"];
  files: HarnessFile[];
  folders: WorkspaceTreeFolder[];
  fileCount: number;
};

type EvidenceReviewRequest = {
  reviewKey: string;
  kind: "finding" | "gap" | "proposal" | "resolution";
  eyebrow: string;
  title: string;
  detail: string;
  factSummary: string | null;
  impact: string | null;
  review: FindingReview | null;
  status: string;
  roundNumber: number | null;
  branchTitle: string | null;
  fileRefs: string[];
  anchors: EvidenceAnchor[];
  findingId: string | null;
  affectedBranchIds: string[];
  resolution: EvidenceResolution | null;
  decisionRecord: DecisionRecord | null;
  decisionRequest: DecisionRequest | null;
  serverFact: string;
  boundary: string;
  gapRecovery: GapRecoveryContext | null;
};

type GapRecoveryContext = {
  cause: "analysis_output" | "source_location" | "evidence_missing" | "handoff_review";
  branchId: string | null;
  branchTitle: string;
  branchObjective: string;
  attemptedFileRefs: string[];
  verifiedFileRefs: string[];
  analysisCalled: boolean;
  analysisOutputUsed: boolean;
  mode: "resume_branch" | "new_run" | "inspect_only";
  nextInstruction: string;
  newRunInstruction: string;
};

export type HarnessFile = {
  file_ref: string;
  folder_id: string;
  display_label: string;
  display_group: string;
  display_path: string;
  display_summary: string;
  extension: string;
  mime: string;
  size: number;
  preview_kind: PreviewKind;
  preview_available: boolean;
};

type HarnessFolder = {
  folder_id: string;
  display_label: string;
  display_summary: string;
  availability: "local_input_bundle" | "task_only_requires_external_system";
  external_dependency_label: string | null;
  file_count: number;
  total_bytes: number;
  files: HarnessFile[];
};

type HarnessWorkspace = {
  workspace_id: "forte-public-office";
  title: string;
  dataset_label: string;
  dataset_version: string;
  source_label: string;
  license: string;
  data_boundary: string;
  file_count: number;
  folder_count: number;
  previewable_file_count: number;
  quietStatus?: { files: number; previewable: number };
  folders: HarnessFolder[];
};

type PreviewSecurity = {
  integrity_verified: boolean;
  read_only: boolean;
  active_content_executed: boolean;
  external_resources_loaded: boolean;
  notes: string[];
};

type HarnessPreview = {
  workspace_id: string;
  file_ref: string;
  folder_id: string;
  display_label: string;
  display_group: string;
  display_path: string;
  display_summary: string;
  mime: string;
  size: number;
  kind: PreviewKind;
  sheet_name: string | null;
  columns: string[];
  rows: { row_number: number; values: string[] }[];
  total_rows: number | null;
  text: string | null;
  page_count: number | null;
  truncated: boolean;
  security: PreviewSecurity;
};

type ModelReceipt = { called: boolean; model: string; elapsed_ms: number; output_used: boolean };
type HarnessFinding = {
  finding_id: string | null;
  affected_branch_ids: string[];
  title: string;
  detail: string;
  fact_summary: string | null;
  impact: string | null;
  file_refs: string[];
  evidence_anchors: EvidenceAnchor[];
  evidence_resolutions: EvidenceResolution[];
  decision_request: DecisionRequest | null;
  review: FindingReview | null;
};
type HarnessResult = { summary: string; findings: HarnessFinding[]; follow_ups: string[]; review_required: boolean };
type HarnessServerEvent = { sequence: number; event_name: string; occurred_at?: string; message?: string };

type NarrativeConflict = {
  conflict_id: string;
  kind: "incomplete_coverage" | "outcome_count_mismatch" | "priority_mismatch" | "unsupported_solution_claim" | "redundant_completed_work" | "outcome_revision_mismatch";
  narrative_path: string;
  narrative_excerpt: string;
  outcome_path: string;
  expected: string;
  observed: string;
  severity: "warning" | "error";
};

type NarrativeReconciliation = {
  reconciliation_id: string;
  round_number: number;
  status: "consistent" | "partial" | "contradictory" | "stale" | "not_applicable";
  authority: "deterministic_outcome" | "model_only";
  model_disposition: "adopted" | "supplemental" | "rejected";
  outcome_revision: string | null;
  effect_receipt_id: string | null;
  model_returned: boolean;
  comparable_claim_count: number;
  conflicts: NarrativeConflict[];
  message: string;
  checked_at: string;
  external_action: "none";
};

type LoopContract = {
  contract_version: string;
  output_policy: "workspace_files_allowed" | "analysis_only";
  goal: string;
  scope_mode: "whole_workspace";
  allowed_file_refs: string[];
  completion_criteria: string[];
  max_rounds: number;
  max_files_per_round: number;
  max_model_calls: number;
  deadline_seconds: number;
  external_action: "none";
};

type LoopBudget = {
  max_rounds: number;
  max_files_per_round: number;
  max_model_calls: number;
  deadline_seconds: number;
  rounds_used: number;
  files_verified: number;
  model_calls_used: number;
  elapsed_ms: number;
  stop_reason: string | null;
};

type EvidenceGap = {
  gap_id: string;
  branch_id: string | null;
  label: string;
  detail: string;
  candidate_file_refs: string[];
};

type UncoveredRequirement = {
  title: string;
  objective: string;
  reason: string;
};

type DeferredRequirement = UncoveredRequirement & {
  candidate_file_refs: string[];
};

type LoopNextStep = {
  decision: "pending" | "next_round" | "completed" | "budget_exhausted" | "waiting_input" | "user_stopped" | "failed";
  reason: string;
  next_question: string | null;
  candidate_file_refs: string[];
  candidate_branch_ids: string[];
  ready_branch_ids: string[];
  recovery_kind: "source_location" | "analysis_output" | null;
  evidence_resolutions: EvidenceResolution[];
  decision_requests: DecisionRequest[];
};

type InputCoverage = {
  file_ref: string;
  unit: "characters" | "rows" | "metadata";
  provided_count: number;
  total_count: number | null;
  bounded: boolean;
};

type LoopRound = {
  round_number: number;
  status: "running" | "completed" | "stopped" | "failed";
  phase: LoopPhase;
  question: string;
  steer_instruction: string | null;
  input_file_refs: string[];
  model_input_coverage: InputCoverage[];
  branch_ids: string[];
  plan: HarnessPlanNode[];
  plan_summary: string | null;
  selection_reason: string | null;
  uncovered_requirements: UncoveredRequirement[];
  deferred_requirements: DeferredRequirement[];
  model_receipt: ModelReceipt | null;
  result: HarnessResult | null;
  analysis_receipt: ModelReceipt | null;
  narrative_reconciliation: NarrativeReconciliation | null;
  verified_file_refs: string[];
  evidence_gaps: EvidenceGap[];
  next_step: LoopNextStep | null;
};

type LoopBranch = {
  branch_id: string;
  unit_id: string;
  round_number: number;
  parent_branch_id: string | null;
  title: string;
  objective: string;
  depends_on: string[];
  input_file_refs: string[];
  verified_file_refs: string[];
  missing_file_refs: string[];
  status: "running" | "pending" | "blocked" | "completed" | "waiting_input" | "stopped" | "failed" | "rejected";
  requires_human_gate: boolean;
  created_at: string;
  updated_at: string;
};

type LoopBrief = {
  outcome: "completed" | "bounded" | "user_stopped";
  summary: string;
  verified_file_refs: string[];
  unresolved_gaps: EvidenceGap[];
  rounds_completed: number;
  external_action: "none";
};

type ArtifactVersion = {
  artifact_id: string;
  version: number;
  title: string;
  kind: "evidence_brief";
  status: "draft" | "verified" | "committed";
  round_number: number;
  summary: string;
  findings: HarnessFinding[];
  follow_ups: string[];
  evidence_gaps: EvidenceGap[];
  source_file_refs: string[];
  finding_count: number;
  parent_version: number | null;
  created_at: string;
  review_required: true;
  external_action: "none";
};

type ArtifactCheck = {
  check_id: string;
  label: string;
  passed: boolean;
  detail: string;
};

type ArtifactSelfTest = {
  instruction: string;
  expected_files: string[];
  commands: string[];
  expected_checks: string[];
  failure_signals: string[];
  test_manifest_file: string | null;
  test_manifest_matches_collected: boolean | null;
  test_suites: ArtifactTestSuite[];
};

type ArtifactTestSuite = {
  suite_id: string;
  label: string;
  test_files: string[];
  test_count: number;
  test_ids: string[];
};

type BusinessGate = {
  gate_id: string;
  label: string;
  passed: boolean;
  numerator: number;
  denominator: number;
  operator: ">=" | "==" | "<=";
  threshold: number;
  actual: number;
  unit: "percent" | "count";
  formula: string;
  source_rule: string;
  result: string;
};

type BusinessMetric = {
  metric_id: string;
  label: string;
  numerator: number;
  denominator: number;
  value: number;
  unit: "percent" | "count";
  formula: string;
  source_note: string;
};

type BusinessRecord = {
  record_id: string;
  title: string;
  module: string;
  priority: string;
  owner: string;
  configuration_status: string;
  test_status: string;
  test_reason: string;
  total_cases: number;
  passed_cases: number;
  compatibility_issue_count: number;
  compatibility_issue_environments: string[];
  rules_hit: string[];
  base_risk_level: "none" | "minor" | "major" | "severe";
  compatibility_risk_level: "none" | "minor" | "severe";
  final_risk_level: "none" | "minor" | "major" | "severe";
  affected_gate_ids: string[];
  source_locations: string[];
  remediation_action: string;
  exit_condition: string;
};

type BusinessGateOutcome = {
  outcome_id: string;
  outcome_kind: "release_readiness" | "legal_delegation_review";
  status: "passed" | "failed" | "invalid";
  decision: string;
  summary: string;
  total_gate_count: number;
  failed_gate_count: number;
  gates: BusinessGate[];
  auxiliary_metrics: BusinessMetric[];
  records: BusinessRecord[];
  external_action: "none";
};

type LegalRuleAssessment = {
  assessment_id: string;
  rule_id: string;
  rule_name: string;
  rule_level: "high" | "medium" | "low";
  status: "triggered" | "not_triggered" | "unverifiable";
  source_locator: string;
  excerpt: string;
  fact: string;
  judgment: string;
  reason: string;
  owner: string;
  remediation_action: string;
  exit_condition: string;
};

type LegalDocumentReview = {
  document_id: string;
  document_name: string;
  source_file_ref: string;
  highest_triggered_level: "none" | "low" | "medium" | "high";
  triggered_count: number;
  unverifiable_count: number;
  signing_evidence_status: "present" | "absent" | "unverifiable";
  summary: string;
  assessments: LegalRuleAssessment[];
};

type LegalReviewOutcome = {
  outcome_id: string;
  status: "cleared" | "review_required" | "invalid";
  decision: string;
  summary: string;
  document_count: number;
  rule_count: number;
  assessment_count: number;
  high_risk_document_count: number;
  medium_risk_document_count: number;
  low_risk_document_count: number;
  no_trigger_document_count: number;
  critical_unverifiable_count: number;
  signing_evidence_count: number;
  human_review_required: boolean;
  signing_status: "evidence_present" | "evidence_incomplete" | "invalid";
  documents: LegalDocumentReview[];
  external_action: "none";
};

type CandidateConditionAssessment = {
  assessment_id: string;
  role_id: "merchant_bd" | "text_evaluation";
  candidate_id: string;
  candidate_name: string;
  condition_id: string;
  condition_type: "responsibility" | "default_threshold" | "required" | "preferred" | "bonus";
  condition_label: string;
  jd_source_file_ref: string;
  jd_locator: string;
  jd_excerpt: string;
  resume_source_file_ref: string;
  resume_locator: string;
  resume_excerpt: string;
  resume_evidence_present: boolean;
  status: "met" | "not_met" | "unverifiable" | "human_exception_required";
  fact: string;
  judgment: string;
  reason: string;
  owner: string;
  review_action: string;
  exit_condition: string;
};

type CandidateRoleReview = {
  review_id: string;
  role_id: "merchant_bd" | "text_evaluation";
  role_name: string;
  jd_source_file_ref: string;
  candidate_id: string;
  candidate_name: string;
  resume_source_file_ref: string;
  recommendation: "recommended_for_human_review" | "explicit_hard_gap" | "insufficient_evidence" | "exception_review_required";
  condition_count: number;
  met_count: number;
  not_met_count: number;
  unverifiable_count: number;
  human_exception_count: number;
  summary: string;
  assessments: CandidateConditionAssessment[];
};

type CandidateReviewOutcome = {
  outcome_id: string;
  status: "review_required" | "invalid";
  decision: string;
  summary: string;
  role_count: number;
  candidate_count: number;
  review_count: number;
  assessment_count: number;
  met_count: number;
  not_met_count: number;
  unverifiable_count: number;
  human_exception_count: number;
  recommended_for_human_review_count: number;
  explicit_hard_gap_count: number;
  insufficient_evidence_count: number;
  exception_review_required_count: number;
  human_review_required: true;
  fairness_evaluated: false;
  reviews: CandidateRoleReview[];
  external_action: "none";
};

type FinanceCandidateSource = {
  period_id: "2025_h1" | "2025_h2" | "2026";
  period_label: string;
  source_file_ref: string;
  file_name: string;
  sheet_name: string;
  row_number: number;
  locator: string;
  direction: "借";
  ending_balance: string;
};

type FinanceCandidate = {
  candidate_id: string;
  key: string;
  subject: string;
  customer: string;
  sources: FinanceCandidateSource[];
  review_action: string;
  exit_condition: string;
};

type FinanceReviewOutcome = {
  outcome_id: string;
  status: "review_required" | "invalid";
  decision: string;
  summary: string;
  period_ids: ("2025_h1" | "2025_h2" | "2026")[];
  unpaid_count: number;
  unpaid_total: string;
  unreceived_count: number;
  unreceived_total: string;
  candidate_count: number;
  candidates: FinanceCandidate[];
  method: string;
  limitations: string[];
  human_review_required: true;
  original_inputs_modified: false;
  external_action: "none";
};

type OutboundRuleParameter = {
  name: string;
  value: string;
  unit: string | null;
};

type OutboundRule = {
  rule_id: string;
  group: "TIME" | "FREQ" | "RECORD" | "IDENTITY" | "THIRD_PARTY" | "PROHIBIT" | "CONNECT" | "PTP" | "SOFT" | "HARD" | "DISPUTE" | "INVALID" | "TERMINAL" | "PAYMENT" | "REDIAL";
  source_file_ref: string;
  locator: string;
  excerpt: string;
  parameters: OutboundRuleParameter[];
  expected_relation: string;
  expected_action: string;
  coverage_state: "covered" | "unsupported" | "conflict";
  mapped_node_ids: string[];
  mapped_edge_ids: string[];
  mapped_guard_ids: string[];
  mapped_terminal_ids: string[];
};

type OutboundNode = {
  node_id: string;
  label: string;
  kind: "start" | "gate" | "decision" | "action" | "terminal";
  source_rule_ids: string[];
  future_action: boolean;
};

type OutboundEdge = {
  edge_id: string;
  from_node_id: string;
  to_node_id: string;
  label: string;
  guard_ids: string[];
  source_rule_ids: string[];
  future_action: boolean;
};

type OutboundGuard = {
  guard_id: string;
  label: string;
  parameters: OutboundRuleParameter[];
  source_rule_ids: string[];
};

type OutboundTerminal = {
  terminal_id: string;
  node_id: string;
  label: string;
  source_rule_ids: string[];
  source_listed: boolean;
};

type OutboundGraphIntegrity = {
  unique_start: boolean;
  unique_ids: boolean;
  no_dangling_edges: boolean;
  all_nodes_reachable: boolean;
  all_terminals_reachable: boolean;
  every_nonterminal_has_outgoing: boolean;
  every_node_can_reach_terminal: boolean;
  critical_order_valid: boolean;
  third_party_boundary_valid: boolean;
  all_rules_mapped: boolean;
};

type OutboundFlowOutcome = {
  outcome_id: string;
  status: "approval_required" | "invalid";
  decision: string;
  summary: string;
  source_rule_group_count: number;
  atomic_requirement_count: number;
  covered_count: number;
  unsupported_count: number;
  conflict_count: number;
  node_count: number;
  edge_count: number;
  guard_count: number;
  terminal_count: number;
  reachable_terminal_count: number;
  parameters: OutboundRuleParameter[];
  rules: OutboundRule[];
  nodes: OutboundNode[];
  edges: OutboundEdge[];
  guards: OutboundGuard[];
  terminals: OutboundTerminal[];
  graph_integrity: OutboundGraphIntegrity;
  human_approval_required: true;
  legal_opinion: false;
  original_inputs_modified: false;
  external_action: "none";
};

type CustomerSegmentationRule = {
  rule_id: string;
  category: "cleaning" | "classification" | "priority" | "exclusion" | "report";
  source_file_ref: string;
  locator: string;
  excerpt: string;
  parameters: string[];
};

type CustomerSampleDecision = {
  sample_id: string;
  source_file_ref: string;
  source_row: number;
  source_locator: string;
  industry: string;
  company_size: string;
  respondent_role: string;
  raw_scores: Record<string, string>;
  cleaned_scores: Record<string, number>;
  transformations: string[];
  matched_profiles: string[];
  priority_applied: boolean;
  final_label: string | null;
  exclusion_reason: "exact_duplicate" | "unclassified" | null;
  duplicate_of: string | null;
  rule_refs: string[];
};

type CustomerSegmentationOutcome = {
  outcome_id: string;
  status: "sales_review_required" | "invalid";
  decision: string;
  summary: string;
  source_row_count: number;
  unique_payload_count: number;
  duplicate_count: number;
  classified_count: number;
  unclassified_count: number;
  excluded_count: number;
  profile_counts: Record<string, number>;
  parameters: {
    parsing_encoding: "utf-8-sig" | "utf-8" | "gb18030";
    missing_score_default: number;
    chinese_number_domain: string;
    profile_thresholds: Record<string, number>;
    profile_priority: string[];
    duplicate_policy: "exact_non_id_payload";
  };
  rules: CustomerSegmentationRule[];
  samples: CustomerSampleDecision[];
  duplicate_policy_assumption: "exact_non_id_payload";
  policy_assumption_review_required: true;
  priority_witness_count: number;
  strategy_evidence_status: "no_approved_strategy_source";
  human_review_required: true;
  original_inputs_modified: false;
  external_action: "none";
};

type SREObservation = {
  observation_id: string;
  category: string;
  statement: string;
  source_file_ref: string;
  locator: string;
  excerpt: string;
  fields: Record<string, string>;
  status: "observed" | "unclassified";
};

type SRESourceConflict = {
  conflict_id: string;
  title: string;
  statement: string;
  side_a_observation_ids: string[];
  side_b_observation_ids: string[];
  locators: string[];
  impact: string;
  status: "open" | "resolved";
};

type SREHypothesis = {
  hypothesis_id: string;
  statement: string;
  confidence: "low" | "medium" | "high";
  supporting_observation_ids: string[];
  supporting_locators: string[];
  counter_evidence_ids: string[];
  counter_evidence_locators: string[];
  limitations: string[];
};

type SREActionProposal = {
  proposal_id: string;
  kind: "read_only_preflight" | "write_change" | "business_mitigation";
  title: string;
  risk_level: "low" | "medium" | "high";
  command_template: string | null;
  action_text: string | null;
  target_status: "unresolved" | "not_applicable";
  target_rationale: string;
  preconditions: string[];
  rollback: string;
  verify_after: string[];
  official_reference: string | null;
  approval_required: true;
  executed: false;
  source_observation_ids: string[];
};

type SREDiagnosisOutcome = {
  outcome_id: string;
  status: "incident_review_required" | "invalid";
  decision: string;
  summary: string;
  source_line_count: number;
  cluster_facts: Record<string, unknown>;
  node_facts: Record<string, unknown>;
  metric_facts: Record<string, unknown>;
  timeline: string[];
  observation_count: number;
  conflict_count: number;
  hypothesis_count: number;
  proposal_count: number;
  business_mitigation_count: number;
  unclassified_count: number;
  observations: SREObservation[];
  source_conflicts: SRESourceConflict[];
  hypotheses: SREHypothesis[];
  action_proposals: SREActionProposal[];
  business_mitigations: SREActionProposal[];
  resolved_target_count: 0;
  human_review_required: true;
  original_inputs_modified: false;
  external_action: "none";
};

type UXRule = {
  rule_id: string;
  kind: "severity" | "frequency" | "priority" | "disposition";
  name: string;
  locator: string;
  excerpt: string;
  parameters: Record<string, string>;
};

type UXSpecElement = {
  spec_id: string;
  page_name: string;
  page_order: number;
  element_name: string;
  element_order: number;
  requirement: string;
  locator: string;
};

type UXMappingDecision = {
  mapping_id: string;
  page_name: string;
  operation: string;
  status: "controlled_adapter_assumption" | "unmapped";
  spec_id: string | null;
  element_name: string | null;
  candidate_spec_ids: string[];
  mapping_basis: string;
  review_required: true;
};

type UXRowDecision = {
  row_number: number;
  locator: string;
  page_name: string;
  page_path: string;
  operation: string;
  operation_result: string;
  pain_type: string;
  failure_reason: string;
  misclick_count: number;
  exit_node: string;
  retry_count: number;
  status: "included" | "excluded" | "manual_review";
  group_id: string | null;
  mapping_id: string | null;
  mapping_status: "controlled_adapter_assumption" | "unmapped" | "not_applicable";
  duplicate_group_id: string | null;
  duplicate_ordinal: number;
  reason: string;
  data_quality_flags: string[];
};

type UXGroupRuleRef = {
  role: "severity" | "frequency" | "priority";
  rule_id: string;
  locator: string;
  application: "applied" | "conflict_side";
};

type UXGroup = {
  group_id: string;
  page_name: string;
  page_path: string;
  operation: string;
  spec_id: string;
  element_name: string;
  pain_type: string;
  severity: "严重" | "中等" | "轻微";
  scenario_count: number;
  denominator: number;
  ratio: string;
  frequency: "高频" | "中频" | "低频" | "边界待确认";
  priority: "P0" | "P1" | "P2" | "P3" | "P4" | null;
  disposition: string;
  spec_requirement: string;
  contributing_row_locators: string[];
  mapping_status: "controlled_adapter_assumption";
  mapping_basis: string;
  rule_refs: UXGroupRuleRef[];
  data_quality_flags: string[];
  suggestion_status: "no_approved_solution_source";
  suggestion_template: string;
};

type UXRuleConflict = {
  conflict_id: string;
  title: string;
  locators: string[];
  statement: string;
  impact: string;
  status: "open" | "resolved";
};

type UXPrioritizationOutcome = {
  outcome_id: string;
  status: "prioritization_review_required" | "invalid";
  decision: string;
  summary: string;
  source_row_count: number;
  analyzed_row_count: number;
  included_pain_row_count: number;
  excluded_no_pain_count: number;
  success_with_pain_count: number;
  group_count: number;
  priority_counts: Record<string, number>;
  duplicate_group_count: number;
  duplicate_extra_count: number;
  unmapped_count: number;
  uncovered_spec_count: number;
  rules: UXRule[];
  specs: UXSpecElement[];
  mappings: UXMappingDecision[];
  groups: UXGroup[];
  row_decisions: UXRowDecision[];
  rule_conflicts: UXRuleConflict[];
  suggestion_status: "no_approved_solution_source";
  human_review_required: true;
  original_inputs_modified: false;
  external_action: "none";
};

type WorkspaceArtifact = {
  artifact_id: string;
  capability_id: string;
  scenario_id: string;
  title: string;
  file_name: string;
  media_type: "text/csv" | "text/markdown" | "application/zip" | "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
  size: number;
  version: number;
  round_number: number;
  source_file_refs: string[];
  validator_id: string;
  verifier_status: "passed" | "failed";
  checks: ArtifactCheck[];
  summary: string;
  covered_period: string | null;
  statistic_basis: string | null;
  purpose: string | null;
  record_count: number | null;
  deliverable_type: string | null;
  key_outputs: string[];
  key_outputs_label: string | null;
  review_guidance: string | null;
  execution_summary: string | null;
  self_test: ArtifactSelfTest | null;
  business_gate_outcome: BusinessGateOutcome | null;
  legal_review_outcome: LegalReviewOutcome | null;
  candidate_review_outcome: CandidateReviewOutcome | null;
  finance_review_outcome: FinanceReviewOutcome | null;
  outbound_flow_outcome: OutboundFlowOutcome | null;
  customer_segmentation_outcome: CustomerSegmentationOutcome | null;
  sre_diagnosis_outcome: SREDiagnosisOutcome | null;
  ux_prioritization_outcome: UXPrioritizationOutcome | null;
  download_path: string;
  created_at: string;
  original_inputs_modified: false;
  review_required: true;
  external_action: "none";
};

type EffectReceipt = {
  receipt_id: string;
  capability_id: string;
  scenario_id: string;
  status: "passed" | "failed" | "blocked_external_boundary" | "unsupported_local_capability";
  state: string;
  action: string;
  observation: string;
  cost: string;
  result: string;
  source_file_refs: string[];
  artifact_ids: string[];
  prohibited_side_effects: string[];
  business_gate_outcome: BusinessGateOutcome | null;
  legal_review_outcome: LegalReviewOutcome | null;
  candidate_review_outcome: CandidateReviewOutcome | null;
  finance_review_outcome: FinanceReviewOutcome | null;
  outbound_flow_outcome: OutboundFlowOutcome | null;
  customer_segmentation_outcome: CustomerSegmentationOutcome | null;
  sre_diagnosis_outcome: SREDiagnosisOutcome | null;
  ux_prioritization_outcome: UXPrioritizationOutcome | null;
  created_at: string;
  external_action: "none";
};

type ArtifactCheckSummary = {
  passed: number;
  total: number;
  projected: number;
  shared: boolean;
  sameChecklist: boolean;
};

function summarizeArtifactChecks(artifacts: WorkspaceArtifact[]): ArtifactCheckSummary {
  const checksById = new Map<string, boolean>();
  const checklistKeys = new Set<string>();
  let projected = 0;
  for (const artifact of artifacts) {
    checklistKeys.add(artifactChecklistKey(artifact));
    for (const check of artifact.checks) {
      projected += 1;
      checksById.set(check.check_id, (checksById.get(check.check_id) ?? true) && check.passed);
    }
  }
  return {
    passed: [...checksById.values()].filter(Boolean).length,
    total: checksById.size,
    projected,
    shared: projected > checksById.size,
    sameChecklist: artifacts.length > 1 && checklistKeys.size === 1 && !checklistKeys.has(""),
  };
}

function artifactChecklistKey(artifact: WorkspaceArtifact): string {
  return [...new Set(artifact.checks.map((check) => check.check_id))].sort().join("\u0000");
}

type LoopCommit = {
  commit_id: string;
  artifact_id: string;
  artifact_version: number;
  operation: "commit" | "rollback";
  parent_commit_id: string | null;
  summary: string;
  committed_at: string;
  external_action: "none";
};

type DecisionRecord = {
  decision_id: string;
  action: "accept" | "decline" | "defer" | "cancel";
  finding_id: string;
  resolution_id: string | null;
  branch_id: string | null;
  selected_option_id: FindingDecisionOption["option_id"] | null;
  selected_candidate_id: string | null;
  feedback: string | null;
  idempotency_ref: string | null;
  recorded_at: string;
  accepted_task_version: number;
  external_action: "none";
};

export type HarnessPlanNode = {
  node_id: string;
  label: string;
  description: string;
  depends_on: string[];
  source_refs: string[];
  tool: string;
  needs_human: boolean;
  side_effect: "none" | "run_workspace_write" | "external_action";
};

export type HarnessRun = {
  execution_policy: "manual" | "automatic_readonly";
  simulated: boolean;
  office_action: OfficeAction | null;
  workflow: WorkflowGraph | null;
  run_id: string;
  task_id: string;
  task_version: number;
  run_sequence: number;
  parent_run_id: string | null;
  continuation_reason: string | null;
  carried_branch_id: string | null;
  base_artifact_version: number | null;
  base_task_commit: string | null;
  workspace_revision: string;
  recheck_file_refs: string[];
  source_revision_changed: boolean;
  workspace_id: string;
  status: string;
  version: number;
  last_event_sequence: number;
  instruction: string;
  source_documents: HarnessFile[];
  contract: LoopContract;
  budget: LoopBudget;
  rounds: LoopRound[];
  current_round: number;
  control_state: "running" | "pause_requested" | "paused" | "stop_requested" | "stopped";
  decision_records: DecisionRecord[];
  decision_requests: DecisionRequest[];
  branches: LoopBranch[];
  active_branch_id: string | null;
  artifact_versions: ArtifactVersion[];
  workspace_artifacts: WorkspaceArtifact[];
  effect_receipts: EffectReceipt[];
  commits: LoopCommit[];
  last_commit: LoopCommit | null;
  recovered: boolean;
  brief: LoopBrief | null;
  plan: HarnessPlanNode[];
  plan_summary?: string;
  selection_reason?: string;
  selected_skills?: string[];
  model_receipt: ModelReceipt | null;
  analysis_receipt: ModelReceipt | null;
  result: HarnessResult | null;
  narrative_reconciliation: NarrativeReconciliation | null;
  validation_errors: string[];
  events: HarnessActivityItem[];
  topology_admission: TopologyAdmission | null;
  post_risk_assessment?: PostRiskAssessment | null;
  worker_runs: WorkerRunReceipt[];
  shared_artifacts: SharedArtifactReceipt[];
  work_units: WorkUnitReceipt[];
  contributions: ContributionReceipt[];
  adaptive_reviews?: { review_id: string; status: string; reason: string; called: boolean; after_wave: number; origin?: "single_agent" | "worker_wave";
    output_used: boolean; added_branch_ids: string[];
    additions: { title: string; reason: string }[] }[];
};

type TaskPointer = {
  task_id: string;
  goal: string;
  task_version: number;
  current_run_id: string;
  run_sequence: number;
  parent_run_id: string | null;
  current_artifact_id: string | null;
  current_artifact_version: number | null;
  current_commit_id: string | null;
  lineage: Array<{ run_id: string; run_sequence: number; parent_run_id: string | null; status: string; instruction: string }>;
};

type TopologyAdmission = {
  mode: "single_controller" | "fixed_workflow" | "adaptive_readonly_workers";
  rule_trail: { code: string; label: string }[];
  work_unit_breadth: number;
  independent_branch_count: number;
  dependency_parallelism: number;
  source_span: number;
  remaining_model_calls: number;
  remaining_time_seconds: number;
  external_action: "none";
  reasons: string[];
  user_confirmation_required: boolean;
};

type InvariantCheck = {
  code: string;
  label: string;
  passed: boolean;
  detail: string;
};

type PostRiskAssessment = {
  gate_version: string;
  checked_count: number;
  violation_count: number;
  decision: "single_fast_path" | "escalate_multi_agent";
  decision_label: string;
  summary: string;
  checks: InvariantCheck[];
  violated_checks: InvariantCheck[];
  evidence_basis: string;
  calibration_ref: string;
};

type OutputPreference = "auto" | "analysis_only" | "workspace_files_allowed";

type WorkerRunReceipt = {
  worker_run_id: string;
  branch_id: string;
  outcome: string;
  summary: string;
  source_file_refs: string[];
  model_called: boolean;
  output_used: boolean;
  elapsed_ms: number;
  error: string | null;
  work_role: string | null;
  repair_count: number;
  dependency_assessments: Array<{ contribution_id: string; verdict: string; explanation: string; evidence_anchors: EvidenceAnchor[] }>;
};

type SharedArtifactReceipt = {
  artifact_id: string;
  version: number;
  adopted_worker_run_ids: string[];
  waiting_branch_ids: string[];
  failed_worker_run_ids: string[];
  external_action: "none";
};

type WorkUnitReceipt = {
  work_unit_id: string;
  branch_id: string;
  unit_id: string;
  depends_on: string[];
  approved_file_refs: string[];
  state: string;
  attempt: number;
  version: number;
  latest_contribution_id: string | null;
  returned_at: string | null;
  status_reason: string | null;
};

type ContributionReceipt = {
  contribution_id: string;
  input_contribution_ids: string[];
  work_unit_id: string;
  branch_id: string;
  attempt: number;
  worker_run_id: string;
  approved_file_refs: string[];
  evidence_anchors: Array<Record<string, unknown>>;
  model_receipt: { called: boolean; output_used: boolean; elapsed_ms: number };
  gate_status: string;
  gate_reason: string;
  artifact_version: number | null;
  summary: string;
  created_at: string;
};

export type HarnessActivityItem = {
  sequence: number;
  eventName: string;
  label: string;
  detail: string;
  occurred_at?: string;
  tone: "neutral" | "model" | "success" | "warning";
};

export type HarnessActivityState = {
  officeAction?: OfficeAction | null;
  workspaceTitle: string;
  instruction: string | null;
  runStatus: string | null;
  connection: ConnectionState;
  planningReceipt: ModelReceipt | null;
  analysisReceipt: ModelReceipt | null;
  events: HarnessActivityItem[];
  resultReady: boolean;
  verifiedEffectReady: boolean;
  passedArtifactChecks: number;
  totalArtifactChecks: number;
  contract: LoopContract | null;
  budget: LoopBudget | null;
  rounds: LoopRound[];
  currentRound: number;
  controlState: HarnessRun["control_state"] | null;
  brief: LoopBrief | null;
  error: string | null;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";
const HEADERS = { "Content-Type": "application/json", "X-User-Id": "demo_user" };
const RUN_SESSION_KEY = "office-agent:forte-public-office:active-run";
const NEW_TASK_DRAFT_SESSION_KEY = "office-agent:forte-public-office:new-task-draft";
const NAMED_EVENTS = [
  "office_action_prepared", "office_action_confirm", "office_action_revise",
  "office_action_defer", "office_action_cancel", "office_action_undo",
  "office_action_edit_draft", "office_action_accept_draft", "office_action_record_decision",
  "workspace_index",
  "checkpoint_recovered",
  "round_started",
  "planning_started",
  "planning_completed",
  "plan_validation_rejected",
  "plan_validation",
  "topology_admission",
  "topology_confirmation_required",
  "worker_wave_reserved",
  "work_unit_started",
  "contribution_recorded",
  "work_unit_failed",
  "worker_wave_committed",
  "adaptive_review_started",
  "adaptive_review_completed",
  "worker_returned",
  "contribution_adopted",
  "contribution_waiting",
  "contribution_rejected",
  "topology_workers_completed",
  "ready_to_execute",
  "analysis_started",
  "analysis_completed",
  "analysis_no_response",
  "analysis_structure_rejected",
  "analysis_numeric_rejected",
  "analysis_validation_rejected",
  "analysis_scope_filtered",
  "decision_gate_suppressed",
  "analysis_partial_adopted",
  "analysis_partial_candidate",
  "analysis_recovery_required",
  "narrative_reconciliation_completed",
  "narrative_reconciliation_rejected",
  "evidence_disambiguation_required",
  "partial_artifact_saved",
  "decision_requested",
  "decision_recorded",
  "branch_resumed_from_checkpoint",
  "deterministic_office_tool_started",
  "run_workspace_artifact_written",
  "deterministic_verification_completed",
  "scenario_effect_failed",
  "scenario_effect_bounded",
  "result_validation",
  "evidence_gate",
  "control_pause_recorded",
  "control_paused",
  "control_resume_recorded",
  "control_steer_recorded",
  "control_steer_applied",
  "control_stop_recorded",
  "loop_committed",
  "loop_budget_stopped",
  "loop_stopped",
  "harness_failed",
];
const TERMINAL_EVENTS = new Set(["ready_to_execute", "loop_committed", "loop_budget_stopped", "loop_stopped", "harness_failed"]);
const TERMINAL_STATUSES = new Set(["ready_to_execute", "completed", "stopped", "failed"]);

function asText(value: unknown, fallback = "") { return typeof value === "string" ? value : fallback; }
function asStrings(value: unknown) { return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : []; }
function asNumber(value: unknown, fallback = 0) { return typeof value === "number" && Number.isFinite(value) ? value : fallback; }
function asStringRecord(value: unknown): Record<string, string> {
  if (!value || typeof value !== "object" || Array.isArray(value)) return {};
  return Object.fromEntries(Object.entries(value).filter((entry): entry is [string, string] => typeof entry[1] === "string"));
}
function asNumberRecord(value: unknown): Record<string, number> {
  if (!value || typeof value !== "object" || Array.isArray(value)) return {};
  return Object.fromEntries(Object.entries(value).filter((entry): entry is [string, number] => typeof entry[1] === "number" && Number.isFinite(entry[1])));
}

function normalizeDecisionRequest(value: unknown): DecisionRequest | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const requestId = asText(raw.decision_request_id || raw.request_id);
  const findingId = asText(raw.finding_id);
  if (!requestId || !findingId) return null;
  const expectedVersion = typeof raw.expected_version === "number"
    ? raw.expected_version
    : typeof raw.accepted_task_version === "number" ? raw.accepted_task_version : null;
  const rawCandidateIds = asStrings(raw.candidate_ids);
  const candidateIds = rawCandidateIds.length
    ? rawCandidateIds
    : Array.isArray(raw.candidates)
      ? raw.candidates.flatMap((candidate) => candidate && typeof candidate === "object" ? [asText((candidate as Record<string, unknown>).candidate_id)] : []).filter(Boolean)
      : [];
  return {
    request_id: requestId,
    finding_id: findingId,
    resolution_id: asText(raw.resolution_id) || null,
    branch_id: asText(raw.branch_id) || null,
    source_revision: asText(raw.source_revision || raw.sourceRevision) || null,
    expected_version: expectedVersion,
    idempotency_ref: asText(raw.idempotency_ref) || null,
    candidate_ids: candidateIds,
    consequence: asText(raw.consequence || raw.after_confirmation || raw.next_step, "只继续处理这一项，不修改原文件，不执行外部动作。"),
    state: normalizeDecisionState(raw.state || raw.decision_status || raw.status),
  };
}

function normalizeDecisionState(value: unknown): DecisionRequest["state"] {
  const state = asText(value).toLowerCase();
  if (state === "open") return "pending";
  if (state === "canceled") return "cancelled";
  return ["pending", "deferred", "accepted", "declined", "cancelled", "rejected", "stale"].includes(state)
    ? state as DecisionRequest["state"]
    : null;
}
function formatSize(value: number) {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}
function randomKey() {
  return `workspace-${Date.now()}-${globalThis.crypto?.randomUUID?.() ?? Math.random().toString(16).slice(2)}`;
}

function splitDisplayPath(path: string) {
  return path.split("/").map((part) => part.trim()).filter(Boolean);
}

function fileAncestorPaths(file: HarnessFile) {
  const parts = splitDisplayPath(file.display_path).slice(0, -1);
  return parts.map((_, index) => parts.slice(0, index + 1).join("/"));
}

function buildWorkspaceTree(workspace: HarnessWorkspace) {
  return workspace.folders.map((folder): WorkspaceTreeFolder => {
    const root: WorkspaceTreeFolder = {
      path: folder.display_label,
      label: folder.display_label,
      summary: folder.display_summary,
      availability: folder.availability,
      files: [],
      folders: [],
      fileCount: folder.files.length,
    };
    for (const file of folder.files) {
      const parts = splitDisplayPath(file.display_path);
      const nestedParts = parts[0] === folder.display_label || parts[0] === file.display_group
        ? parts.slice(1, -1)
        : parts.slice(0, -1);
      let parent = root;
      for (const part of nestedParts) {
        const childPath = `${parent.path}/${part}`;
        let child = parent.folders.find((candidate) => candidate.path === childPath);
        if (!child) {
          child = {
            path: childPath,
            label: part,
            summary: "资料子目录",
            availability: folder.availability,
            files: [],
            folders: [],
            fileCount: 0,
          };
          parent.folders.push(child);
        }
        child.fileCount += 1;
        parent = child;
      }
      parent.files.push(file);
    }
    return root;
  });
}

function filterWorkspaceTree(node: WorkspaceTreeFolder, query: string, extension: FileTypeFilter, ancestorMatches = false): WorkspaceTreeFolder | null {
  const normalizedQuery = query.trim().toLocaleLowerCase("zh-CN");
  const folderMatches = !normalizedQuery || `${node.label} ${node.path} ${node.summary}`.toLocaleLowerCase("zh-CN").includes(normalizedQuery);
  const includeDescendants = ancestorMatches || folderMatches;
  const files = node.files.filter((file) => {
    if (extension !== "ALL" && file.extension !== extension) return false;
    if (includeDescendants) return true;
    return `${file.display_label} ${file.display_path} ${file.display_summary} ${file.extension}`.toLocaleLowerCase("zh-CN").includes(normalizedQuery);
  });
  const folders = node.folders
    .map((folder) => filterWorkspaceTree(folder, query, extension, includeDescendants))
    .filter((folder): folder is WorkspaceTreeFolder => folder !== null);
  if (!files.length && !folders.length && !(folderMatches && node.fileCount === 0 && extension === "ALL")) return null;
  return { ...node, files, folders };
}

function uniqueFileRefs(refs: string[]) {
  return Array.from(new Set(refs));
}

type EvidenceGapGroup = {
  groupKey: string;
  gaps: EvidenceGap[];
  candidateFileRefs: string[];
};

function groupEvidenceGaps(gaps: EvidenceGap[]): EvidenceGapGroup[] {
  const groups = new Map<string, EvidenceGapGroup>();
  for (const gap of gaps) {
    const candidateFileRefs = uniqueFileRefs(gap.candidate_file_refs).sort();
    const normalizedDetail = gap.detail.trim().replace(/\s+/g, " ");
    const groupKey = candidateFileRefs.length > 0
      ? `sources:${candidateFileRefs.join(",")}|detail:${normalizedDetail}`
      : `gap:${gap.gap_id}`;
    const existing = groups.get(groupKey);
    if (existing) existing.gaps.push(gap);
    else groups.set(groupKey, { groupKey, gaps: [gap], candidateFileRefs });
  }
  return [...groups.values()];
}

function uniqueDecisionRequests(requests: DecisionRequest[]) {
  return Array.from(new Map(requests.map((request) => [request.request_id, request])).values());
}

function findingReviewRequest(finding: HarnessFinding, index: number, roundNumber: number | null, decisions: DecisionRecord[] = [], decisionRequests: DecisionRequest[] = []): EvidenceReviewRequest {
  const decisionRecord = [...decisions].reverse().find((item) => item.finding_id === finding.finding_id && item.resolution_id === null) ?? null;
  return {
    reviewKey: `finding:${roundNumber ?? "final"}:${index}:${finding.title}`,
    kind: "finding",
    eyebrow: "Agent 发现",
    title: finding.title,
    detail: finding.detail,
    factSummary: finding.fact_summary,
    impact: finding.impact,
    review: finding.review,
    status: "待人工复核",
    roundNumber,
    branchTitle: null,
    fileRefs: uniqueFileRefs([...finding.file_refs, ...finding.evidence_anchors.map((anchor) => anchor.file_ref)]),
    anchors: finding.evidence_anchors,
    findingId: finding.finding_id,
    affectedBranchIds: finding.affected_branch_ids,
    resolution: null,
    decisionRecord,
    decisionRequest: decisionRequests.find((item) => item.request_id === finding.decision_request?.request_id || (item.resolution_id === null && item.finding_id === finding.finding_id)) ?? finding.decision_request ?? null,
    serverFact: finding.evidence_anchors.length
      ? `服务端已把 ${finding.evidence_anchors.length} 处原文片段唯一定位到本轮安全预览，并核对文件范围。`
      : "相关 file_ref 已通过本轮允许范围与引用成员关系校验，但旧结果没有精确位置。",
    boundary: "高亮位置由服务端从逐字引用解析，只证明原文位置和引用成员关系；结论是否成立仍由你复核。",
    gapRecovery: null,
  };
}

function buildGapRecoveryContext(run: HarnessRun, round: LoopRound, branch: LoopBranch | null, gap: EvidenceGap): GapRecoveryContext {
  const worker = [...run.worker_runs].reverse().find((item) => item.branch_id === branch?.branch_id);
  const cause = worker?.dependency_assessments.some((item) => item.verdict !== "supported") ? "handoff_review" : round.next_step?.recovery_kind ?? "evidence_missing";
  const branchTitle = branch?.title ?? "当前证据分支";
  const branchObjective = branch?.objective ?? gap.detail;
  const attemptedFileRefs = uniqueFileRefs(branch?.input_file_refs.length ? branch.input_file_refs : gap.candidate_file_refs);
  const verifiedFileRefs = uniqueFileRefs(branch?.verified_file_refs ?? []);
  const terminal = TERMINAL_STATUSES.has(run.status);
  const mode = terminal
    ? "new_run"
    : run.status === "waiting_input" && branch?.status === "waiting_input"
      ? "resume_branch"
      : "inspect_only";
  const nextInstruction = cause === "handoff_review"
    ? `只重新核对“${branchTitle}”中前序结论的冲突或依据不足。保留不同口径，必须回到原文核对，不以重试或多数意见作为冲突已经解决的证明。`
    : cause === "analysis_output"
    ? `只重试“${branchTitle}”分支。重新读取相关文件，把结果整理为可校验的事实、影响和逐字引用；若仍无法形成结构，请明确缺少的字段、版本或记录。`
    : cause === "source_location"
      ? `只重试“${branchTitle}”分支。为每条候选结论寻找更长、唯一且可逐字匹配的原文；若找不到，保留缺口并说明缺少什么。`
      : `只重试“${branchTitle}”分支，围绕“${branchObjective}”补齐可唯一定位的原文证据。`;
  const newRunInstruction = [
    run.instruction,
    `续办分支：${branchTitle}`,
    `本次只聚焦“${branchObjective}”。请从整个资料库自主重新检索所需证据，不受上次候选文件限制。`,
    nextInstruction,
    "边界：只读分析，不修改原文件，不执行外部动作。",
  ].join("\n");
  return {
    cause,
    branchId: branch?.branch_id ?? gap.branch_id,
    branchTitle,
    branchObjective,
    attemptedFileRefs,
    verifiedFileRefs,
    analysisCalled: Boolean(worker?.model_called ?? round.analysis_receipt?.called),
    analysisOutputUsed: Boolean(worker?.output_used ?? round.analysis_receipt?.output_used),
    mode,
    nextInstruction,
    newRunInstruction,
  };
}

function gapReviewRequest(gap: EvidenceGap, index: number, round: LoopRound, branch: LoopBranch | null, run: HarnessRun): EvidenceReviewRequest {
  const recovery = buildGapRecoveryContext(run, round, branch, gap);
  const assessments = recovery.cause === "handoff_review" ? [...run.worker_runs].reverse().find((item) => item.branch_id === branch?.branch_id)?.dependency_assessments.filter((item) => item.verdict !== "supported") ?? [] : [];
  const factSummary = recovery.cause === "handoff_review"
    ? "下游核对提出了冲突或依据不足，该综合结论没有进入成果。它是模型判断，尚未经人工裁定；已有成果保持原样。"
    : recovery.cause === "analysis_output"
    ? "Agent 已读取候选文件并调用分析模型，但返回内容没有通过结构校验，因此没有形成可核对结论。"
    : recovery.cause === "source_location"
      ? "Agent 已形成候选内容，但服务端无法把候选原文唯一定位到文件中的具体位置。"
      : "Agent 尚未为这个分支形成通过服务端校验的逐字引用。";
  return {
    reviewKey: `gap:${round.round_number}:${gap.gap_id}:${index}`,
    kind: "gap",
    eyebrow: "Agent 执行缺口",
    title: `Agent 尚未完成：${recovery.branchTitle}`,
    detail: assessments.length ? assessments.map((item) => item.explanation).join("；") : gap.detail,
    factSummary,
    impact: `只影响“${recovery.branchTitle}”分支。它不表示源文件有错，也不会撤销其他已完成分支或已有成果。`,
    review: null,
    status: recovery.mode === "new_run" ? "旧 Run 已结束" : "可恢复",
    roundNumber: round.round_number,
    branchTitle: recovery.branchTitle,
    fileRefs: uniqueFileRefs([...gap.candidate_file_refs, ...recovery.attemptedFileRefs]),
    anchors: assessments.flatMap((item) => item.evidence_anchors),
    findingId: null,
    affectedBranchIds: gap.branch_id ? [gap.branch_id] : [],
    resolution: null,
    decisionRecord: null,
    decisionRequest: null,
    serverFact: recovery.analysisCalled
      ? `分析模型已经调用，服务端${recovery.analysisOutputUsed ? "采用了可核对部分" : "未采用未通过校验的返回内容"}；候选文件和分支状态均已保留。`
      : "服务端尚未采用任何分析结果；候选文件和分支状态均已保留。",
    boundary: assessments.length ? "这是下游模型的核对意见，不是业务裁定。重新分析不等于批准前序结论；原成果与冲突回执继续保留。" : "这是一条 Agent 执行缺口，不是文件修改请求。没有服务端 Evidence Anchor 时系统不会伪造行号，也不要求你在表格里猜答案。",
    gapRecovery: recovery,
  };
}

function branchReviewRequest(branch: LoopBranch, gaps: EvidenceGap[], round: LoopRound, run: HarnessRun): EvidenceReviewRequest {
  const gap = gaps.find((candidate) => candidate.branch_id === branch.branch_id);
  const fallbackGap: EvidenceGap = gap ?? {
    gap_id: `gap-${branch.branch_id.slice(-12)}`,
    branch_id: branch.branch_id,
    label: `“${branch.title}”尚未形成可核对证据`,
    detail: branch.objective,
    candidate_file_refs: branch.missing_file_refs,
  };
  return gapReviewRequest(fallbackGap, gap ? gaps.indexOf(gap) : 0, round, branch, run);
}

function proposalReviewRequest(proposal: string, index: number, result: HarnessResult, roundNumber: number | null): EvidenceReviewRequest {
  return {
    reviewKey: `proposal:${roundNumber ?? "final"}:${index}:${proposal}`,
    kind: "proposal",
    eyebrow: "Agent 下一步建议",
    title: `建议 ${index + 1}`,
    detail: proposal,
    factSummary: null,
    impact: null,
    review: null,
    status: "尚未逐项验证",
    roundNumber,
    branchTitle: null,
    fileRefs: uniqueFileRefs(result.findings.flatMap((finding) => finding.file_refs)),
    anchors: [],
    findingId: null,
    affectedBranchIds: [],
    resolution: null,
    decisionRecord: null,
    decisionRequest: null,
    serverFact: "这是模型在本轮分析后提出的可选扩展，不是原任务的未完成清单。确认后在同一任务内继续处理，原成果保留。",
    boundary: "模型没有提供这条建议的独立理由或直接引用。下方仅为本轮参考资料；来源未写的内容不等于原任务未完成。",
    gapRecovery: null,
  };
}

async function fetchWithTimeout(input: RequestInfo | URL, init: RequestInit = {}, timeoutMs = 8_000) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try { return await fetch(input, { ...init, signal: controller.signal }); }
  finally { window.clearTimeout(timer); }
}

function normalizeFile(value: unknown): HarnessFile | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const kind = asText(raw.preview_kind);
  const fileRef = asText(raw.file_ref);
  if (!fileRef || !["table", "document", "pdf", "text", "unavailable"].includes(kind)) return null;
  return {
    file_ref: fileRef,
    folder_id: asText(raw.folder_id),
    display_label: asText(raw.display_label, "公开办公文件"),
    display_group: asText(raw.display_group, "办公资料"),
    display_path: asText(raw.display_path, "办公资料/文件"),
    display_summary: asText(raw.display_summary, "公开办公文件"),
    extension: asText(raw.extension, "FILE"),
    mime: asText(raw.mime, "application/octet-stream"),
    size: asNumber(raw.size),
    preview_kind: kind as PreviewKind,
    preview_available: raw.preview_available === true,
  };
}

function normalizeWorkspace(value: unknown): HarnessWorkspace | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  if (raw.workspace_id !== "forte-public-office" || !Array.isArray(raw.folders)) return null;
  const folders = raw.folders.flatMap((item): HarnessFolder[] => {
    if (!item || typeof item !== "object") return [];
    const folder = item as Record<string, unknown>;
    const files = Array.isArray(folder.files)
      ? folder.files.map(normalizeFile).filter((file): file is HarnessFile => file !== null)
      : [];
    const availability = folder.availability === "task_only_requires_external_system"
      ? "task_only_requires_external_system"
      : "local_input_bundle";
    return [{
      folder_id: asText(folder.folder_id),
      display_label: asText(folder.display_label, "办公资料"),
      display_summary: asText(folder.display_summary, "公开办公输入资料"),
      availability,
      external_dependency_label: asText(folder.external_dependency_label) || null,
      file_count: asNumber(folder.file_count, files.length),
      total_bytes: asNumber(folder.total_bytes),
      files,
    }];
  });
  const policy = raw.status_read_policy && typeof raw.status_read_policy === "object"
    ? raw.status_read_policy as Record<string, unknown> : null;
  const countsValid = typeof raw.file_count === "number" && Number.isSafeInteger(raw.file_count) && raw.file_count >= 0
    && typeof raw.previewable_file_count === "number" && Number.isSafeInteger(raw.previewable_file_count)
    && raw.previewable_file_count >= 0 && raw.previewable_file_count <= raw.file_count;
  return {
    quietStatus: policy?.risk_level === "L0" && policy.autonomy_level === "AL5" && countsValid
      ? { files: raw.file_count as number, previewable: raw.previewable_file_count as number } : undefined,
    workspace_id: "forte-public-office",
    title: asText(raw.title, "FORTE 公开办公资料库"),
    dataset_label: asText(raw.dataset_label, "FORTE 公开办公基准数据"),
    dataset_version: asText(raw.dataset_version, "固定公开版本"),
    source_label: asText(raw.source_label, "AGI-Eval-Official/FORTE"),
    license: asText(raw.license, "Apache-2.0"),
    data_boundary: asText(raw.data_boundary, "只读访问公开输入文件"),
    file_count: asNumber(raw.file_count),
    folder_count: asNumber(raw.folder_count, folders.length),
    previewable_file_count: asNumber(raw.previewable_file_count),
    folders,
  };
}

function normalizePreview(value: unknown): HarnessPreview | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const kind = asText(raw.kind);
  if (!asText(raw.file_ref) || !["table", "document", "pdf", "text", "unavailable"].includes(kind)) return null;
  // Filtering a malformed cell would slide its neighbours into the wrong columns.
  if (kind === "table" && (!Array.isArray(raw.columns) || !raw.columns.every(c => typeof c === "string")
    || !Array.isArray(raw.rows) || !raw.rows.every(r => r && Number.isSafeInteger(r.row_number)
      && r.row_number >= 1 && Array.isArray(r.values) && r.values.every((v: unknown) => typeof v === "string")))) return null;
  const rows = Array.isArray(raw.rows) ? raw.rows.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const row = item as Record<string, unknown>;
    return typeof row.row_number === "number" && Array.isArray(row.values)
      ? [{ row_number: row.row_number, values: asStrings(row.values) }]
      : [];
  }) : [];
  if (kind === "table" && new Set(rows.map(r => r.row_number)).size !== rows.length) return null;
  const securityRaw = raw.security && typeof raw.security === "object"
    ? raw.security as Record<string, unknown>
    : {};
  return {
    workspace_id: asText(raw.workspace_id),
    file_ref: asText(raw.file_ref),
    folder_id: asText(raw.folder_id),
    display_label: asText(raw.display_label),
    display_group: asText(raw.display_group),
    display_path: asText(raw.display_path),
    display_summary: asText(raw.display_summary),
    mime: asText(raw.mime),
    size: asNumber(raw.size),
    kind: kind as PreviewKind,
    sheet_name: asText(raw.sheet_name) || null,
    columns: asStrings(raw.columns),
    rows,
    total_rows: typeof raw.total_rows === "number" ? raw.total_rows : null,
    text: typeof raw.text === "string" ? raw.text : null,
    page_count: typeof raw.page_count === "number" ? raw.page_count : null,
    truncated: raw.truncated === true,
    security: {
      integrity_verified: securityRaw.integrity_verified === true,
      read_only: securityRaw.read_only === true,
      active_content_executed: securityRaw.active_content_executed === true,
      external_resources_loaded: securityRaw.external_resources_loaded === true,
      notes: asStrings(securityRaw.notes),
    },
  };
}

function normalizeReceipt(value: unknown): ModelReceipt | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  return {
    called: raw.called === true,
    model: asText(raw.model),
    elapsed_ms: asNumber(raw.elapsed_ms),
    output_used: raw.output_used === true,
  };
}

function normalizeNarrativeConflict(value: unknown): NarrativeConflict | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const conflictId = asText(raw.conflict_id);
  const kind = asText(raw.kind);
  const severity = asText(raw.severity);
  const narrativeExcerpt = asText(raw.narrative_excerpt);
  if (
    !conflictId
    || !["incomplete_coverage", "outcome_count_mismatch", "priority_mismatch", "unsupported_solution_claim", "redundant_completed_work", "outcome_revision_mismatch"].includes(kind)
    || !["warning", "error"].includes(severity)
    || !narrativeExcerpt
  ) return null;
  return {
    conflict_id: conflictId,
    kind: kind as NarrativeConflict["kind"],
    narrative_path: asText(raw.narrative_path),
    narrative_excerpt: narrativeExcerpt,
    outcome_path: asText(raw.outcome_path),
    expected: asText(raw.expected),
    observed: asText(raw.observed),
    severity: severity as NarrativeConflict["severity"],
  };
}

function normalizeNarrativeReconciliation(value: unknown): NarrativeReconciliation | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const reconciliationId = asText(raw.reconciliation_id);
  const status = asText(raw.status);
  const authority = asText(raw.authority);
  const disposition = asText(raw.model_disposition);
  if (
    !reconciliationId
    || !["consistent", "partial", "contradictory", "stale", "not_applicable"].includes(status)
    || !["deterministic_outcome", "model_only"].includes(authority)
    || !["adopted", "supplemental", "rejected"].includes(disposition)
  ) return null;
  return {
    reconciliation_id: reconciliationId,
    round_number: asNumber(raw.round_number, 1),
    status: status as NarrativeReconciliation["status"],
    authority: authority as NarrativeReconciliation["authority"],
    model_disposition: disposition as NarrativeReconciliation["model_disposition"],
    outcome_revision: asText(raw.outcome_revision) || null,
    effect_receipt_id: asText(raw.effect_receipt_id) || null,
    model_returned: raw.model_returned === true,
    comparable_claim_count: asNumber(raw.comparable_claim_count),
    conflicts: Array.isArray(raw.conflicts)
      ? raw.conflicts.map(normalizeNarrativeConflict).filter((item): item is NarrativeConflict => item !== null)
      : [],
    message: asText(raw.message),
    checked_at: asText(raw.checked_at),
    external_action: "none",
  };
}

function normalizeEvidenceAnchor(value: unknown): EvidenceAnchor | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const fileRef = asText(raw.file_ref);
  const role = asText(raw.role);
  const locatorKind = asText(raw.locator_kind);
  const start = asNumber(raw.start);
  const end = asNumber(raw.end);
  const label = asText(raw.label);
  const excerpt = asText(raw.excerpt);
  if (
    !fileRef
    || !["expected", "observed", "support", "contradiction", "context"].includes(role)
    || !["text_lines", "table_rows"].includes(locatorKind)
    || start < 1
    || end < start
    || !label
    || !excerpt
  ) return null;
  return {
    file_ref: fileRef,
    role: role as EvidenceRole,
    label,
    locator_kind: locatorKind as EvidenceAnchor["locator_kind"],
    start,
    end,
    excerpt,
  };
}

function normalizeEvidenceCandidate(value: unknown): EvidenceCandidate | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const candidateId = asText(raw.candidate_id);
  const fileRef = asText(raw.file_ref);
  const locatorKind = asText(raw.locator_kind);
  const start = asNumber(raw.start);
  const end = asNumber(raw.end);
  const excerpt = asText(raw.excerpt);
  if (!candidateId || !fileRef || !["text_lines", "table_rows"].includes(locatorKind) || start < 1 || end < start || !excerpt) return null;
  return {
    candidate_id: candidateId,
    file_ref: fileRef,
    locator_kind: locatorKind as EvidenceCandidate["locator_kind"],
    start,
    end,
    excerpt,
    source_revision: asText(raw.source_revision || raw.sourceRevision) || null,
    context_before: asText(raw.context_before) || null,
    context_after: asText(raw.context_after) || null,
  };
}

function normalizeEvidenceResolution(value: unknown): EvidenceResolution | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  const role = asText(raw.role);
  const resolutionId = asText(raw.resolution_id);
  const findingId = asText(raw.finding_id);
  const fileRef = asText(raw.file_ref);
  if (!resolutionId || !findingId || !fileRef || !["exact", "ambiguous", "unavailable", "stale", "rejected"].includes(status) || !["expected", "observed", "support", "contradiction", "context"].includes(role)) return null;
  return {
    resolution_id: resolutionId,
    finding_id: findingId,
    finding_title: asText(raw.finding_title, "待核对发现"),
    fact_summary: asText(raw.fact_summary) || null,
    impact: asText(raw.impact) || null,
    branch_id: asText(raw.branch_id) || null,
    file_ref: fileRef,
    role: role as EvidenceRole,
    label: asText(raw.label, "候选原文"),
    query_excerpt: asText(raw.query_excerpt),
    status: status as EvidenceResolution["status"],
    reason: asText(raw.reason, "证据位置需要人工核对。"),
    candidates: Array.isArray(raw.candidates)
      ? raw.candidates.map(normalizeEvidenceCandidate).filter((item): item is EvidenceCandidate => item !== null)
      : [],
    selected_candidate_id: asText(raw.selected_candidate_id) || null,
    source_revision: asText(raw.source_revision || raw.sourceRevision) || null,
    decision_request: normalizeDecisionRequest(raw.decision_request) ?? (Array.isArray(raw.decision_requests) ? raw.decision_requests.map(normalizeDecisionRequest).find((item): item is DecisionRequest => item !== null) ?? null : null),
    decision_status: normalizeDecisionState(raw.decision_status || raw.decisionState),
  };
}

function resolutionReviewRequest(
  resolution: EvidenceResolution,
  roundNumber: number,
  branchTitle: string | null,
  decisions: DecisionRecord[],
  decisionRequests: DecisionRequest[] = [],
): EvidenceReviewRequest {
  const anchors = resolution.candidates.map((candidate): EvidenceAnchor => ({
    file_ref: candidate.file_ref,
    role: resolution.role,
    label: resolution.label,
    locator_kind: candidate.locator_kind,
    start: candidate.start,
    end: candidate.end,
    excerpt: candidate.excerpt,
  }));
  return {
    reviewKey: `resolution:${roundNumber}:${resolution.resolution_id}`,
    kind: "resolution",
    eyebrow: "证据定位待确认",
    title: resolution.finding_title,
    detail: resolution.reason,
    factSummary: resolution.fact_summary,
    impact: resolution.impact,
    review: null,
    status: resolution.status === "ambiguous" ? "需要选择原文位置" : "没有找到原文位置",
    roundNumber,
    branchTitle,
    fileRefs: uniqueFileRefs([resolution.file_ref, ...resolution.candidates.map((candidate) => candidate.file_ref)]),
    anchors,
    findingId: resolution.finding_id,
    affectedBranchIds: resolution.branch_id ? [resolution.branch_id] : [],
    resolution,
    decisionRecord: [...decisions].reverse().find((item) => item.resolution_id === resolution.resolution_id) ?? null,
    decisionRequest: decisionRequests.find((item) => item.resolution_id === resolution.resolution_id) ?? resolution.decision_request ?? decisionRequests.find((item) => item.resolution_id === null && item.finding_id === resolution.finding_id) ?? null,
    serverFact: resolution.status === "ambiguous"
      ? `服务端找到 ${resolution.candidates.length} 个真实位置，但不能替用户判断哪一个支撑当前结论。`
      : "服务端没有在本轮安全预览中找到该候选片段，受影响分支已暂停，其他结果保持不变。",
    boundary: "选择候选只确认原文位置，不等于批准结论；确认后只继续受影响部分，其他成果不变。",
    gapRecovery: null,
  };
}

function normalizeFindingReview(value: unknown): FindingReview | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const options = Array.isArray(raw.options) ? raw.options.flatMap((item): FindingDecisionOption[] => {
    if (!item || typeof item !== "object") return [];
    const option = item as Record<string, unknown>;
    const optionId = asText(option.option_id);
    const label = asText(option.label);
    const meaning = asText(option.meaning);
    const agentNextStep = asText(option.agent_next_step);
    const nextInstruction = asText(option.next_instruction);
    if (!["A", "B", "C"].includes(optionId) || !label || !meaning || !agentNextStep || !nextInstruction) return [];
    return [{
      option_id: optionId as FindingDecisionOption["option_id"],
      label,
      meaning,
      agent_next_step: agentNextStep,
      next_instruction: nextInstruction,
      affected_branch_ids: asStrings(option.affected_branch_ids),
      required_file_refs: asStrings(option.required_file_refs),
      estimated_additional_rounds: asNumber(option.estimated_additional_rounds, 1),
      external_action: "none",
    }];
  }) : [];
  const question = asText(raw.question);
  const whyHuman = asText(raw.why_human);
  const recommendationReason = asText(raw.recommendation_reason);
  const afterConfirmation = asText(raw.after_confirmation);
  if (!question || !whyHuman || !recommendationReason || !afterConfirmation) return null;
  const recommended = asText(raw.recommended_option_id);
  return {
    requires_human_decision: raw.requires_human_decision === true,
    question,
    why_human: whyHuman,
    options,
    recommended_option_id: ["A", "B", "C"].includes(recommended)
      ? recommended as FindingDecisionOption["option_id"]
      : null,
    recommendation_reason: recommendationReason,
    after_confirmation: afterConfirmation,
  };
}

function normalizeResult(value: unknown): HarnessResult | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const findings = Array.isArray(raw.findings) ? raw.findings.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const finding = item as Record<string, unknown>;
    const title = asText(finding.title); const detail = asText(finding.detail);
    const fileRefs = asStrings(finding.file_refs);
    const anchors = Array.isArray(finding.evidence_anchors)
      ? finding.evidence_anchors.map(normalizeEvidenceAnchor).filter((anchor): anchor is EvidenceAnchor => anchor !== null)
      : [];
    return title && detail && fileRefs.length ? [{
      finding_id: asText(finding.finding_id) || null,
      affected_branch_ids: asStrings(finding.affected_branch_ids),
      title,
      detail,
      fact_summary: asText(finding.fact_summary) || null,
      impact: asText(finding.impact) || null,
      file_refs: fileRefs,
      evidence_anchors: anchors,
      evidence_resolutions: Array.isArray(finding.evidence_resolutions)
        ? finding.evidence_resolutions.map(normalizeEvidenceResolution).filter((item): item is EvidenceResolution => item !== null)
        : [],
      decision_request: normalizeDecisionRequest(finding.decision_request) ?? (Array.isArray(finding.decision_requests) ? finding.decision_requests.map(normalizeDecisionRequest).find((item): item is DecisionRequest => item !== null) ?? null : null),
      review: normalizeFindingReview(finding.review),
    }] : [];
  }) : [];
  const summary = asText(raw.summary);
  return summary && findings.length
    ? { summary, findings, follow_ups: asStrings(raw.follow_ups), review_required: raw.review_required === true }
    : null;
}

function normalizePlan(value: unknown) {
  const raw = value && typeof value === "object" ? value as Record<string, unknown> : null;
  const units = Array.isArray(raw?.units) ? raw.units.flatMap((item): HarnessPlanNode[] => {
    if (!item || typeof item !== "object") return [];
    const unit = item as Record<string, unknown>;
    const nodeId = asText(unit.unit_id);
    if (!nodeId) return [];
    const sideEffect = asText(unit.side_effect);
    return [{
      node_id: nodeId,
      label: asText(unit.title, "工作单元"),
      description: asText(unit.objective),
      depends_on: asStrings(unit.depends_on),
      source_refs: asStrings(unit.input_file_refs),
      tool: asText(unit.tool),
      needs_human: unit.requires_human_gate === true,
      side_effect: ["run_workspace_write", "external_action"].includes(sideEffect)
        ? sideEffect as HarnessPlanNode["side_effect"]
        : "none",
    }];
  }) : [];
  const uncoveredRequirements = Array.isArray(raw?.uncovered_requirements)
    ? raw.uncovered_requirements.flatMap((item): UncoveredRequirement[] => {
        if (!item || typeof item !== "object") return [];
        const requirement = item as Record<string, unknown>;
        const title = asText(requirement.title);
        const objective = asText(requirement.objective);
        const reason = asText(requirement.reason);
        return title && objective && reason ? [{ title, objective, reason }] : [];
      })
    : [];
  const deferredRequirements = Array.isArray(raw?.deferred_requirements)
    ? raw.deferred_requirements.flatMap((item): DeferredRequirement[] => {
        if (!item || typeof item !== "object") return [];
        const requirement = item as Record<string, unknown>;
        const title = asText(requirement.title);
        const objective = asText(requirement.objective);
        const reason = asText(requirement.reason);
        return title && objective && reason ? [{
          title,
          objective,
          reason,
          candidate_file_refs: asStrings(requirement.candidate_file_refs),
        }] : [];
      })
    : [];
  return {
    units,
    summary: raw ? asText(raw.summary) || null : null,
    selectionReason: raw ? asText(raw.selection_reason) || null : null,
    selectedSkills: raw ? asStrings(raw.skill_ids) : [],
    uncoveredRequirements,
    deferredRequirements,
  };
}

function normalizeGap(value: unknown): EvidenceGap | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const gapId = asText(raw.gap_id);
  const label = asText(raw.label);
  const detail = asText(raw.detail);
  return gapId && label && detail
    ? { gap_id: gapId, branch_id: asText(raw.branch_id) || null, label, detail, candidate_file_refs: asStrings(raw.candidate_file_refs) }
    : null;
}

function normalizeBranch(value: unknown): LoopBranch | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const branchId = asText(raw.branch_id);
  const status = asText(raw.status);
  if (!branchId || !["running", "pending", "blocked", "completed", "waiting_input", "stopped", "failed", "rejected"].includes(status)) return null;
  return {
    branch_id: branchId,
    unit_id: asText(raw.unit_id),
    round_number: asNumber(raw.round_number, 1),
    parent_branch_id: asText(raw.parent_branch_id) || null,
    title: asText(raw.title, "任务分支"),
    objective: asText(raw.objective),
    depends_on: asStrings(raw.depends_on),
    input_file_refs: asStrings(raw.input_file_refs),
    verified_file_refs: asStrings(raw.verified_file_refs),
    missing_file_refs: asStrings(raw.missing_file_refs),
    status: status as LoopBranch["status"],
    requires_human_gate: raw.requires_human_gate === true,
    created_at: asText(raw.created_at),
    updated_at: asText(raw.updated_at),
  };
}

function normalizeLoopRound(value: unknown): LoopRound | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const roundNumber = asNumber(raw.round_number);
  const phase = asText(raw.phase);
  const status = asText(raw.status);
  if (!roundNumber || !["observe", "plan", "act", "verify", "evidence_gate", "commit"].includes(phase)) return null;
  const plan = normalizePlan(raw.plan);
  const nextRaw = raw.next_step && typeof raw.next_step === "object" ? raw.next_step as Record<string, unknown> : null;
  const decision = asText(nextRaw?.decision, "pending") as LoopNextStep["decision"];
  const nextStep: LoopNextStep | null = nextRaw ? {
    decision,
    reason: asText(nextRaw.reason),
    next_question: asText(nextRaw.next_question) || null,
    candidate_file_refs: asStrings(nextRaw.candidate_file_refs),
    candidate_branch_ids: asStrings(nextRaw.candidate_branch_ids),
    ready_branch_ids: asStrings(nextRaw.ready_branch_ids),
    recovery_kind: ["source_location", "analysis_output"].includes(asText(nextRaw.recovery_kind))
      ? asText(nextRaw.recovery_kind) as LoopNextStep["recovery_kind"]
      : null,
    evidence_resolutions: Array.isArray(nextRaw.evidence_resolutions)
      ? nextRaw.evidence_resolutions.map(normalizeEvidenceResolution).filter((item): item is EvidenceResolution => item !== null)
      : [],
    decision_requests: Array.isArray(nextRaw.decision_requests)
      ? nextRaw.decision_requests.map(normalizeDecisionRequest).filter((item): item is DecisionRequest => item !== null)
      : [],
  } : null;
  return {
    round_number: roundNumber,
    status: ["completed", "stopped", "failed"].includes(status) ? status as LoopRound["status"] : "running",
    phase: phase as LoopPhase,
    question: asText(raw.question, "核对本轮允许资料"),
    steer_instruction: asText(raw.steer_instruction) || null,
    input_file_refs: asStrings(raw.input_file_refs),
    branch_ids: asStrings(raw.branch_ids),
    model_input_coverage: Array.isArray(raw.model_input_coverage)
      ? raw.model_input_coverage.filter((item): item is InputCoverage => Boolean(
        item && typeof item === "object" && typeof item.file_ref === "string"
        && ["characters", "rows", "metadata"].includes(item.unit)
        && Number.isInteger(item.provided_count) && item.provided_count >= 0
        && (item.total_count === null || (Number.isInteger(item.total_count) && item.total_count >= item.provided_count))
        && typeof item.bounded === "boolean"
      )) : [],
    plan: plan.units,
    plan_summary: plan.summary,
    selection_reason: plan.selectionReason,
    uncovered_requirements: plan.uncoveredRequirements,
    deferred_requirements: plan.deferredRequirements,
    model_receipt: normalizeReceipt(raw.model_receipt),
    result: normalizeResult(raw.result),
    analysis_receipt: normalizeReceipt(raw.analysis_receipt),
    narrative_reconciliation: normalizeNarrativeReconciliation(raw.narrative_reconciliation),
    verified_file_refs: asStrings(raw.verified_file_refs),
    evidence_gaps: Array.isArray(raw.evidence_gaps)
      ? raw.evidence_gaps.map(normalizeGap).filter((item): item is EvidenceGap => item !== null)
      : [],
    next_step: nextStep,
  };
}

function activityItem(event: HarnessServerEvent): HarnessActivityItem {
  const labels: Record<string, string> = {
    office_action_prepared: "已判断本次处理方式",
    office_action_confirm: "确认与测试结果已记录",
    office_action_revise: "内容已更新，重新核对",
    office_action_defer: "已保留待处理事项",
    office_action_cancel: "本次事项已取消",
    office_action_undo: "文本副本已恢复",
    office_action_edit_draft: "内部草稿修改已保存",
    office_action_accept_draft: "草稿已核对并采用",
    office_action_record_decision: "人工判断已记录，原材料未修改",
    workspace_index: "已建立整个资料库索引",
    checkpoint_recovered: "已从服务端检查点恢复",
    planning_started: "规划模型开始组织任务",
    planning_completed: "规划模型返回工作计划",
    plan_validation_rejected: "候选计划未通过，正在受控重试",
    plan_validation: "服务端校验工作计划",
    ready_to_execute: "工作计划已准备",
    analysis_started: "分析模型开始读取内容",
    analysis_completed: "分析调用已结束",
    analysis_no_response: "分析服务没有返回可用响应",
    analysis_structure_rejected: "分析格式未通过，正在受控重试",
    analysis_numeric_rejected: "数字与批准来源不一致，未采用",
    analysis_validation_rejected: "原文位置未通过，正在受控重试",
    analysis_scope_filtered: "已过滤任务范围外的候选发现",
    decision_gate_suppressed: "已取消没有矛盾证据的人工阻塞",
    analysis_partial_adopted: "仅采用可定位的发现",
    analysis_partial_candidate: "模型候选说明仍待事实对账",
    analysis_recovery_required: "需要缩小范围后继续",
    narrative_reconciliation_completed: "模型说明已与服务端事实对账",
    narrative_reconciliation_rejected: "模型说明与服务端事实冲突，未采用",
    evidence_disambiguation_required: "需要你选择原文位置",
    partial_artifact_saved: "已保留可核对成果",
    decision_requested: "需要人工决定处理口径",
    decision_recorded: "人工决定已写入回执",
    branch_resumed_from_checkpoint: "仅恢复受影响分支",
    deterministic_office_tool_started: "确定性办公工具开始处理",
    run_workspace_artifact_written: "真实成果文件已生成",
    deterministic_verification_completed: "成果已通过确定性检查",
    scenario_effect_failed: "隔离成果构建或验证未完成",
    scenario_effect_bounded: "场景效果在能力边界停止",
    result_validation: "服务端核对引用与原文位置",
    round_started: "新一轮开始",
    evidence_gate: "证据门决定下一步",
    control_pause_recorded: "暂停请求已记录",
    control_paused: "已在安全点暂停",
    control_resume_recorded: "已恢复继续运行",
    control_steer_recorded: "方向指令已记录",
    control_steer_applied: "方向指令已应用",
    control_stop_recorded: "停止请求已记录",
    loop_committed: "只读任务简报已提交",
    artifact_version_restored: "已恢复历史成果版本",
    loop_budget_stopped: "已在预算边界停止",
    loop_stopped: "已按你的要求停止",
    harness_failed: "本轮已安全停止",
  };
  const tone = event.event_name === "harness_failed" || event.event_name === "plan_validation_rejected" || event.event_name === "analysis_no_response" || event.event_name === "analysis_structure_rejected" || event.event_name === "analysis_numeric_rejected" || event.event_name === "analysis_validation_rejected" || event.event_name === "analysis_recovery_required" || event.event_name === "evidence_disambiguation_required" || event.event_name === "scenario_effect_failed" || event.event_name === "scenario_effect_bounded" || event.event_name === "narrative_reconciliation_rejected" || event.event_name.includes("stopped") ? "warning"
    : ["analysis_scope_filtered", "decision_gate_suppressed"].includes(event.event_name) ? "success"
      : event.event_name.includes("planning") || event.event_name.includes("analysis") ? "model"
      : event.event_name.includes("validation") || TERMINAL_EVENTS.has(event.event_name) ? "success" : "neutral";
  return {
    sequence: event.sequence,
    eventName: event.event_name,
    label: labels[event.event_name] ?? "服务端状态已更新",
    detail: event.message ?? "本轮状态来自服务端回执。",
    occurred_at: event.occurred_at,
    tone,
  };
}

function normalizeArtifactVersion(value: unknown): ArtifactVersion | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  const artifactId = asText(raw.artifact_id);
  if (!artifactId || !["draft", "verified", "committed"].includes(status)) return null;
  const findings = Array.isArray(raw.findings) ? raw.findings.flatMap((item): HarnessFinding[] => {
    if (!item || typeof item !== "object") return [];
    const finding = item as Record<string, unknown>;
    const title = asText(finding.title); const detail = asText(finding.detail); const refs = asStrings(finding.file_refs);
    const anchors = Array.isArray(finding.evidence_anchors)
      ? finding.evidence_anchors.map(normalizeEvidenceAnchor).filter((anchor): anchor is EvidenceAnchor => anchor !== null)
      : [];
    return title && detail && refs.length ? [{
      finding_id: asText(finding.finding_id) || null,
      affected_branch_ids: asStrings(finding.affected_branch_ids),
      title,
      detail,
      fact_summary: asText(finding.fact_summary) || null,
      impact: asText(finding.impact) || null,
      file_refs: refs,
      evidence_anchors: anchors,
      evidence_resolutions: Array.isArray(finding.evidence_resolutions)
        ? finding.evidence_resolutions.map(normalizeEvidenceResolution).filter((item): item is EvidenceResolution => item !== null)
        : [],
      decision_request: normalizeDecisionRequest(finding.decision_request) ?? (Array.isArray(finding.decision_requests) ? finding.decision_requests.map(normalizeDecisionRequest).find((item): item is DecisionRequest => item !== null) ?? null : null),
      review: normalizeFindingReview(finding.review),
    }] : [];
  }) : [];
  return {
    artifact_id: artifactId,
    version: asNumber(raw.version, 1),
    title: asText(raw.title, "任务证据简报"),
    kind: "evidence_brief",
    status: status as ArtifactVersion["status"],
    round_number: asNumber(raw.round_number, asNumber(raw.version, 1)),
    summary: asText(raw.summary),
    findings,
    follow_ups: asStrings(raw.follow_ups),
    evidence_gaps: Array.isArray(raw.evidence_gaps)
      ? raw.evidence_gaps.map(normalizeGap).filter((item): item is EvidenceGap => item !== null)
      : [],
    source_file_refs: asStrings(raw.source_file_refs),
    finding_count: asNumber(raw.finding_count),
    parent_version: typeof raw.parent_version === "number" ? raw.parent_version : null,
    created_at: asText(raw.created_at),
    review_required: true,
    external_action: "none",
  };
}

function normalizeArtifactCheck(value: unknown): ArtifactCheck | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const checkId = asText(raw.check_id);
  const label = asText(raw.label);
  const detail = asText(raw.detail);
  if (!checkId || !label || !detail || typeof raw.passed !== "boolean") return null;
  return { check_id: checkId, label, passed: raw.passed, detail };
}

function normalizeArtifactTestSuite(value: unknown): ArtifactTestSuite | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const suiteId = asText(raw.suite_id);
  const label = asText(raw.label);
  const testFiles = asStrings(raw.test_files);
  const testIds = asStrings(raw.test_ids);
  const testCount = asNumber(raw.test_count);
  if (!suiteId || !label || testFiles.length === 0 || testIds.length === 0 || testCount !== testIds.length) return null;
  return { suite_id: suiteId, label, test_files: testFiles, test_count: testCount, test_ids: testIds };
}

function normalizeBusinessGate(value: unknown): BusinessGate | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const gateId = asText(raw.gate_id);
  const operator = asText(raw.operator);
  const unit = asText(raw.unit);
  const denominator = asNumber(raw.denominator);
  if (!gateId || typeof raw.passed !== "boolean" || ![">=", "==", "<="].includes(operator) || !["percent", "count"].includes(unit) || denominator <= 0) return null;
  return {
    gate_id: gateId,
    label: asText(raw.label),
    passed: raw.passed,
    numerator: asNumber(raw.numerator),
    denominator,
    operator: operator as BusinessGate["operator"],
    threshold: asNumber(raw.threshold),
    actual: asNumber(raw.actual),
    unit: unit as BusinessGate["unit"],
    formula: asText(raw.formula),
    source_rule: asText(raw.source_rule),
    result: asText(raw.result),
  };
}

function normalizeBusinessMetric(value: unknown): BusinessMetric | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const metricId = asText(raw.metric_id);
  const unit = asText(raw.unit);
  const denominator = asNumber(raw.denominator);
  if (!metricId || !["percent", "count"].includes(unit) || denominator <= 0) return null;
  return {
    metric_id: metricId,
    label: asText(raw.label),
    numerator: asNumber(raw.numerator),
    denominator,
    value: asNumber(raw.value),
    unit: unit as BusinessMetric["unit"],
    formula: asText(raw.formula),
    source_note: asText(raw.source_note),
  };
}

function normalizeBusinessRecord(value: unknown): BusinessRecord | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const recordId = asText(raw.record_id);
  const risk = asText(raw.final_risk_level);
  const baseRisk = asText(raw.base_risk_level);
  const compatibilityRisk = asText(raw.compatibility_risk_level);
  if (!recordId || !["none", "minor", "major", "severe"].includes(risk) || !["none", "minor", "major", "severe"].includes(baseRisk) || !["none", "minor", "severe"].includes(compatibilityRisk)) return null;
  return {
    record_id: recordId,
    title: asText(raw.title),
    module: asText(raw.module),
    priority: asText(raw.priority),
    owner: asText(raw.owner),
    configuration_status: asText(raw.configuration_status),
    test_status: asText(raw.test_status),
    test_reason: asText(raw.test_reason),
    total_cases: asNumber(raw.total_cases),
    passed_cases: asNumber(raw.passed_cases),
    compatibility_issue_count: asNumber(raw.compatibility_issue_count),
    compatibility_issue_environments: asStrings(raw.compatibility_issue_environments),
    rules_hit: asStrings(raw.rules_hit),
    base_risk_level: baseRisk as BusinessRecord["base_risk_level"],
    compatibility_risk_level: compatibilityRisk as BusinessRecord["compatibility_risk_level"],
    final_risk_level: risk as BusinessRecord["final_risk_level"],
    affected_gate_ids: asStrings(raw.affected_gate_ids),
    source_locations: asStrings(raw.source_locations),
    remediation_action: asText(raw.remediation_action),
    exit_condition: asText(raw.exit_condition),
  };
}

function normalizeLegalRuleAssessment(value: unknown): LegalRuleAssessment | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const assessmentId = asText(raw.assessment_id);
  const ruleId = asText(raw.rule_id);
  const ruleLevel = asText(raw.rule_level);
  const status = asText(raw.status);
  if (
    !assessmentId
    || !/^[RML][0-9]{2}$/.test(ruleId)
    || !["high", "medium", "low"].includes(ruleLevel)
    || !["triggered", "not_triggered", "unverifiable"].includes(status)
  ) return null;
  return {
    assessment_id: assessmentId,
    rule_id: ruleId,
    rule_name: asText(raw.rule_name),
    rule_level: ruleLevel as LegalRuleAssessment["rule_level"],
    status: status as LegalRuleAssessment["status"],
    source_locator: asText(raw.source_locator),
    excerpt: asText(raw.excerpt),
    fact: asText(raw.fact),
    judgment: asText(raw.judgment),
    reason: asText(raw.reason),
    owner: asText(raw.owner),
    remediation_action: asText(raw.remediation_action),
    exit_condition: asText(raw.exit_condition),
  };
}

function normalizeLegalDocumentReview(value: unknown): LegalDocumentReview | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const documentId = asText(raw.document_id);
  const highestLevel = asText(raw.highest_triggered_level);
  const signingStatus = asText(raw.signing_evidence_status);
  const assessments = Array.isArray(raw.assessments)
    ? raw.assessments.map(normalizeLegalRuleAssessment).filter((item): item is LegalRuleAssessment => item !== null)
    : [];
  if (
    !/^DOC-[0-9]{2}$/.test(documentId)
    || !["none", "low", "medium", "high"].includes(highestLevel)
    || !["present", "absent", "unverifiable"].includes(signingStatus)
    || assessments.length !== 21
  ) return null;
  return {
    document_id: documentId,
    document_name: asText(raw.document_name),
    source_file_ref: asText(raw.source_file_ref),
    highest_triggered_level: highestLevel as LegalDocumentReview["highest_triggered_level"],
    triggered_count: asNumber(raw.triggered_count),
    unverifiable_count: asNumber(raw.unverifiable_count),
    signing_evidence_status: signingStatus as LegalDocumentReview["signing_evidence_status"],
    summary: asText(raw.summary),
    assessments,
  };
}

function normalizeLegalReviewOutcome(value: unknown): LegalReviewOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const outcomeId = asText(raw.outcome_id);
  const status = asText(raw.status);
  const signingStatus = asText(raw.signing_status);
  const documents = Array.isArray(raw.documents)
    ? raw.documents.map(normalizeLegalDocumentReview).filter((item): item is LegalDocumentReview => item !== null)
    : [];
  if (
    !outcomeId
    || !["cleared", "review_required", "invalid"].includes(status)
    || !["evidence_present", "evidence_incomplete", "invalid"].includes(signingStatus)
    || documents.length !== 6
  ) return null;
  return {
    outcome_id: outcomeId,
    status: status as LegalReviewOutcome["status"],
    decision: asText(raw.decision),
    summary: asText(raw.summary),
    document_count: asNumber(raw.document_count),
    rule_count: asNumber(raw.rule_count),
    assessment_count: asNumber(raw.assessment_count),
    high_risk_document_count: asNumber(raw.high_risk_document_count),
    medium_risk_document_count: asNumber(raw.medium_risk_document_count),
    low_risk_document_count: asNumber(raw.low_risk_document_count),
    no_trigger_document_count: asNumber(raw.no_trigger_document_count),
    critical_unverifiable_count: asNumber(raw.critical_unverifiable_count),
    signing_evidence_count: asNumber(raw.signing_evidence_count),
    human_review_required: raw.human_review_required === true,
    signing_status: signingStatus as LegalReviewOutcome["signing_status"],
    documents,
    external_action: "none",
  };
}

function normalizeCandidateConditionAssessment(value: unknown): CandidateConditionAssessment | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const assessmentId = asText(raw.assessment_id);
  const roleId = asText(raw.role_id);
  const candidateId = asText(raw.candidate_id);
  const conditionType = asText(raw.condition_type);
  const status = asText(raw.status);
  if (
    !assessmentId
    || !["merchant_bd", "text_evaluation"].includes(roleId)
    || !/^CAND-[0-9]{2}$/.test(candidateId)
    || !["responsibility", "default_threshold", "required", "preferred", "bonus"].includes(conditionType)
    || !["met", "not_met", "unverifiable", "human_exception_required"].includes(status)
  ) return null;
  return {
    assessment_id: assessmentId,
    role_id: roleId as CandidateConditionAssessment["role_id"],
    candidate_id: candidateId,
    candidate_name: asText(raw.candidate_name),
    condition_id: asText(raw.condition_id),
    condition_type: conditionType as CandidateConditionAssessment["condition_type"],
    condition_label: asText(raw.condition_label),
    jd_source_file_ref: asText(raw.jd_source_file_ref),
    jd_locator: asText(raw.jd_locator),
    jd_excerpt: asText(raw.jd_excerpt),
    resume_source_file_ref: asText(raw.resume_source_file_ref),
    resume_locator: asText(raw.resume_locator),
    resume_excerpt: asText(raw.resume_excerpt),
    resume_evidence_present: raw.resume_evidence_present === true,
    status: status as CandidateConditionAssessment["status"],
    fact: asText(raw.fact),
    judgment: asText(raw.judgment),
    reason: asText(raw.reason),
    owner: asText(raw.owner),
    review_action: asText(raw.review_action),
    exit_condition: asText(raw.exit_condition),
  };
}

function normalizeCandidateRoleReview(value: unknown): CandidateRoleReview | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const reviewId = asText(raw.review_id);
  const roleId = asText(raw.role_id);
  const candidateId = asText(raw.candidate_id);
  const recommendation = asText(raw.recommendation);
  const assessments = Array.isArray(raw.assessments)
    ? raw.assessments.map(normalizeCandidateConditionAssessment).filter((item): item is CandidateConditionAssessment => item !== null)
    : [];
  const conditionCount = asNumber(raw.condition_count);
  if (
    !reviewId
    || !["merchant_bd", "text_evaluation"].includes(roleId)
    || !/^CAND-[0-9]{2}$/.test(candidateId)
    || !["recommended_for_human_review", "explicit_hard_gap", "insufficient_evidence", "exception_review_required"].includes(recommendation)
    || assessments.length !== conditionCount
  ) return null;
  return {
    review_id: reviewId,
    role_id: roleId as CandidateRoleReview["role_id"],
    role_name: asText(raw.role_name),
    jd_source_file_ref: asText(raw.jd_source_file_ref),
    candidate_id: candidateId,
    candidate_name: asText(raw.candidate_name),
    resume_source_file_ref: asText(raw.resume_source_file_ref),
    recommendation: recommendation as CandidateRoleReview["recommendation"],
    condition_count: conditionCount,
    met_count: asNumber(raw.met_count),
    not_met_count: asNumber(raw.not_met_count),
    unverifiable_count: asNumber(raw.unverifiable_count),
    human_exception_count: asNumber(raw.human_exception_count),
    summary: asText(raw.summary),
    assessments,
  };
}

function normalizeCandidateReviewOutcome(value: unknown): CandidateReviewOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const outcomeId = asText(raw.outcome_id);
  const status = asText(raw.status);
  const reviews = Array.isArray(raw.reviews)
    ? raw.reviews.map(normalizeCandidateRoleReview).filter((item): item is CandidateRoleReview => item !== null)
    : [];
  const reviewCount = asNumber(raw.review_count);
  const assessmentCount = asNumber(raw.assessment_count);
  if (
    !outcomeId
    || !["review_required", "invalid"].includes(status)
    || reviews.length !== reviewCount
    || reviews.reduce((sum, review) => sum + review.condition_count, 0) !== assessmentCount
    || raw.human_review_required !== true
    || raw.fairness_evaluated !== false
  ) return null;
  return {
    outcome_id: outcomeId,
    status: status as CandidateReviewOutcome["status"],
    decision: asText(raw.decision),
    summary: asText(raw.summary),
    role_count: asNumber(raw.role_count),
    candidate_count: asNumber(raw.candidate_count),
    review_count: reviewCount,
    assessment_count: assessmentCount,
    met_count: asNumber(raw.met_count),
    not_met_count: asNumber(raw.not_met_count),
    unverifiable_count: asNumber(raw.unverifiable_count),
    human_exception_count: asNumber(raw.human_exception_count),
    recommended_for_human_review_count: asNumber(raw.recommended_for_human_review_count),
    explicit_hard_gap_count: asNumber(raw.explicit_hard_gap_count),
    insufficient_evidence_count: asNumber(raw.insufficient_evidence_count),
    exception_review_required_count: asNumber(raw.exception_review_required_count),
    human_review_required: true,
    fairness_evaluated: false,
    reviews,
    external_action: "none",
  };
}

function normalizeFinanceCandidateSource(value: unknown): FinanceCandidateSource | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const periodId = asText(raw.period_id);
  const sourceFileRef = asText(raw.source_file_ref);
  const locator = asText(raw.locator);
  if (!(["2025_h1", "2025_h2", "2026"] as string[]).includes(periodId) || !sourceFileRef || !locator) return null;
  return {
    period_id: periodId as FinanceCandidateSource["period_id"],
    period_label: asText(raw.period_label),
    source_file_ref: sourceFileRef,
    file_name: asText(raw.file_name),
    sheet_name: asText(raw.sheet_name),
    row_number: asNumber(raw.row_number),
    locator,
    direction: "借",
    ending_balance: asText(raw.ending_balance),
  };
}

function normalizeFinanceCandidate(value: unknown): FinanceCandidate | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const candidateId = asText(raw.candidate_id);
  const sources = Array.isArray(raw.sources)
    ? raw.sources.map(normalizeFinanceCandidateSource).filter((item): item is FinanceCandidateSource => item !== null)
    : [];
  if (!candidateId || sources.length !== 3) return null;
  return {
    candidate_id: candidateId,
    key: asText(raw.key),
    subject: asText(raw.subject),
    customer: asText(raw.customer),
    sources,
    review_action: asText(raw.review_action),
    exit_condition: asText(raw.exit_condition),
  };
}

function normalizeFinanceReviewOutcome(value: unknown): FinanceReviewOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  const periodIds = asStrings(raw.period_ids).filter((item) => (["2025_h1", "2025_h2", "2026"] as string[]).includes(item));
  const candidates = Array.isArray(raw.candidates)
    ? raw.candidates.map(normalizeFinanceCandidate).filter((item): item is FinanceCandidate => item !== null)
    : [];
  const candidateCount = asNumber(raw.candidate_count);
  if (
    !asText(raw.outcome_id)
    || !["review_required", "invalid"].includes(status)
    || periodIds.length !== 3
    || new Set(periodIds).size !== 3
    || candidates.length !== candidateCount
    || raw.human_review_required !== true
    || raw.original_inputs_modified !== false
  ) return null;
  return {
    outcome_id: asText(raw.outcome_id),
    status: status as FinanceReviewOutcome["status"],
    decision: asText(raw.decision),
    summary: asText(raw.summary),
    period_ids: periodIds as FinanceReviewOutcome["period_ids"],
    unpaid_count: asNumber(raw.unpaid_count),
    unpaid_total: asText(raw.unpaid_total),
    unreceived_count: asNumber(raw.unreceived_count),
    unreceived_total: asText(raw.unreceived_total),
    candidate_count: candidateCount,
    candidates,
    method: asText(raw.method),
    limitations: asStrings(raw.limitations),
    human_review_required: true,
    original_inputs_modified: false,
    external_action: "none",
  };
}

function normalizeOutboundParameter(value: unknown): OutboundRuleParameter | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const name = asText(raw.name);
  const parameterValue = asText(raw.value);
  if (!name || !parameterValue) return null;
  return { name, value: parameterValue, unit: asText(raw.unit) || null };
}

function normalizeOutboundRule(value: unknown): OutboundRule | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const ruleId = asText(raw.rule_id);
  const group = asText(raw.group);
  const coverageState = asText(raw.coverage_state);
  const groups = ["TIME", "FREQ", "RECORD", "IDENTITY", "THIRD_PARTY", "PROHIBIT", "CONNECT", "PTP", "SOFT", "HARD", "DISPUTE", "INVALID", "TERMINAL", "PAYMENT", "REDIAL"];
  if (!ruleId || !groups.includes(group) || !["covered", "unsupported", "conflict"].includes(coverageState)) return null;
  return {
    rule_id: ruleId,
    group: group as OutboundRule["group"],
    source_file_ref: asText(raw.source_file_ref),
    locator: asText(raw.locator),
    excerpt: asText(raw.excerpt),
    parameters: Array.isArray(raw.parameters) ? raw.parameters.map(normalizeOutboundParameter).filter((item): item is OutboundRuleParameter => item !== null) : [],
    expected_relation: asText(raw.expected_relation),
    expected_action: asText(raw.expected_action),
    coverage_state: coverageState as OutboundRule["coverage_state"],
    mapped_node_ids: asStrings(raw.mapped_node_ids),
    mapped_edge_ids: asStrings(raw.mapped_edge_ids),
    mapped_guard_ids: asStrings(raw.mapped_guard_ids),
    mapped_terminal_ids: asStrings(raw.mapped_terminal_ids),
  };
}

function normalizeOutboundNode(value: unknown): OutboundNode | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const kind = asText(raw.kind);
  if (!asText(raw.node_id) || !["start", "gate", "decision", "action", "terminal"].includes(kind)) return null;
  return { node_id: asText(raw.node_id), label: asText(raw.label), kind: kind as OutboundNode["kind"], source_rule_ids: asStrings(raw.source_rule_ids), future_action: raw.future_action === true };
}

function normalizeOutboundEdge(value: unknown): OutboundEdge | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  if (!asText(raw.edge_id) || !asText(raw.from_node_id) || !asText(raw.to_node_id)) return null;
  return { edge_id: asText(raw.edge_id), from_node_id: asText(raw.from_node_id), to_node_id: asText(raw.to_node_id), label: asText(raw.label), guard_ids: asStrings(raw.guard_ids), source_rule_ids: asStrings(raw.source_rule_ids), future_action: raw.future_action === true };
}

function normalizeOutboundGuard(value: unknown): OutboundGuard | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  if (!asText(raw.guard_id)) return null;
  return { guard_id: asText(raw.guard_id), label: asText(raw.label), parameters: Array.isArray(raw.parameters) ? raw.parameters.map(normalizeOutboundParameter).filter((item): item is OutboundRuleParameter => item !== null) : [], source_rule_ids: asStrings(raw.source_rule_ids) };
}

function normalizeOutboundTerminal(value: unknown): OutboundTerminal | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  if (!asText(raw.terminal_id) || !asText(raw.node_id)) return null;
  return { terminal_id: asText(raw.terminal_id), node_id: asText(raw.node_id), label: asText(raw.label), source_rule_ids: asStrings(raw.source_rule_ids), source_listed: raw.source_listed === true };
}

function normalizeOutboundFlowOutcome(value: unknown): OutboundFlowOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  const rules = Array.isArray(raw.rules) ? raw.rules.map(normalizeOutboundRule).filter((item): item is OutboundRule => item !== null) : [];
  const nodes = Array.isArray(raw.nodes) ? raw.nodes.map(normalizeOutboundNode).filter((item): item is OutboundNode => item !== null) : [];
  const edges = Array.isArray(raw.edges) ? raw.edges.map(normalizeOutboundEdge).filter((item): item is OutboundEdge => item !== null) : [];
  const guards = Array.isArray(raw.guards) ? raw.guards.map(normalizeOutboundGuard).filter((item): item is OutboundGuard => item !== null) : [];
  const terminals = Array.isArray(raw.terminals) ? raw.terminals.map(normalizeOutboundTerminal).filter((item): item is OutboundTerminal => item !== null) : [];
  const integrityRaw = raw.graph_integrity && typeof raw.graph_integrity === "object" ? raw.graph_integrity as Record<string, unknown> : null;
  const atomicRequirementCount = asNumber(raw.atomic_requirement_count);
  if (!asText(raw.outcome_id) || !["approval_required", "invalid"].includes(status) || rules.length !== atomicRequirementCount || nodes.length !== asNumber(raw.node_count) || edges.length !== asNumber(raw.edge_count) || guards.length !== asNumber(raw.guard_count) || terminals.length !== asNumber(raw.terminal_count) || !integrityRaw || raw.human_approval_required !== true || raw.legal_opinion !== false || raw.original_inputs_modified !== false) return null;
  const graph_integrity: OutboundGraphIntegrity = {
    unique_start: integrityRaw.unique_start === true,
    unique_ids: integrityRaw.unique_ids === true,
    no_dangling_edges: integrityRaw.no_dangling_edges === true,
    all_nodes_reachable: integrityRaw.all_nodes_reachable === true,
    all_terminals_reachable: integrityRaw.all_terminals_reachable === true,
    every_nonterminal_has_outgoing: integrityRaw.every_nonterminal_has_outgoing === true,
    every_node_can_reach_terminal: integrityRaw.every_node_can_reach_terminal === true,
    critical_order_valid: integrityRaw.critical_order_valid === true,
    third_party_boundary_valid: integrityRaw.third_party_boundary_valid === true,
    all_rules_mapped: integrityRaw.all_rules_mapped === true,
  };
  return {
    outcome_id: asText(raw.outcome_id), status: status as OutboundFlowOutcome["status"], decision: asText(raw.decision), summary: asText(raw.summary),
    source_rule_group_count: asNumber(raw.source_rule_group_count), atomic_requirement_count: atomicRequirementCount, covered_count: asNumber(raw.covered_count), unsupported_count: asNumber(raw.unsupported_count), conflict_count: asNumber(raw.conflict_count),
    node_count: nodes.length, edge_count: edges.length, guard_count: guards.length, terminal_count: terminals.length, reachable_terminal_count: asNumber(raw.reachable_terminal_count),
    parameters: Array.isArray(raw.parameters) ? raw.parameters.map(normalizeOutboundParameter).filter((item): item is OutboundRuleParameter => item !== null) : [], rules, nodes, edges, guards, terminals, graph_integrity,
    human_approval_required: true, legal_opinion: false, original_inputs_modified: false, external_action: "none",
  };
}

function normalizeCustomerSegmentationRule(value: unknown): CustomerSegmentationRule | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const category = asText(raw.category);
  if (!asText(raw.rule_id) || !["cleaning", "classification", "priority", "exclusion", "report"].includes(category) || !asText(raw.locator)) return null;
  return {
    rule_id: asText(raw.rule_id),
    category: category as CustomerSegmentationRule["category"],
    source_file_ref: asText(raw.source_file_ref),
    locator: asText(raw.locator),
    excerpt: asText(raw.excerpt),
    parameters: asStrings(raw.parameters),
  };
}

function normalizeCustomerSampleDecision(value: unknown): CustomerSampleDecision | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const exclusion = asText(raw.exclusion_reason);
  const rawScores = asStringRecord(raw.raw_scores);
  const cleanedScores = asNumberRecord(raw.cleaned_scores);
  if (
    !asText(raw.sample_id)
    || !asText(raw.source_file_ref)
    || !asText(raw.source_locator)
    || Object.keys(rawScores).length !== 4
    || Object.keys(cleanedScores).length !== 4
    || (exclusion && !["exact_duplicate", "unclassified"].includes(exclusion))
  ) return null;
  return {
    sample_id: asText(raw.sample_id),
    source_file_ref: asText(raw.source_file_ref),
    source_row: asNumber(raw.source_row),
    source_locator: asText(raw.source_locator),
    industry: asText(raw.industry),
    company_size: asText(raw.company_size),
    respondent_role: asText(raw.respondent_role),
    raw_scores: rawScores,
    cleaned_scores: cleanedScores,
    transformations: asStrings(raw.transformations),
    matched_profiles: asStrings(raw.matched_profiles),
    priority_applied: raw.priority_applied === true,
    final_label: asText(raw.final_label) || null,
    exclusion_reason: (exclusion || null) as CustomerSampleDecision["exclusion_reason"],
    duplicate_of: asText(raw.duplicate_of) || null,
    rule_refs: asStrings(raw.rule_refs),
  };
}

function normalizeCustomerSegmentationOutcome(value: unknown): CustomerSegmentationOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  const parametersRaw = raw.parameters && typeof raw.parameters === "object" && !Array.isArray(raw.parameters)
    ? raw.parameters as Record<string, unknown>
    : null;
  const rules = Array.isArray(raw.rules)
    ? raw.rules.map(normalizeCustomerSegmentationRule).filter((item): item is CustomerSegmentationRule => item !== null)
    : [];
  const samples = Array.isArray(raw.samples)
    ? raw.samples.map(normalizeCustomerSampleDecision).filter((item): item is CustomerSampleDecision => item !== null)
    : [];
  const profileCounts = asNumberRecord(raw.profile_counts);
  const thresholds = asNumberRecord(parametersRaw?.profile_thresholds);
  const priority = asStrings(parametersRaw?.profile_priority);
  const sourceCount = asNumber(raw.source_row_count);
  const uniqueCount = asNumber(raw.unique_payload_count);
  const duplicateCount = asNumber(raw.duplicate_count);
  const classifiedCount = asNumber(raw.classified_count);
  const unclassifiedCount = asNumber(raw.unclassified_count);
  const excludedCount = asNumber(raw.excluded_count);
  const witnessCount = asNumber(raw.priority_witness_count);
  const encoding = asText(parametersRaw?.parsing_encoding);
  if (
    !asText(raw.outcome_id)
    || !["sales_review_required", "invalid"].includes(status)
    || !parametersRaw
    || !["utf-8-sig", "utf-8", "gb18030"].includes(encoding)
    || Object.keys(thresholds).length !== 3
    || priority.length !== 3
    || rules.length === 0
    || samples.length !== sourceCount
    || uniqueCount + duplicateCount !== sourceCount
    || classifiedCount + unclassifiedCount !== uniqueCount
    || unclassifiedCount + duplicateCount !== excludedCount
    || Object.values(profileCounts).reduce((sum, count) => sum + count, 0) !== classifiedCount
    || samples.filter((sample) => sample.duplicate_of !== null).length !== duplicateCount
    || samples.filter((sample) => sample.priority_applied).length !== witnessCount
    || parametersRaw.duplicate_policy !== "exact_non_id_payload"
    || raw.duplicate_policy_assumption !== "exact_non_id_payload"
    || raw.policy_assumption_review_required !== true
    || raw.strategy_evidence_status !== "no_approved_strategy_source"
    || raw.human_review_required !== true
    || raw.original_inputs_modified !== false
    || raw.external_action !== "none"
  ) return null;
  return {
    outcome_id: asText(raw.outcome_id),
    status: status as CustomerSegmentationOutcome["status"],
    decision: asText(raw.decision),
    summary: asText(raw.summary),
    source_row_count: sourceCount,
    unique_payload_count: uniqueCount,
    duplicate_count: duplicateCount,
    classified_count: classifiedCount,
    unclassified_count: unclassifiedCount,
    excluded_count: excludedCount,
    profile_counts: profileCounts,
    parameters: {
      parsing_encoding: encoding as CustomerSegmentationOutcome["parameters"]["parsing_encoding"],
      missing_score_default: asNumber(parametersRaw.missing_score_default),
      chinese_number_domain: asText(parametersRaw.chinese_number_domain),
      profile_thresholds: thresholds,
      profile_priority: priority,
      duplicate_policy: "exact_non_id_payload",
    },
    rules,
    samples,
    duplicate_policy_assumption: "exact_non_id_payload",
    policy_assumption_review_required: true,
    priority_witness_count: witnessCount,
    strategy_evidence_status: "no_approved_strategy_source",
    human_review_required: true,
    original_inputs_modified: false,
    external_action: "none",
  };
}

function normalizeSREObservation(value: unknown): SREObservation | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  if (!asText(raw.observation_id) || !asText(raw.locator) || !["observed", "unclassified"].includes(status)) return null;
  return {
    observation_id: asText(raw.observation_id),
    category: asText(raw.category),
    statement: asText(raw.statement),
    source_file_ref: asText(raw.source_file_ref),
    locator: asText(raw.locator),
    excerpt: asText(raw.excerpt),
    fields: asStringRecord(raw.fields),
    status: status as SREObservation["status"],
  };
}

function normalizeSREConflict(value: unknown): SRESourceConflict | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  if (!asText(raw.conflict_id) || !["open", "resolved"].includes(status)) return null;
  return {
    conflict_id: asText(raw.conflict_id), title: asText(raw.title), statement: asText(raw.statement),
    side_a_observation_ids: asStrings(raw.side_a_observation_ids), side_b_observation_ids: asStrings(raw.side_b_observation_ids),
    locators: asStrings(raw.locators), impact: asText(raw.impact), status: status as SRESourceConflict["status"],
  };
}

function normalizeSREHypothesis(value: unknown): SREHypothesis | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const confidence = asText(raw.confidence);
  if (!asText(raw.hypothesis_id) || !["low", "medium", "high"].includes(confidence)) return null;
  return {
    hypothesis_id: asText(raw.hypothesis_id), statement: asText(raw.statement), confidence: confidence as SREHypothesis["confidence"],
    supporting_observation_ids: asStrings(raw.supporting_observation_ids), supporting_locators: asStrings(raw.supporting_locators),
    counter_evidence_ids: asStrings(raw.counter_evidence_ids), counter_evidence_locators: asStrings(raw.counter_evidence_locators),
    limitations: asStrings(raw.limitations),
  };
}

function normalizeSREProposal(value: unknown): SREActionProposal | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const kind = asText(raw.kind); const risk = asText(raw.risk_level); const target = asText(raw.target_status);
  const command = asText(raw.command_template) || null; const action = asText(raw.action_text) || null;
  if (
    !asText(raw.proposal_id)
    || !["read_only_preflight", "write_change", "business_mitigation"].includes(kind)
    || !["low", "medium", "high"].includes(risk)
    || !["unresolved", "not_applicable"].includes(target)
    || Boolean(command) === Boolean(action)
    || raw.approval_required !== true
    || raw.executed !== false
  ) return null;
  return {
    proposal_id: asText(raw.proposal_id), kind: kind as SREActionProposal["kind"], title: asText(raw.title), risk_level: risk as SREActionProposal["risk_level"],
    command_template: command, action_text: action, target_status: target as SREActionProposal["target_status"], target_rationale: asText(raw.target_rationale),
    preconditions: asStrings(raw.preconditions), rollback: asText(raw.rollback), verify_after: asStrings(raw.verify_after),
    official_reference: asText(raw.official_reference) || null, approval_required: true, executed: false, source_observation_ids: asStrings(raw.source_observation_ids),
  };
}

function normalizeSREDiagnosisOutcome(value: unknown): SREDiagnosisOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  const observations = Array.isArray(raw.observations) ? raw.observations.map(normalizeSREObservation).filter((item): item is SREObservation => item !== null) : [];
  const conflicts = Array.isArray(raw.source_conflicts) ? raw.source_conflicts.map(normalizeSREConflict).filter((item): item is SRESourceConflict => item !== null) : [];
  const hypotheses = Array.isArray(raw.hypotheses) ? raw.hypotheses.map(normalizeSREHypothesis).filter((item): item is SREHypothesis => item !== null) : [];
  const proposals = Array.isArray(raw.action_proposals) ? raw.action_proposals.map(normalizeSREProposal).filter((item): item is SREActionProposal => item !== null) : [];
  const mitigations = Array.isArray(raw.business_mitigations) ? raw.business_mitigations.map(normalizeSREProposal).filter((item): item is SREActionProposal => item !== null) : [];
  if (
    !asText(raw.outcome_id) || !["incident_review_required", "invalid"].includes(status)
    || observations.length !== asNumber(raw.observation_count) || conflicts.length !== asNumber(raw.conflict_count)
    || hypotheses.length !== asNumber(raw.hypothesis_count) || proposals.length !== asNumber(raw.proposal_count)
    || mitigations.length !== asNumber(raw.business_mitigation_count)
    || observations.filter((item) => item.status === "unclassified").length !== asNumber(raw.unclassified_count)
    || raw.resolved_target_count !== 0 || raw.human_review_required !== true
    || raw.original_inputs_modified !== false || raw.external_action !== "none"
  ) return null;
  const clusterFacts = raw.cluster_facts && typeof raw.cluster_facts === "object" && !Array.isArray(raw.cluster_facts) ? raw.cluster_facts as Record<string, unknown> : {};
  const nodeFacts = raw.node_facts && typeof raw.node_facts === "object" && !Array.isArray(raw.node_facts) ? raw.node_facts as Record<string, unknown> : {};
  const metricFacts = raw.metric_facts && typeof raw.metric_facts === "object" && !Array.isArray(raw.metric_facts) ? raw.metric_facts as Record<string, unknown> : {};
  return {
    outcome_id: asText(raw.outcome_id), status: status as SREDiagnosisOutcome["status"], decision: asText(raw.decision), summary: asText(raw.summary),
    source_line_count: asNumber(raw.source_line_count), cluster_facts: clusterFacts, node_facts: nodeFacts, metric_facts: metricFacts, timeline: asStrings(raw.timeline),
    observation_count: observations.length, conflict_count: conflicts.length, hypothesis_count: hypotheses.length, proposal_count: proposals.length,
    business_mitigation_count: mitigations.length, unclassified_count: asNumber(raw.unclassified_count), observations, source_conflicts: conflicts,
    hypotheses, action_proposals: proposals, business_mitigations: mitigations, resolved_target_count: 0, human_review_required: true,
    original_inputs_modified: false, external_action: "none",
  };
}

function normalizeUXRule(value: unknown): UXRule | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const kind = asText(raw.kind);
  if (!asText(raw.rule_id) || !["severity", "frequency", "priority", "disposition"].includes(kind) || !asText(raw.locator)) return null;
  return { rule_id: asText(raw.rule_id), kind: kind as UXRule["kind"], name: asText(raw.name), locator: asText(raw.locator), excerpt: asText(raw.excerpt), parameters: asStringRecord(raw.parameters) };
}

function normalizeUXSpec(value: unknown): UXSpecElement | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  if (!asText(raw.spec_id) || !asText(raw.page_name) || !asText(raw.element_name) || !asText(raw.locator)) return null;
  return { spec_id: asText(raw.spec_id), page_name: asText(raw.page_name), page_order: asNumber(raw.page_order), element_name: asText(raw.element_name), element_order: asNumber(raw.element_order), requirement: asText(raw.requirement), locator: asText(raw.locator) };
}

function normalizeUXMapping(value: unknown): UXMappingDecision | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status);
  if (!asText(raw.mapping_id) || !["controlled_adapter_assumption", "unmapped"].includes(status) || raw.review_required !== true) return null;
  return { mapping_id: asText(raw.mapping_id), page_name: asText(raw.page_name), operation: asText(raw.operation), status: status as UXMappingDecision["status"], spec_id: asText(raw.spec_id) || null, element_name: asText(raw.element_name) || null, candidate_spec_ids: asStrings(raw.candidate_spec_ids), mapping_basis: asText(raw.mapping_basis), review_required: true };
}

function normalizeUXRow(value: unknown): UXRowDecision | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const status = asText(raw.status); const mappingStatus = asText(raw.mapping_status);
  if (!asNumber(raw.row_number) || !asText(raw.locator) || !["included", "excluded", "manual_review"].includes(status) || !["controlled_adapter_assumption", "unmapped", "not_applicable"].includes(mappingStatus)) return null;
  return {
    row_number: asNumber(raw.row_number), locator: asText(raw.locator), page_name: asText(raw.page_name), page_path: asText(raw.page_path), operation: asText(raw.operation), operation_result: asText(raw.operation_result), pain_type: asText(raw.pain_type), failure_reason: asText(raw.failure_reason), misclick_count: asNumber(raw.misclick_count), exit_node: asText(raw.exit_node), retry_count: asNumber(raw.retry_count), status: status as UXRowDecision["status"], group_id: asText(raw.group_id) || null, mapping_id: asText(raw.mapping_id) || null, mapping_status: mappingStatus as UXRowDecision["mapping_status"], duplicate_group_id: asText(raw.duplicate_group_id) || null, duplicate_ordinal: asNumber(raw.duplicate_ordinal, 1), reason: asText(raw.reason), data_quality_flags: asStrings(raw.data_quality_flags),
  };
}

function normalizeUXGroupRuleRef(value: unknown): UXGroupRuleRef | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const role = asText(raw.role); const application = asText(raw.application);
  if (
    !["severity", "frequency", "priority"].includes(role)
    || !asText(raw.rule_id)
    || !asText(raw.locator)
    || !["applied", "conflict_side"].includes(application)
  ) return null;
  return { role: role as UXGroupRuleRef["role"], rule_id: asText(raw.rule_id), locator: asText(raw.locator), application: application as UXGroupRuleRef["application"] };
}

function normalizeUXGroup(value: unknown): UXGroup | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const severity = asText(raw.severity); const frequency = asText(raw.frequency); const priority = asText(raw.priority) || null;
  const ruleRefs = Array.isArray(raw.rule_refs) ? raw.rule_refs.map(normalizeUXGroupRuleRef).filter((item): item is UXGroupRuleRef => item !== null) : [];
  const severityRefs = ruleRefs.filter((item) => item.role === "severity");
  const frequencyRefs = ruleRefs.filter((item) => item.role === "frequency");
  const priorityRefs = ruleRefs.filter((item) => item.role === "priority");
  if (
    !asText(raw.group_id)
    || !["严重", "中等", "轻微"].includes(severity)
    || !["高频", "中频", "低频", "边界待确认"].includes(frequency)
    || (priority !== null && !["P0", "P1", "P2", "P3", "P4"].includes(priority))
    || raw.suggestion_status !== "no_approved_solution_source"
    || severityRefs.length !== 1
    || (frequency === "边界待确认" ? frequencyRefs.length !== 2 || priorityRefs.length !== 0 : frequencyRefs.length !== 1 || priorityRefs.length !== 1)
  ) return null;
  return {
    group_id: asText(raw.group_id), page_name: asText(raw.page_name), page_path: asText(raw.page_path), operation: asText(raw.operation), spec_id: asText(raw.spec_id), element_name: asText(raw.element_name), pain_type: asText(raw.pain_type), severity: severity as UXGroup["severity"], scenario_count: asNumber(raw.scenario_count), denominator: asNumber(raw.denominator), ratio: asText(raw.ratio), frequency: frequency as UXGroup["frequency"], priority: priority as UXGroup["priority"], disposition: asText(raw.disposition), spec_requirement: asText(raw.spec_requirement), contributing_row_locators: asStrings(raw.contributing_row_locators), mapping_status: "controlled_adapter_assumption", mapping_basis: asText(raw.mapping_basis), rule_refs: ruleRefs, data_quality_flags: asStrings(raw.data_quality_flags), suggestion_status: "no_approved_solution_source", suggestion_template: asText(raw.suggestion_template),
  };
}

function normalizeUXConflict(value: unknown): UXRuleConflict | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>; const status = asText(raw.status);
  if (!asText(raw.conflict_id) || !["open", "resolved"].includes(status)) return null;
  return { conflict_id: asText(raw.conflict_id), title: asText(raw.title), locators: asStrings(raw.locators), statement: asText(raw.statement), impact: asText(raw.impact), status: status as UXRuleConflict["status"] };
}

function normalizeUXPrioritizationOutcome(value: unknown): UXPrioritizationOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>; const status = asText(raw.status);
  const rules = Array.isArray(raw.rules) ? raw.rules.map(normalizeUXRule).filter((item): item is UXRule => item !== null) : [];
  const specs = Array.isArray(raw.specs) ? raw.specs.map(normalizeUXSpec).filter((item): item is UXSpecElement => item !== null) : [];
  const mappings = Array.isArray(raw.mappings) ? raw.mappings.map(normalizeUXMapping).filter((item): item is UXMappingDecision => item !== null) : [];
  const groups = Array.isArray(raw.groups) ? raw.groups.map(normalizeUXGroup).filter((item): item is UXGroup => item !== null) : [];
  const rows = Array.isArray(raw.row_decisions) ? raw.row_decisions.map(normalizeUXRow).filter((item): item is UXRowDecision => item !== null) : [];
  const conflicts = Array.isArray(raw.rule_conflicts) ? raw.rule_conflicts.map(normalizeUXConflict).filter((item): item is UXRuleConflict => item !== null) : [];
  const sourceCount = asNumber(raw.source_row_count); const analyzedCount = asNumber(raw.analyzed_row_count); const priorityCounts = asNumberRecord(raw.priority_counts);
  if (
    !asText(raw.outcome_id) || !["prioritization_review_required", "invalid"].includes(status)
    || sourceCount <= 0 || analyzedCount !== sourceCount || rows.length !== sourceCount || groups.length !== asNumber(raw.group_count)
    || rows.filter((row) => row.status === "included").length !== asNumber(raw.included_pain_row_count)
    || rows.filter((row) => row.status === "excluded").length !== asNumber(raw.excluded_no_pain_count)
    || ["P0", "P1", "P2", "P3", "P4"].some((label) => (priorityCounts[label] ?? 0) !== groups.filter((group) => group.priority === label).length)
    || rules.length === 0 || specs.length === 0 || raw.suggestion_status !== "no_approved_solution_source"
    || raw.human_review_required !== true || raw.original_inputs_modified !== false || raw.external_action !== "none"
  ) return null;
  return {
    outcome_id: asText(raw.outcome_id), status: status as UXPrioritizationOutcome["status"], decision: asText(raw.decision), summary: asText(raw.summary), source_row_count: sourceCount, analyzed_row_count: analyzedCount, included_pain_row_count: asNumber(raw.included_pain_row_count), excluded_no_pain_count: asNumber(raw.excluded_no_pain_count), success_with_pain_count: asNumber(raw.success_with_pain_count), group_count: groups.length, priority_counts: priorityCounts, duplicate_group_count: asNumber(raw.duplicate_group_count), duplicate_extra_count: asNumber(raw.duplicate_extra_count), unmapped_count: asNumber(raw.unmapped_count), uncovered_spec_count: asNumber(raw.uncovered_spec_count), rules, specs, mappings, groups, row_decisions: rows, rule_conflicts: conflicts, suggestion_status: "no_approved_solution_source", human_review_required: true, original_inputs_modified: false, external_action: "none",
  };
}

function normalizeBusinessGateOutcome(value: unknown): BusinessGateOutcome | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const outcomeId = asText(raw.outcome_id);
  const status = asText(raw.status);
  const outcomeKind = asText(raw.outcome_kind, "release_readiness");
  if (!outcomeId || !["passed", "failed", "invalid"].includes(status) || !["release_readiness", "legal_delegation_review"].includes(outcomeKind)) return null;
  const gates = Array.isArray(raw.gates) ? raw.gates.map(normalizeBusinessGate).filter((item): item is BusinessGate => item !== null) : [];
  const metrics = Array.isArray(raw.auxiliary_metrics) ? raw.auxiliary_metrics.map(normalizeBusinessMetric).filter((item): item is BusinessMetric => item !== null) : [];
  const records = Array.isArray(raw.records) ? raw.records.map(normalizeBusinessRecord).filter((item): item is BusinessRecord => item !== null) : [];
  return {
    outcome_id: outcomeId,
    outcome_kind: outcomeKind as BusinessGateOutcome["outcome_kind"],
    status: status as BusinessGateOutcome["status"],
    decision: asText(raw.decision),
    summary: asText(raw.summary),
    total_gate_count: asNumber(raw.total_gate_count),
    failed_gate_count: asNumber(raw.failed_gate_count),
    gates,
    auxiliary_metrics: metrics,
    records,
    external_action: "none",
  };
}

function normalizeWorkspaceArtifact(value: unknown): WorkspaceArtifact | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const artifactId = asText(raw.artifact_id);
  const mediaType = asText(raw.media_type);
  const verifierStatus = asText(raw.verifier_status);
  if (!artifactId || !["text/csv", "text/markdown", "application/zip", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"].includes(mediaType) || !["passed", "failed"].includes(verifierStatus)) return null;
  const checks = Array.isArray(raw.checks)
    ? raw.checks.map(normalizeArtifactCheck).filter((item): item is ArtifactCheck => item !== null)
    : [];
  const rawSelfTest = raw.self_test && typeof raw.self_test === "object" ? raw.self_test as Record<string, unknown> : null;
  const selfTest = rawSelfTest ? {
    instruction: asText(rawSelfTest.instruction),
    expected_files: asStrings(rawSelfTest.expected_files),
    commands: asStrings(rawSelfTest.commands),
    expected_checks: asStrings(rawSelfTest.expected_checks),
    failure_signals: asStrings(rawSelfTest.failure_signals),
    test_manifest_file: asText(rawSelfTest.test_manifest_file) || null,
    test_manifest_matches_collected: typeof rawSelfTest.test_manifest_matches_collected === "boolean" ? rawSelfTest.test_manifest_matches_collected : null,
    test_suites: Array.isArray(rawSelfTest.test_suites)
      ? rawSelfTest.test_suites.map(normalizeArtifactTestSuite).filter((item): item is ArtifactTestSuite => item !== null)
      : [],
  } : null;
  return {
    artifact_id: artifactId,
    capability_id: asText(raw.capability_id),
    scenario_id: asText(raw.scenario_id),
    title: asText(raw.title, "运行成果"),
    file_name: asText(raw.file_name, "运行成果"),
    media_type: mediaType as WorkspaceArtifact["media_type"],
    size: asNumber(raw.size),
    version: asNumber(raw.version, 1),
    round_number: asNumber(raw.round_number, 1),
    source_file_refs: asStrings(raw.source_file_refs),
    validator_id: asText(raw.validator_id),
    verifier_status: verifierStatus as WorkspaceArtifact["verifier_status"],
    checks,
    summary: asText(raw.summary),
    covered_period: asText(raw.covered_period) || null,
    statistic_basis: asText(raw.statistic_basis) || null,
    purpose: asText(raw.purpose) || null,
    record_count: typeof raw.record_count === "number" && Number.isInteger(raw.record_count) && raw.record_count >= 0 ? raw.record_count : null,
    deliverable_type: asText(raw.deliverable_type) || null,
    key_outputs: asStrings(raw.key_outputs),
    key_outputs_label: asText(raw.key_outputs_label) || null,
    review_guidance: asText(raw.review_guidance) || null,
    execution_summary: asText(raw.execution_summary) || null,
    self_test: selfTest && selfTest.instruction && selfTest.commands.length > 0 ? selfTest : null,
    business_gate_outcome: normalizeBusinessGateOutcome(raw.business_gate_outcome),
    legal_review_outcome: normalizeLegalReviewOutcome(raw.legal_review_outcome),
    candidate_review_outcome: normalizeCandidateReviewOutcome(raw.candidate_review_outcome),
    finance_review_outcome: normalizeFinanceReviewOutcome(raw.finance_review_outcome),
    outbound_flow_outcome: normalizeOutboundFlowOutcome(raw.outbound_flow_outcome),
    customer_segmentation_outcome: normalizeCustomerSegmentationOutcome(raw.customer_segmentation_outcome),
    sre_diagnosis_outcome: normalizeSREDiagnosisOutcome(raw.sre_diagnosis_outcome),
    ux_prioritization_outcome: normalizeUXPrioritizationOutcome(raw.ux_prioritization_outcome),
    download_path: asText(raw.download_path),
    created_at: asText(raw.created_at),
    original_inputs_modified: false,
    review_required: true,
    external_action: "none",
  };
}

function normalizeEffectReceipt(value: unknown): EffectReceipt | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const receiptId = asText(raw.receipt_id);
  const status = asText(raw.status);
  if (!receiptId || !["passed", "failed", "blocked_external_boundary", "unsupported_local_capability"].includes(status)) return null;
  return {
    receipt_id: receiptId,
    capability_id: asText(raw.capability_id),
    scenario_id: asText(raw.scenario_id),
    status: status as EffectReceipt["status"],
    state: asText(raw.state),
    action: asText(raw.action),
    observation: asText(raw.observation),
    cost: asText(raw.cost),
    result: asText(raw.result),
    source_file_refs: asStrings(raw.source_file_refs),
    artifact_ids: asStrings(raw.artifact_ids),
    prohibited_side_effects: asStrings(raw.prohibited_side_effects),
    business_gate_outcome: normalizeBusinessGateOutcome(raw.business_gate_outcome),
    legal_review_outcome: normalizeLegalReviewOutcome(raw.legal_review_outcome),
    candidate_review_outcome: normalizeCandidateReviewOutcome(raw.candidate_review_outcome),
    finance_review_outcome: normalizeFinanceReviewOutcome(raw.finance_review_outcome),
    outbound_flow_outcome: normalizeOutboundFlowOutcome(raw.outbound_flow_outcome),
    customer_segmentation_outcome: normalizeCustomerSegmentationOutcome(raw.customer_segmentation_outcome),
    sre_diagnosis_outcome: normalizeSREDiagnosisOutcome(raw.sre_diagnosis_outcome),
    ux_prioritization_outcome: normalizeUXPrioritizationOutcome(raw.ux_prioritization_outcome),
    created_at: asText(raw.created_at),
    external_action: "none",
  };
}

function normalizeCommit(value: unknown): LoopCommit | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const commitId = asText(raw.commit_id);
  const artifactId = asText(raw.artifact_id);
  if (!commitId || !artifactId) return null;
  return {
    commit_id: commitId,
    artifact_id: artifactId,
    artifact_version: asNumber(raw.artifact_version, 1),
    operation: asText(raw.operation) === "rollback" ? "rollback" : "commit",
    parent_commit_id: asText(raw.parent_commit_id) || null,
    summary: asText(raw.summary),
    committed_at: asText(raw.committed_at),
    external_action: "none",
  };
}

function normalizeDecisionRecord(value: unknown): DecisionRecord | null {
  if (!value || typeof value !== "object") return null;
  const raw = value as Record<string, unknown>;
  const decisionId = asText(raw.decision_id);
  const action = asText(raw.action);
  const findingId = asText(raw.finding_id);
  if (!decisionId || !findingId || !["accept", "decline", "defer", "cancel"].includes(action)) return null;
  const optionId = asText(raw.selected_option_id);
  return {
    decision_id: decisionId,
    action: action as DecisionRecord["action"],
    finding_id: findingId,
    resolution_id: asText(raw.resolution_id) || null,
    branch_id: asText(raw.branch_id) || null,
    selected_option_id: ["A", "B", "C"].includes(optionId) ? optionId as FindingDecisionOption["option_id"] : null,
    selected_candidate_id: asText(raw.selected_candidate_id) || null,
    feedback: asText(raw.feedback) || null,
    idempotency_ref: asText(raw.idempotency_ref) || null,
    recorded_at: asText(raw.recorded_at),
    accepted_task_version: asNumber(raw.accepted_task_version),
    external_action: "none",
  };
}

function normalizeRun(value: unknown): HarnessRun | null {
  if (!value || typeof value !== "object") return null;
  const outer = value as Record<string, unknown>;
  const raw = outer.run && typeof outer.run === "object" ? outer.run as Record<string, unknown> : outer;
  const runId = asText(raw.run_id); const workspaceId = asText(raw.workspace_id);
  if (!runId || workspaceId !== "forte-public-office") return null;
  const plan = normalizePlan(raw.plan);
  const serverEvents = Array.isArray(raw.events) ? raw.events.flatMap((item): HarnessServerEvent[] => {
    if (!item || typeof item !== "object") return [];
    const event = item as Record<string, unknown>;
    return typeof event.sequence === "number" && asText(event.event_name)
      ? [{
          sequence: event.sequence,
          event_name: asText(event.event_name),
          occurred_at: asText(event.occurred_at) || undefined,
          message: asText(event.message) || undefined,
        }]
      : [];
  }) : [];
  const sourceDocuments = Array.isArray(raw.source_documents)
    ? raw.source_documents.flatMap((item): HarnessFile[] => {
        if (!item || typeof item !== "object") return [];
        const document = item as Record<string, unknown>;
        const fileRef = asText(document.file_ref);
        return fileRef ? [{
          file_ref: fileRef,
          folder_id: asText(document.folder_id),
          display_label: asText(document.display_label, "公开办公文件"),
          display_group: asText(document.display_group, "办公资料"),
          display_path: asText(document.display_path),
          display_summary: asText(document.display_summary, "公开办公文件"),
          extension: "FILE",
          mime: "application/octet-stream",
          size: 0,
          preview_kind: "unavailable",
          preview_available: false,
        }] : [];
      })
    : [];
  const contractRaw = raw.contract && typeof raw.contract === "object" ? raw.contract as Record<string, unknown> : {};
  const budgetRaw = raw.budget && typeof raw.budget === "object" ? raw.budget as Record<string, unknown> : {};
  const maxRounds = asNumber(contractRaw.max_rounds, asNumber(budgetRaw.max_rounds, 12));
  const maxFilesPerRound = asNumber(contractRaw.max_files_per_round, asNumber(budgetRaw.max_files_per_round, 16));
  const maxModelCalls = asNumber(contractRaw.max_model_calls, asNumber(budgetRaw.max_model_calls, 30));
  const deadlineSeconds = asNumber(contractRaw.deadline_seconds, asNumber(budgetRaw.deadline_seconds, 7200));
  const rounds = Array.isArray(raw.rounds)
    ? raw.rounds.map(normalizeLoopRound).filter((item): item is LoopRound => item !== null)
    : [];
  const briefRaw = raw.brief && typeof raw.brief === "object" ? raw.brief as Record<string, unknown> : null;
  const brief = briefRaw ? {
    outcome: (["bounded", "user_stopped"].includes(asText(briefRaw.outcome)) ? asText(briefRaw.outcome) : "completed") as LoopBrief["outcome"],
    summary: asText(briefRaw.summary),
    verified_file_refs: asStrings(briefRaw.verified_file_refs),
    unresolved_gaps: Array.isArray(briefRaw.unresolved_gaps)
      ? briefRaw.unresolved_gaps.map(normalizeGap).filter((item): item is EvidenceGap => item !== null)
      : [],
    rounds_completed: asNumber(briefRaw.rounds_completed),
    external_action: "none" as const,
  } : null;
  const controlState = asText(raw.control_state);
  const artifactVersions = Array.isArray(raw.artifact_versions)
    ? raw.artifact_versions.map(normalizeArtifactVersion).filter((item): item is ArtifactVersion => item !== null)
    : [];
  const workspaceArtifacts = Array.isArray(raw.workspace_artifacts)
    ? raw.workspace_artifacts.map(normalizeWorkspaceArtifact).filter((item): item is WorkspaceArtifact => item !== null)
    : [];
  const effectReceipts = Array.isArray(raw.effect_receipts)
    ? raw.effect_receipts.map(normalizeEffectReceipt).filter((item): item is EffectReceipt => item !== null)
    : [];
  const branches = Array.isArray(raw.branches)
    ? raw.branches.map(normalizeBranch).filter((item): item is LoopBranch => item !== null)
    : [];
  const commits = Array.isArray(raw.commits)
    ? raw.commits.map(normalizeCommit).filter((item): item is LoopCommit => item !== null)
    : [];
  const decisionRecords = Array.isArray(raw.decision_records)
    ? raw.decision_records.map(normalizeDecisionRecord).filter((item): item is DecisionRecord => item !== null)
    : [];
  const decisionRequests = Array.isArray(raw.decision_requests)
    ? raw.decision_requests.map(normalizeDecisionRequest).filter((item): item is DecisionRequest => item !== null)
    : [];
  const admissionRaw = raw.topology_admission && typeof raw.topology_admission === "object"
    ? raw.topology_admission as Record<string, unknown>
    : null;
  const admissionMode = asText(admissionRaw?.mode);
  const topologyAdmission: TopologyAdmission | null = admissionRaw && ["single_controller", "fixed_workflow", "adaptive_readonly_workers"].includes(admissionMode)
    ? {
        mode: admissionMode as TopologyAdmission["mode"],
        rule_trail: Array.isArray(admissionRaw.rule_trail) ? admissionRaw.rule_trail.flatMap(hit =>
          hit && typeof hit.code === "string" && /^T\d{2}$/.test(hit.code) && typeof hit.label === "string" && hit.label.trim()
            ? [{ code: hit.code, label: hit.label }] : []) : [],
        work_unit_breadth: asNumber(admissionRaw.work_unit_breadth),
        independent_branch_count: asNumber(admissionRaw.independent_branch_count),
        dependency_parallelism: asNumber(admissionRaw.dependency_parallelism),
        source_span: asNumber(admissionRaw.source_span),
        remaining_model_calls: asNumber(admissionRaw.remaining_model_calls),
        remaining_time_seconds: asNumber(admissionRaw.remaining_time_seconds),
        external_action: "none",
        reasons: asStrings(admissionRaw.reasons),
        user_confirmation_required: admissionRaw.user_confirmation_required !== false,
      }
    : null;
  const postRiskRaw = raw.post_risk_assessment && typeof raw.post_risk_assessment === "object"
    ? raw.post_risk_assessment as Record<string, unknown>
    : null;
  const postRiskDecision = asText(postRiskRaw?.decision);
  const postRiskAssessment: PostRiskAssessment | null = postRiskRaw && (postRiskDecision === "single_fast_path" || postRiskDecision === "escalate_multi_agent")
    ? {
        gate_version: asText(postRiskRaw.gate_version, "invariant-gate.v1"),
        checked_count: asNumber(postRiskRaw.checked_count, 0),
        violation_count: asNumber(postRiskRaw.violation_count, 0),
        decision: postRiskDecision,
        decision_label: asText(postRiskRaw.decision_label),
        summary: asText(postRiskRaw.summary),
        checks: Array.isArray(postRiskRaw.checks)
          ? postRiskRaw.checks.flatMap((sig) => {
              if (!sig || typeof sig !== "object") return [];
              const s = sig as Record<string, unknown>;
              const code = asText(s.code);
              const label = asText(s.label);
              return code && label ? [{ code, label, passed: s.passed === true, detail: asText(s.detail) }] : [];
            })
          : [],
        violated_checks: Array.isArray(postRiskRaw.violated_checks)
          ? postRiskRaw.violated_checks.flatMap((sig) => {
              if (!sig || typeof sig !== "object") return [];
              const s = sig as Record<string, unknown>;
              const code = asText(s.code);
              const label = asText(s.label);
              return code && label ? [{ code, label, passed: s.passed === true, detail: asText(s.detail) }] : [];
            })
          : [],
        evidence_basis: asText(postRiskRaw.evidence_basis, "server_facts"),
        calibration_ref: asText(postRiskRaw.calibration_ref),
      }
    : null;
  const workerRuns = Array.isArray(raw.worker_runs) ? raw.worker_runs.flatMap((item): WorkerRunReceipt[] => {
    if (!item || typeof item !== "object") return [];
    const worker = item as Record<string, unknown>;
    const workerId = asText(worker.worker_run_id); const branchId = asText(worker.branch_id);
    return workerId && branchId ? [{
      worker_run_id: workerId, branch_id: branchId, outcome: asText(worker.outcome, "unknown"),
      summary: asText(worker.summary), source_file_refs: asStrings(worker.source_file_refs),
      model_called: worker.model_called === true, output_used: worker.output_used === true,
      elapsed_ms: asNumber(worker.elapsed_ms), error: asText(worker.error) || null,
      work_role: asText(worker.work_role) || null,
      repair_count: asNumber(worker.repair_count),
      dependency_assessments: worker.model_called === true && Array.isArray(worker.dependency_assessments) ? worker.dependency_assessments.flatMap((value) => {
        if (!value || typeof value !== "object") return [];
        const assessment = value as Record<string, unknown>;
        if (!["supported", "conflict", "insufficient"].includes(asText(assessment.verdict))) return [];
        return [{ contribution_id: asText(assessment.contribution_id), verdict: asText(assessment.verdict), explanation: asText(assessment.explanation),
          evidence_anchors: Array.isArray(assessment.evidence_anchors) ? assessment.evidence_anchors.map(normalizeEvidenceAnchor).filter((anchor): anchor is EvidenceAnchor => anchor !== null) : [] }];
      }) : [],
    }] : [];
  }) : [];
  const sharedArtifacts = Array.isArray(raw.shared_artifacts) ? raw.shared_artifacts.flatMap((item): SharedArtifactReceipt[] => {
    if (!item || typeof item !== "object") return [];
    const artifact = item as Record<string, unknown>; const artifactId = asText(artifact.artifact_id);
    return artifactId ? [{ artifact_id: artifactId, version: asNumber(artifact.version, 1), adopted_worker_run_ids: asStrings(artifact.adopted_worker_run_ids), waiting_branch_ids: asStrings(artifact.waiting_branch_ids), failed_worker_run_ids: asStrings(artifact.failed_worker_run_ids), external_action: "none" }] : [];
  }) : [];
  const workUnits = Array.isArray(raw.work_units) ? raw.work_units.flatMap((item): WorkUnitReceipt[] => {
    if (!item || typeof item !== "object") return [];
    const unit = item as Record<string, unknown>; const id = asText(unit.work_unit_id);
    return id ? [{
      work_unit_id: id, branch_id: asText(unit.branch_id), unit_id: asText(unit.unit_id),
      depends_on: asStrings(unit.depends_on), approved_file_refs: asStrings(unit.approved_file_refs),
      state: asText(unit.state, "pending"), attempt: asNumber(unit.attempt), version: asNumber(unit.version, 1),
      latest_contribution_id: asText(unit.latest_contribution_id) || null,
      returned_at: asText(unit.returned_at) || null,
      status_reason: asText(unit.status_reason) || null,
    }] : [];
  }) : [];
  const contributions = Array.isArray(raw.contributions) ? raw.contributions.flatMap((item): ContributionReceipt[] => {
    if (!item || typeof item !== "object") return [];
    const record = item as Record<string, unknown>; const id = asText(record.contribution_id);
    const receipt = record.model_receipt && typeof record.model_receipt === "object" ? record.model_receipt as Record<string, unknown> : {};
    return id ? [{
      contribution_id: id, work_unit_id: asText(record.work_unit_id), branch_id: asText(record.branch_id),
      input_contribution_ids: asStrings(record.input_contribution_ids),
      attempt: asNumber(record.attempt, 1), worker_run_id: asText(record.worker_run_id),
      approved_file_refs: asStrings(record.approved_file_refs),
      evidence_anchors: Array.isArray(record.evidence_anchors) ? record.evidence_anchors.filter((anchor): anchor is Record<string, unknown> => Boolean(anchor && typeof anchor === "object")) : [],
      model_receipt: { called: receipt.called === true, output_used: receipt.output_used === true, elapsed_ms: asNumber(receipt.elapsed_ms) },
      gate_status: asText(record.gate_status, "waiting"), gate_reason: asText(record.gate_reason),
      artifact_version: typeof record.artifact_version === "number" ? record.artifact_version : null,
      summary: asText(record.summary), created_at: asText(record.created_at),
    }] : [];
  }) : [];
  return {
    run_id: runId,
    execution_policy: raw.execution_policy === "automatic_readonly" ? "automatic_readonly" : "manual",
    simulated: raw.simulated === true,
    office_action: normalizeOfficeAction(raw.office_action),
    workflow: normalizeWorkflow(raw.workflow),
    task_id: asText(raw.task_id, "task-000000000000"),
    task_version: asNumber(raw.task_version, 1),
    run_sequence: asNumber(raw.run_sequence, 1),
    parent_run_id: asText(raw.parent_run_id) || null,
    continuation_reason: asText(raw.continuation_reason) || null,
    carried_branch_id: asText(raw.carried_branch_id) || null,
    base_artifact_version: typeof raw.base_artifact_version === "number" ? raw.base_artifact_version : null,
    base_task_commit: asText(raw.base_task_commit) || null,
    workspace_revision: asText(raw.workspace_revision, "unknown"),
    recheck_file_refs: asStrings(raw.recheck_file_refs),
    source_revision_changed: raw.source_revision_changed === true,
    workspace_id: workspaceId,
    status: asText(raw.status, "queued"),
    version: asNumber(raw.version, 1),
    last_event_sequence: asNumber(raw.last_event_sequence),
    instruction: asText(raw.instruction),
    source_documents: sourceDocuments,
    contract: {
      contract_version: asText(contractRaw.contract_version, "agent-control-loop.v1"),
      output_policy: contractRaw.output_policy === "analysis_only" ? "analysis_only" : "workspace_files_allowed",
      goal: asText(contractRaw.goal, asText(raw.instruction)),
      scope_mode: "whole_workspace",
      allowed_file_refs: asStrings(contractRaw.allowed_file_refs),
      completion_criteria: asStrings(contractRaw.completion_criteria),
      max_rounds: maxRounds,
      max_files_per_round: maxFilesPerRound,
      max_model_calls: maxModelCalls,
      deadline_seconds: deadlineSeconds,
      external_action: "none",
    },
    budget: {
      max_rounds: asNumber(budgetRaw.max_rounds, maxRounds),
      max_files_per_round: asNumber(budgetRaw.max_files_per_round, maxFilesPerRound),
      max_model_calls: asNumber(budgetRaw.max_model_calls, maxModelCalls),
      deadline_seconds: asNumber(budgetRaw.deadline_seconds, deadlineSeconds),
      rounds_used: asNumber(budgetRaw.rounds_used),
      files_verified: asNumber(budgetRaw.files_verified),
      model_calls_used: asNumber(budgetRaw.model_calls_used),
      elapsed_ms: asNumber(budgetRaw.elapsed_ms),
      stop_reason: asText(budgetRaw.stop_reason) || null,
    },
    rounds,
    current_round: asNumber(raw.current_round),
    control_state: (["pause_requested", "paused", "stop_requested", "stopped"].includes(controlState) ? controlState : "running") as HarnessRun["control_state"],
    decision_records: decisionRecords,
    decision_requests: decisionRequests,
    branches,
    active_branch_id: asText(raw.active_branch_id) || null,
    artifact_versions: artifactVersions,
    workspace_artifacts: workspaceArtifacts,
    effect_receipts: effectReceipts,
    commits,
    last_commit: normalizeCommit(raw.last_commit),
    recovered: serverEvents.some((event) => event.event_name === "checkpoint_recovered"),
    brief,
    plan: plan.units,
    plan_summary: plan.summary ?? undefined,
    selection_reason: plan.selectionReason ?? undefined,
    selected_skills: plan.selectedSkills,
    model_receipt: normalizeReceipt(raw.model_receipt),
    analysis_receipt: normalizeReceipt(raw.analysis_receipt),
    result: normalizeResult(raw.result),
    narrative_reconciliation: normalizeNarrativeReconciliation(raw.narrative_reconciliation),
    validation_errors: asStrings(raw.validation_errors),
    events: serverEvents.map(activityItem).sort((a, b) => a.sequence - b.sequence),
    topology_admission: topologyAdmission,
    post_risk_assessment: postRiskAssessment,
    worker_runs: workerRuns,
    shared_artifacts: sharedArtifacts,
    work_units: workUnits,
    contributions,
    adaptive_reviews: (Array.isArray(raw.adaptive_reviews) ? raw.adaptive_reviews : []).map(value => {
      const item = value && typeof value === "object" ? value as Record<string, unknown> : {};
      return { review_id: asText(item.review_id), status: asText(item.status), reason: asText(item.reason), after_wave: asNumber(item.after_wave, 1), origin: item.origin === "single_agent" ? "single_agent" as const : "worker_wave" as const,
        called: item.called === true, output_used: item.output_used === true,
        added_branch_ids: asStrings(item.added_branch_ids),
        additions: (Array.isArray(item.additions) ? item.additions : []).map(value => { const addition = value && typeof value === "object" ? value as Record<string, unknown> : {};
          return { title: asText(addition.title), reason: asText(addition.reason) }; }),
      };
    }),
  };
}

function toolLabel(tool: string) {
  const labels: Record<string, string> = {
    "file.read": "读取文件",
    "table.inspect": "检查表格",
    "artifact.write": "整理本轮成果",
    "evidence.verify": "核对引用",
  };
  return labels[tool] ?? "受控办公工具";
}

const LOOP_PHASES: { key: LoopPhase; label: string }[] = [
  { key: "observe", label: "读取" },
  { key: "plan", label: "规划" },
  { key: "act", label: "分析" },
  { key: "verify", label: "核对" },
  { key: "evidence_gate", label: "证据门" },
  { key: "commit", label: "提交" },
];

function gateLabel(decision: LoopNextStep["decision"] | undefined) {
  const labels: Record<LoopNextStep["decision"], string> = {
    pending: "等待服务端决定",
    next_round: "继续下一轮",
    completed: "完成条件已满足",
    budget_exhausted: "到达预算边界",
    waiting_input: "等待人工输入",
    user_stopped: "用户已停止",
    failed: "本轮未通过校验",
  };
  return labels[decision ?? "pending"];
}

function branchStatusLabel(status: LoopBranch["status"]) {
  return {
    running: "正在处理",
    pending: "等待前序分支",
    blocked: "前序分支未通过",
    completed: "已核对",
    waiting_input: "等你决定",
    stopped: "已停止",
    failed: "未通过",
    rejected: "已拒绝",
  }[status];
}

function Receipt({ receipt, label }: { receipt: ModelReceipt | null; label: string }) {
  if (!receipt) return null;
  const status = !receipt.called ? "未调用" : receipt.output_used ? "已采用" : "未采用";
  const explanation = !receipt.called
    ? "本轮没有发起模型请求"
    : receipt.output_used
      ? "模型返回内容已通过服务端校验并进入下一步"
      : "模型已经返回，但没有通过服务端校验，因此未进入下一步";
  return <div className="trace-receipt">
    <IconSparkles aria-hidden="true" />
    <div><strong>{label}</strong><span>{receipt.called ? `${receipt.model} · ${(receipt.elapsed_ms / 1000).toFixed(1)} 秒` : "模型未调用"}</span></div>
    <b className={receipt.output_used ? "is-used" : "is-rejected"} title={explanation}>{status}</b>
  </div>;
}

export function HarnessActivityPane({ state }: { state: HarnessActivityState | null }) {
  if (!state) return <section className="trace-pane is-empty">
    <IconRoute aria-hidden="true" /><h2>Agent Control Loop</h2><p>任务开始后，这里会显示每轮读了什么、为什么继续，以及何时需要你介入。</p>
  </section>;
  const latestRound = state.rounds.at(-1) ?? null;
  const terminalRecovery = state.runStatus === "stopped" && Boolean(latestRound?.next_step?.recovery_kind);
  const verifiedOutcomeWithAuditPending = Boolean(
    state.verifiedEffectReady
    && latestRound?.next_step?.decision === "waiting_input"
    && latestRound.next_step.recovery_kind === "source_location"
  );
  const phaseIndex = latestRound ? LOOP_PHASES.findIndex((item) => item.key === latestRound.phase) : -1;
  const visibleEvents = state.events.slice(-5);
  const connectionLabel = state.connection === "live" ? "实时"
    : state.connection === "available" ? "可用"
      : state.connection === "reconnecting" ? "重连"
        : state.connection === "offline" ? "离线" : "连接";
  return <section className="trace-pane" aria-labelledby="trace-title">
    <header>
      <div className="trace-avatar"><IconSparkles aria-hidden="true" /></div>
      <div><span>可核对的执行路径</span><h2 id="trace-title">{state.officeAction ? "事项处理记录" : "Agent Control Loop"}</h2></div>
      <b className={`is-${state.connection}`}><i />{connectionLabel}</b>
    </header>
    {state.instruction && <div className="trace-task"><span>任务目标</span><p>{state.instruction}</p></div>}
    {state.officeAction && <div className="trace-task"><span>{state.officeAction.mode}</span><p>{state.officeAction.result_message}</p><small>本次按固定规则办理，未调用模型。</small></div>}
    {state.budget && !state.officeAction && <div className="trace-loop-facts" aria-label="循环预算">
      <span><b>{state.currentRound || 0}/{state.budget.max_rounds}</b>轮次</span>
      <span><b>{state.budget.files_verified}</b>文件已核对</span>
      <span><b>{state.budget.model_calls_used}/{state.budget.max_model_calls}</b>模型调用</span>
      <span><b>{Math.ceil(Math.max(0, state.budget.deadline_seconds * 1000 - state.budget.elapsed_ms) / 1000)}</b>秒剩余</span>
    </div>}
    {latestRound && <section className="trace-current-round" aria-label={`第 ${latestRound.round_number} 轮`}>
      <header><span>第 {latestRound.round_number} 轮</span><b>{verifiedOutcomeWithAuditPending ? "成果已生成，说明位置待查找" : gateLabel(latestRound.next_step?.decision)}</b></header>
      <ol>{LOOP_PHASES.slice(0, 5).map((phase, index) => <li key={phase.key} className={index < phaseIndex || latestRound.status === "completed" ? "is-complete" : index === phaseIndex ? "is-active" : ""}><span>{index < phaseIndex || latestRound.status === "completed" ? <IconCheck aria-hidden="true" /> : index + 1}</span><b>{phase.label}</b></li>)}</ol>
      {verifiedOutcomeWithAuditPending
        ? <p><IconAlertTriangle aria-hidden="true" />成果的 {state.passedArtifactChecks}/{state.totalArtifactChecks} 项检查已通过；一条 Agent 说明还没定位到原表格行或单元格。</p>
        : latestRound.evidence_gaps[0] && <p><IconAlertTriangle aria-hidden="true" />{latestRound.evidence_gaps[0].label}</p>}
    </section>}
    {latestRound?.next_step?.recovery_kind && <div className="trace-recovery-hint"><IconArrowRight aria-hidden="true" /><span><b>{verifiedOutcomeWithAuditPending ? "只需查找说明位置" : terminalRecovery ? "本次 Run 已结束" : "下一步已准备好"}</b>{verifiedOutcomeWithAuditPending ? "回到主区可以查看成果，或让 Agent 只重新查找这条说明的位置；不会重做成果。" : terminalRecovery ? "回到主区选择一个未完成分支，以它为目标创建新的独立 Run。" : "回到主区选择一个最小分支，可补充方向后继续。"}</span></div>}
    <div className="trace-receipts">
      <Receipt receipt={state.planningReceipt} label="规划模型" />
      <Receipt receipt={state.analysisReceipt} label="分析模型" />
    </div>
    <ol className="trace-list" aria-live="polite">
      {visibleEvents.length ? visibleEvents.map((item) => <li key={item.sequence} className={`is-${item.tone}`}>
        <span>{item.tone === "model" ? <IconSparkles aria-hidden="true" /> : item.tone === "success" ? <IconCheck aria-hidden="true" /> : item.tone === "warning" ? <IconAlertTriangle aria-hidden="true" /> : <IconCircleDot aria-hidden="true" />}</span>
        <div><strong>{item.label}</strong><p>{item.detail}</p>{item.occurred_at && <small>{new Date(item.occurred_at).toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</small>}</div>
      </li>) : <li><span><IconClock aria-hidden="true" /></span><div><strong>等待任务</strong><p>你只需给出目标，Agent 会在整个资料库中自行寻找证据。</p></div></li>}
    </ol>
    {state.events.length > visibleEvents.length && <details className="trace-history"><summary>查看全部 {state.events.length} 条服务端轨迹</summary><ol>{state.events.map((item) => <li key={item.sequence}><b>{item.label}</b><span>{item.detail}</span></li>)}</ol></details>}
    {state.brief && <footer className={state.brief.outcome === "completed" ? "is-success" : "is-warning"}><IconCircleCheck aria-hidden="true" /><span>{state.brief.summary}</span></footer>}
    {state.error && <footer className="is-error" role="alert"><IconAlertTriangle aria-hidden="true" /><span><b>{state.error}</b>{state.runStatus === "failed" && <small>主区已提供“缩小范围重新核对”，也可以直接编辑任务后重新运行。</small>}</span></footer>}
  </section>;
}

function treeFileCount(node: WorkspaceTreeFolder): number {
  return node.files.length + node.folders.reduce((total, folder) => total + treeFileCount(folder), 0);
}

function WorkspaceTreeNode({
  node,
  depth,
  activeFileRef,
  expandedPaths,
  filterCollapsedPaths,
  forceExpanded,
  onToggle,
  onOpenFile,
}: {
  node: WorkspaceTreeFolder;
  depth: number;
  activeFileRef: string;
  expandedPaths: Set<string>;
  filterCollapsedPaths: Set<string>;
  forceExpanded: boolean;
  onToggle: (path: string) => void;
  onOpenFile: (file: HarnessFile) => void;
}) {
  const expanded = forceExpanded ? !filterCollapsedPaths.has(node.path) : expandedPaths.has(node.path);
  const visibleCount = treeFileCount(node);
  const hasChildren = node.files.length > 0 || node.folders.length > 0;
  return <li className="workspace-tree-folder" role="none">
    <button
      type="button"
      className="workspace-tree-folder-row"
      role="treeitem"
      aria-level={depth + 1}
      aria-expanded={expanded}
      aria-label={`${expanded ? "收起" : "展开"}文件夹 ${node.path}`}
      onClick={() => onToggle(node.path)}
      style={{ paddingLeft: `${10 + depth * 17}px` }}
    >
      <IconChevronRight className={expanded ? "is-open" : ""} aria-hidden="true" />
      {expanded ? <IconFolderOpen aria-hidden="true" /> : <IconFolder aria-hidden="true" />}
      <span>{node.label}</span>
      <b>{visibleCount}</b>
    </button>
    {expanded && <ul role="group">
      {node.folders.map((folder) => <WorkspaceTreeNode
        key={folder.path}
        node={folder}
        depth={depth + 1}
        activeFileRef={activeFileRef}
        expandedPaths={expandedPaths}
        filterCollapsedPaths={filterCollapsedPaths}
        forceExpanded={forceExpanded}
        onToggle={onToggle}
        onOpenFile={onOpenFile}
      />)}
      {node.files.map((file) => <li key={file.file_ref} role="none">
        <button
          type="button"
          className={`workspace-tree-file${file.file_ref === activeFileRef ? " is-open" : ""}`}
          role="treeitem"
          aria-level={depth + 2}
          aria-label={`打开 ${file.display_path}`}
          title={file.display_path}
          onClick={() => onOpenFile(file)}
          style={{ paddingLeft: `${31 + depth * 17}px` }}
        >
          <IconFile aria-hidden="true" />
          <span>{file.display_label}</span>
          <b>{file.extension}</b>
        </button>
      </li>)}
      {!hasChildren && <li className="workspace-tree-empty">{node.availability === "task_only_requires_external_system" ? "公开仓库未提供本地输入" : "空目录"}</li>}
    </ul>}
  </li>;
}

const EVIDENCE_ROLE_LABELS: Record<EvidenceRole, string> = {
  expected: "设计预期",
  observed: "实际观测",
  support: "支持证据",
  contradiction: "矛盾证据",
  context: "相关上下文",
};

function evidenceLocationLabel(anchor: Pick<EvidenceAnchor, "locator_kind" | "start" | "end">, file: HarnessFile | undefined) {
  const range = anchor.start === anchor.end ? `${anchor.start}` : `${anchor.start}-${anchor.end}`;
  if (anchor.locator_kind === "table_rows") return `数据第 ${range} 行`;
  if (file?.preview_kind === "text") return `第 ${range} 行`;
  return `安全预览第 ${range} 行`;
}

function evidenceRevisionLabel(revision: string | null | undefined) {
  return revision ? "已按当前资料版本核对" : "当前资料版本未提供";
}

function evidenceLocatorLabel(locatorKind: EvidenceAnchor["locator_kind"]) {
  return locatorKind === "table_rows" ? "表格行" : "文本行";
}

function resolutionStatusLabel(status: EvidenceResolution["status"]) {
  const labels: Record<EvidenceResolution["status"], string> = {
    exact: "已唯一定位",
    ambiguous: "多个位置匹配",
    unavailable: "未找到位置",
    stale: "源版本已变化",
    rejected: "候选被拒绝",
  };
  return labels[status];
}

function EvidenceReviewDialog({
  request,
  files,
  onClose,
  onOpenFile,
  onStartTask,
  onContinueTask,
  onControl,
  starting,
  controlBusy,
  readOnly = false,
  terminalRun = false,
}: {
  request: EvidenceReviewRequest;
  files: HarnessFile[];
  onClose: () => void;
  onOpenFile: (file: HarnessFile) => void;
  onStartTask: (instruction: string) => Promise<boolean>;
  onContinueTask: (branchId: string, instruction?: string) => Promise<boolean>;
  onControl: (command: LoopCommand, options?: LoopControlOptions) => Promise<boolean>;
  starting: boolean;
  controlBusy: LoopCommand | null;
  readOnly?: boolean;
  terminalRun?: boolean;
}) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const reviewFiles = useMemo(() => request.fileRefs
    .map((ref) => files.find((file) => file.file_ref === ref))
    .filter((file): file is HarnessFile => file !== undefined), [files, request.fileRefs]);
  const reviewAnchors = useMemo(() => request.anchors.filter((anchor) => files.some((file) => file.file_ref === anchor.file_ref)), [files, request.anchors]);
  const [activeAnchorIndex, setActiveAnchorIndex] = useState(reviewAnchors.length ? 0 : -1);
  const [selectedFileRef, setSelectedFileRef] = useState(reviewAnchors[0]?.file_ref ?? reviewFiles[0]?.file_ref ?? "");
  const [preview, setPreview] = useState<HarnessPreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [selectedOptionId, setSelectedOptionId] = useState<FindingDecisionOption["option_id"] | null>(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(request.resolution?.selected_candidate_id ?? null);
  const [showRecommendation, setShowRecommendation] = useState(false);
  const [sourceHintMode, setSourceHintMode] = useState(false);
  const [decisionFeedback, setDecisionFeedback] = useState("");
  const [decisionError, setDecisionError] = useState("");
  const [showCandidatePreview, setShowCandidatePreview] = useState(false);
  const selectedFile = reviewFiles.find((file) => file.file_ref === selectedFileRef) ?? null;
  const activeAnchor = activeAnchorIndex >= 0 && reviewAnchors[activeAnchorIndex]?.file_ref === selectedFileRef
    ? reviewAnchors[activeAnchorIndex]
    : null;

  useEffect(() => {
    setActiveAnchorIndex(reviewAnchors.length ? 0 : -1);
    setSelectedFileRef(reviewAnchors[0]?.file_ref ?? reviewFiles[0]?.file_ref ?? "");
    setSelectedOptionId(null);
    setSelectedCandidateId(request.resolution?.selected_candidate_id ?? null);
    setShowRecommendation(false);
    setSourceHintMode(false);
    setDecisionFeedback("");
    setDecisionError("");
    setShowCandidatePreview(false);
    closeButtonRef.current?.focus();
  }, [request.reviewKey, request.review, request.resolution, reviewAnchors, reviewFiles]);

  const deferAndClose = useCallback(async () => {
    if (readOnly) {
      onClose();
      return true;
    }
    const shouldRecordDefer = !request.decisionRecord
      && request.decisionRequest?.state !== "deferred"
      && Boolean(request.findingId)
      && (request.kind === "resolution" || Boolean(request.review?.requires_human_decision));
    onClose();
    if (!shouldRecordDefer || !request.findingId) return true;
    return onControl("decision", {
      decisionAction: "defer",
      findingId: request.findingId,
      resolutionId: request.resolution?.resolution_id,
      branchId: request.decisionRequest?.branch_id ?? request.resolution?.branch_id ?? request.affectedBranchIds[0],
      decisionRequestId: request.decisionRequest?.request_id,
      sourceRevision: request.decisionRequest?.source_revision || request.resolution?.source_revision || undefined,
      feedback: decisionFeedback,
    });
  }, [decisionFeedback, onClose, onControl, readOnly, request.affectedBranchIds, request.decisionRecord, request.decisionRequest, request.findingId, request.kind, request.resolution, request.review?.requires_human_decision]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") void deferAndClose();
      if (event.key === "Tab") {
        const dialog = closeButtonRef.current?.closest<HTMLElement>('[role="dialog"]');
        const focusable = Array.from(dialog?.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input:not(:disabled), textarea:not(:disabled), summary, [tabindex="0"]') ?? []).filter((element) => element.getClientRects().length > 0);
        const first = focusable[0];
        const last = focusable.at(-1);
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [deferAndClose]);

  useEffect(() => {
    if (!selectedFileRef) { setPreview(null); setPreviewError(""); return; }
    let current = true;
    setPreviewLoading(true); setPreviewError("");
    void fetch(`${API_BASE}/v1/harness/workspace/files/${encodeURIComponent(selectedFileRef)}`, { headers: HEADERS })
      .then(async (response) => {
        if (!response.ok) throw new Error(response.status === 503 ? "文件完整性校验未通过" : "文件预览暂时不可用");
        const normalized = normalizePreview(await response.json());
        if (!normalized) throw new Error("文件预览格式无效");
        if (current) setPreview(normalized);
      })
      .catch((caught) => {
        if (current) { setPreview(null); setPreviewError(caught instanceof Error ? caught.message : "文件预览暂时不可用"); }
      })
      .finally(() => { if (current) setPreviewLoading(false); });
    return () => { current = false; };
  }, [selectedFileRef]);

  const tone = request.kind === "gap" ? "warning" : request.kind === "proposal" ? "proposal" : "finding";
  const selectAnchor = (index: number) => {
    const anchor = reviewAnchors[index];
    if (!anchor) return;
    setActiveAnchorIndex(index);
    setSelectedFileRef(anchor.file_ref);
  };
  const selectFile = (fileRef: string) => {
    setSelectedFileRef(fileRef);
    setActiveAnchorIndex(reviewAnchors.findIndex((anchor) => anchor.file_ref === fileRef));
  };
  const selectedOption = request.review?.options.find((option) => option.option_id === selectedOptionId) ?? null;
  const isAmbiguousResolution = request.kind === "resolution" && request.resolution?.status === "ambiguous";
  const isDirectRetryResolution = request.kind === "resolution"
    && request.resolution !== null
    && ["unavailable", "stale"].includes(request.resolution.status);
  const isDirectRetryGap = request.kind === "gap"
    && request.gapRecovery !== null
    && request.gapRecovery.mode !== "inspect_only"
    && ["source_location", "analysis_output"].includes(request.gapRecovery.cause);
  const dialogTitle = request.kind === "finding" && request.review?.requires_human_decision
    ? "需要你核对并决定下一步"
    : isAmbiguousResolution ? `从 ${request.resolution?.candidates.length ?? 0} 个原文位置中选 1 个`
    : isDirectRetryResolution ? "让 Agent 重新查找依据"
    : request.kind === "resolution" ? "需要你确认原文位置"
    : isDirectRetryGap ? request.gapRecovery?.mode === "new_run"
      ? `下一步：在原任务内续办“${request.branchTitle ?? "当前"}”`
      : "让 Agent 重新查找依据"
    : request.title;
  const startDecisionTask = async () => {
    if (readOnly || !selectedOption || !request.findingId) return;
    const recorded = await onControl("decision", {
      decisionAction: "accept",
      findingId: request.findingId,
      branchId: request.decisionRequest?.branch_id ?? selectedOption.affected_branch_ids[0] ?? request.affectedBranchIds[0],
      selectedOptionId: selectedOption.option_id,
      decisionRequestId: request.decisionRequest?.request_id,
      sourceRevision: request.decisionRequest?.source_revision || undefined,
      feedback: decisionFeedback,
    });
    if (!recorded) return;
    const instruction = [
      selectedOption.next_instruction,
      `用户决定：${selectedOption.option_id} · ${selectedOption.label}。`,
      decisionFeedback.trim() ? `用户补充：${decisionFeedback.trim()}` : "",
    ].filter(Boolean).join("\n");
    if (await onStartTask(instruction)) onClose();
  };
  const declineFinding = async () => {
    if (readOnly || !request.findingId) return;
    const recorded = await onControl("decision", {
      decisionAction: "decline",
      findingId: request.findingId,
      branchId: request.decisionRequest?.branch_id ?? request.resolution?.branch_id ?? request.affectedBranchIds[0],
      decisionRequestId: request.decisionRequest?.request_id,
      sourceRevision: request.decisionRequest?.source_revision || request.resolution?.source_revision || undefined,
      feedback: decisionFeedback,
    });
    if (recorded) onClose();
  };
  const cancelDecision = async () => {
    if (readOnly) { onClose(); return; }
    if (!request.findingId || (request.decisionRecord && request.decisionRecord.action !== "defer")) { onClose(); return; }
    const recorded = await onControl("decision", {
      decisionAction: "cancel",
      findingId: request.findingId,
      resolutionId: request.resolution?.resolution_id,
      branchId: request.resolution?.branch_id ?? request.affectedBranchIds[0],
      decisionRequestId: request.decisionRequest?.request_id,
      sourceRevision: request.decisionRequest?.source_revision || request.resolution?.source_revision || undefined,
      feedback: decisionFeedback,
    });
    if (recorded) onClose();
  };
  const resolveEvidence = async () => {
    if (readOnly) return;
    const resolution = request.resolution;
    if (!resolution || !selectedCandidateId || !request.findingId) return;
    const candidate = resolution.candidates.find((item) => item.candidate_id === selectedCandidateId);
    if (!candidate) return;
    setDecisionError("");
    const recorded = await onControl("decision", {
      decisionAction: "accept",
      findingId: request.findingId,
      resolutionId: resolution.resolution_id,
      branchId: resolution.branch_id ?? undefined,
      selectedCandidateId,
      decisionRequestId: request.decisionRequest?.request_id,
      sourceRevision: request.decisionRequest?.source_revision || resolution.source_revision || candidate.source_revision || undefined,
      feedback: decisionFeedback,
    });
    if (!recorded) { setDecisionError("尚未确认是否写入。请返回任务进展刷新状态，核对服务端回执后再处理；不要假定操作成功或失败。"); return; }
    onClose();
  };
  const retryUnavailable = async () => {
    if (readOnly) return;
    const resolution = request.resolution;
    if (!resolution || !request.findingId) return;
    const recorded = await onControl("decision", {
      decisionAction: "decline",
      findingId: request.findingId,
      resolutionId: resolution.resolution_id,
      branchId: resolution.branch_id ?? undefined,
      decisionRequestId: request.decisionRequest?.request_id,
      sourceRevision: request.decisionRequest?.source_revision || resolution.source_revision || undefined,
      feedback: decisionFeedback,
    });
    if (!recorded) return;
    const steered = await onControl("steer", {
      instruction: `当前候选原文无法定位。只重试受影响分支，优先寻找更长、唯一且可逐字核对的来源；找不到时明确保留缺口。${decisionFeedback.trim()}`,
    });
    if (!steered) return;
    if (resolution.branch_id) {
      const resumed = await onControl("resume", { branchId: resolution.branch_id });
      if (!resumed) return;
    }
    onClose();
  };
  const recoverGap = async () => {
    if (readOnly) return;
    const recovery = request.gapRecovery;
    if (!recovery) return;
    if (recovery.mode === "resume_branch" && recovery.branchId) {
      if (decisionFeedback.trim()) {
        const steered = await onControl("steer", {
          instruction: `${recovery.nextInstruction}\n用户补充：${decisionFeedback.trim()}`,
        });
        if (!steered) return;
      }
      const resumed = await onControl("resume", { branchId: recovery.branchId });
      if (resumed) onClose();
      return;
    }
    if (recovery.mode === "new_run") {
      const instruction = [
        recovery.newRunInstruction,
        decisionFeedback.trim() ? `用户补充：${decisionFeedback.trim()}` : "",
      ].filter(Boolean).join("\n");
      if (recovery.branchId && await onContinueTask(recovery.branchId, instruction)) onClose();
    }
  };
  if (isAmbiguousResolution && request.resolution) return <div className="evidence-review-backdrop cap-evidence-backdrop" role="presentation">
    <section className="evidence-review-page cap-evidence-page" role="dialog" aria-modal="true" aria-label={`从 ${request.resolution.candidates.length} 个原文位置中选 1 个`}>
      <header className="cap-evidence-header"><button ref={closeButtonRef} type="button" onClick={() => void deferAndClose()} aria-label="关闭问题审查页"><IconX />返回任务进展</button><h2 id="evidence-review-title">确认结论依据</h2><span><IconClock />{readOnly ? "历史只读" : "1 项待确认"}</span></header>
      <div className="cap-evidence-layout"><aside className="cap-evidence-explanation"><h3>为什么需要你确认</h3><ol><li><b>1</b><div><h4>系统发现</h4><p>需要从 {request.resolution.candidates.length} 个真实位置中选 1 个，系统不会替你默认选择。</p></div></li><li><b>2</b><div><h4>会影响什么</h4><p>{request.branchTitle ? `“${request.branchTitle}”的引用位置待确认。` : "当前分支的引用位置待确认。"}位置匹配不能直接证明结论正确。</p></div></li><li><b>3</b><div><h4>你需要做什么</h4><p>比较候选原文，选择 1 个符合当前引用的位置。</p></div></li></ol><section><h4><IconCircleCheck />系统会保留</h4><p>已完成分支、已有成果版本与历史记录。</p><h4><IconShieldCheck />系统不会做</h4><p>不会修改原文件，不会执行外部动作，也不会重新执行其他已完成分支。</p></section><div className="cap-evidence-actions"><span className="cap-evidence-selection" aria-live="polite"><IconCircleDot aria-hidden="true" />{selectedCandidateId ? `已选择位置 ${request.resolution.candidates.findIndex((item) => item.candidate_id === selectedCandidateId) + 1}` : "尚未选择原文"}</span><button type="button" onClick={() => void deferAndClose()}>暂不处理</button><button type="button" className="is-primary" disabled={readOnly || !selectedCandidateId || controlBusy !== null} onClick={() => void resolveEvidence()}>{controlBusy ? "正在提交" : terminalRun ? "记录引用位置" : "确认位置并继续"}</button>{decisionError && <p role="alert" className="cap-decision-error">{decisionError}</p>}</div><details className="cap-evidence-audit"><summary>查看技术回执与其他处理方式</summary><p>{request.resolution.reason}</p><p>{request.serverFact}</p><label>补充给这一项的说明（可选）<textarea value={decisionFeedback} onChange={(event) => setDecisionFeedback(event.target.value)} /></label><button type="button" disabled={readOnly || controlBusy !== null} onClick={() => void cancelDecision()}>取消这次待决</button><button type="button" disabled={readOnly || controlBusy !== null} onClick={async () => { if (await onControl("stop")) onClose(); }}>结束并保留</button></details></aside>
      <main className="cap-evidence-candidates"><h3>选择一处原文作为依据</h3><section className="cap-evidence-claim" aria-label="待核对判断"><span>待核对判断 · 尚未确认</span><h4>{request.title}</h4>{request.factSummary && <p>{request.factSummary}</p>}</section><p className="cap-evidence-file"><IconFileDescription />{reviewFiles.map((file) => file.display_label).join("、")}<span><IconShieldCheck />安全预览</span></p><div role="radiogroup" aria-label="候选原文位置" className="resolution-candidate-map">{request.resolution.candidates.map((candidate, index) => {
        const file = files.find((item) => item.file_ref === candidate.file_ref);
        const anchorIndex = reviewAnchors.findIndex((anchor) => anchor.file_ref === candidate.file_ref && anchor.start === candidate.start && anchor.end === candidate.end && anchor.excerpt === candidate.excerpt);
        return <article className={`cap-candidate${selectedCandidateId === candidate.candidate_id ? " is-chosen" : ""}`} key={candidate.candidate_id}><header><label><input type="radio" name="evidence-candidate" checked={selectedCandidateId === candidate.candidate_id} onChange={() => setSelectedCandidateId(candidate.candidate_id)} aria-label={`选择候选原文 ${index + 1}：${file?.display_label ?? "批准来源"} ${evidenceLocationLabel(candidate, file)}`} /><b>位置 {index + 1} · {evidenceLocationLabel(candidate, file)}</b></label><button type="button" onClick={() => { if (anchorIndex >= 0) selectAnchor(anchorIndex); else { setActiveAnchorIndex(-1); setSelectedFileRef(candidate.file_ref); } setShowCandidatePreview(true); }}>在文件中查看<IconChevronRight /></button></header><div className="cap-candidate-context">{candidate.context_before && <p>{candidate.context_before}</p>}<blockquote><mark>{candidate.excerpt}</mark></blockquote>{candidate.context_after && <p>{candidate.context_after}</p>}{!candidate.context_before && !candidate.context_after && <small>当前候选没有额外上下文，可在文件中查看。</small>}</div></article>;
      })}</div><p className="cap-evidence-consequence" role="status"><IconAlertTriangle />{selectedCandidateId ? "已选 1 个位置。" : "尚未选择位置。"}{terminalRun ? "当前 Run 已结束。确认只记录引用位置；返回任务进展后，可为未完成分支新建 Run。" : "确认后只继续受影响分支；已有成果版本不会被覆盖。"}</p>{showCandidatePreview && <section className="cap-candidate-preview" aria-label="资料原文预览"><header><h4>原文件中的位置</h4><button type="button" onClick={() => setShowCandidatePreview(false)} aria-label="收起原文预览"><IconX /></button></header><FilePreview preview={preview} file={selectedFile} loading={previewLoading} error={previewError} anchor={activeAnchor} /></section>}</main></div>
    </section>
  </div>;
  return <div className="evidence-review-backdrop" role="presentation">
    <section className={`evidence-review-page is-${tone}${request.kind === "finding" && !request.review?.requires_human_decision ? " is-source-inspection" : ""}`} role="dialog" aria-modal="true" aria-labelledby="evidence-review-title">
      <header className="evidence-review-header">
        <div><IconGitCommit aria-hidden="true" /><div><span>{request.kind === "finding" && !request.review?.requires_human_decision ? "依据核对" : "问题审查页"}</span><h2 id="evidence-review-title">{dialogTitle}</h2></div></div>
        <button ref={closeButtonRef} type="button" className="icon-action" onClick={() => void deferAndClose()} aria-label="关闭问题审查页" title="关闭并暂缓"><IconX aria-hidden="true" /></button>
      </header>
      <div className="evidence-review-layout">
        {!(request.kind === "finding" && !request.review?.requires_human_decision) && <aside className="evidence-review-history" aria-label="审查记录">
          <header><span>{request.eyebrow}</span><b className={`is-${tone}`}>{request.status}</b></header>
          <dl>
            {request.roundNumber !== null && <><dt>发生位置</dt><dd>第 {request.roundNumber} 轮{request.branchTitle ? ` / ${request.branchTitle}` : ""}</dd></>}
            <dt>关联资料</dt><dd>{reviewFiles.length} 份</dd>
          </dl>
          <ol>
            <li><span><IconGitCommit aria-hidden="true" /></span><div><b>{request.kind === "gap" ? "Agent 未完成" : "Agent 提出"}</b><p>{request.kind === "proposal" ? "形成一条待确认的下一步建议" : request.kind === "gap" ? "本轮没有交付可定位的证据，只停止受影响分支" : "形成一条待复核发现"}</p></div></li>
            <li><span><IconShieldCheck aria-hidden="true" /></span><div><b>服务端记录</b><p>{request.serverFact}</p></div></li>
            <li className="is-current"><span><IconEye aria-hidden="true" /></span><div><b>{request.kind === "gap" ? "选择恢复方式" : "等待你核对"}</b><p>{request.kind === "gap" ? "你不需要修改源文件；可让 Agent 重新查找依据。" : "对照右侧原始资料，判断 Agent 描述是否成立。"}</p></div></li>
          </ol>
          <footer><IconAlertTriangle aria-hidden="true" /><p>{request.boundary}</p></footer>
        </aside>}
        <main className="evidence-review-main">
          {request.kind === "finding" && !request.review?.requires_human_decision && <section className="source-inspection-claim"><h3>{request.factSummary || request.title}</h3>{request.impact && <p>{request.impact}</p>}</section>}
          {request.kind === "proposal" && <section className="source-inspection-claim"><h3>完成后的可选扩展</h3><p>{request.detail}</p><p>{request.serverFact}</p><p>{request.boundary}</p></section>}
          {request.kind !== "gap" && request.kind !== "proposal" && (request.kind !== "finding" || request.review?.requires_human_decision) && !isDirectRetryResolution && <section className={`evidence-review-claim${isAmbiguousResolution ? " is-ambiguous" : ""}`} aria-labelledby="review-summary-title">
            <header><span>{isAmbiguousResolution ? "下一步只做 1 件事" : "问题处置单"}</span><h3 id="review-summary-title">{isAmbiguousResolution ? `从 ${request.resolution?.candidates.length ?? 0} 个真实位置中选 1 个` : "先看事实，再看影响，最后决定下一步"}</h3></header>
            {isAmbiguousResolution ? <ol className="review-summary-steps">
              <li><b>1</b><div><span>系统发现</span><strong>同一段原文匹配到多个位置，Agent 不能替你选择。</strong></div></li>
              <li><b>2</b><div><span>影响</span><strong>当前只能确认原文位置，不能因此直接确认结论。</strong></div></li>
              <li className="is-decision"><b>3</b><div><span>你要做什么</span><strong>从下方候选位置中选 1 个真实位置。</strong></div></li>
              <li><b>4</b><div><span>会保留</span><strong>其他成果、已完成分支和历史记录均不回退。</strong></div></li>
              <li><b>5</b><div><span>不会做</span><strong>不会修改文件，也不会执行外部动作。</strong></div></li>
            </ol> : <ol className="review-summary-steps">
              <li><b>1</b><div><span>系统发现</span><strong>{request.factSummary || request.title}</strong></div></li>
              <li><b>2</b><div><span>影响</span><strong>{request.impact || "影响尚未单独结构化，请先核对下方证据后再作判断。"}</strong></div></li>
              <li className={request.review?.requires_human_decision ? "is-decision" : ""}><b>3</b><div><span>你要做什么</span><strong>{request.review?.requires_human_decision ? "选择一个处理口径，Agent 不会替你决定。" : request.review ? "无需业务裁决，但结果仍需人工复核。" : "这是旧结果，尚未生成结构化处置选项。"}</strong></div></li>
              <li><b>4</b><div><span>会保留</span><strong>已完成分支、现有发现和已有成果版本均不回退。</strong></div></li>
              <li><b>5</b><div><span>不会做</span><strong>不会修改原文件，也不会执行外部动作。</strong></div></li>
            </ol>}
            <details><summary>查看 Agent 的完整说明</summary><p>{request.detail}</p></details>
          </section>}
          {request.kind === "gap" && request.gapRecovery && <section className="evidence-gap-recovery" aria-labelledby="gap-recovery-title">
            <header><div><span>{request.gapRecovery.mode === "inspect_only" ? "当前只能查看" : "下一步只做 1 件事"}</span><h3 id="gap-recovery-title">{request.gapRecovery.mode === "inspect_only" ? "查看停下原因，暂不启动新调用" : request.gapRecovery.mode === "new_run" ? "在原任务内续办此分支" : "让 Agent 重新查找依据"}</h3><p>{request.gapRecovery.mode === "inspect_only" ? "当前状态没有可证明的原地恢复入口。" : request.gapRecovery.mode === "new_run" ? "本段执行已结束。继续会在同一任务内开启一段处理，只核对选中的分支，旧成果保留。" : "不需要修改文件，也不需要填写内容。只有你点击后，Agent 才会继续查找依据。"}</p></div><b>{request.gapRecovery.mode === "inspect_only" ? "仅查看" : "推荐"}</b></header>
            <footer>{request.gapRecovery.mode !== "inspect_only" && <button type="button" className="is-primary" onClick={() => void recoverGap()} disabled={readOnly || controlBusy !== null || starting}><IconRefresh aria-hidden="true" />{starting || controlBusy ? "正在提交" : request.gapRecovery.mode === "new_run" ? "只续办此分支" : "让 Agent 重新查找依据"}</button>}<button type="button" onClick={() => void deferAndClose()} disabled={controlBusy !== null || starting}>暂不处理此分支</button></footer>
            {request.gapRecovery.mode !== "inspect_only" && <details className="gap-extra-hint"><summary>我有额外线索</summary><label className="decision-feedback"><span>给 Agent 的线索（可选）</span><textarea value={decisionFeedback} onChange={(event) => setDecisionFeedback(event.target.value)} placeholder="例如：优先检查 F07、版本号和测试日期" /></label></details>}
          </section>}
          {isDirectRetryResolution && request.resolution && <section className="evidence-gap-recovery" aria-labelledby="resolution-retry-title">
            <header><div><span>下一步只做 1 件事</span><h3 id="resolution-retry-title">让 Agent 重新查找依据</h3><p>不需要修改文件，也不需要填写内容。只有你点击后，Agent 才会继续查找依据。</p></div><b>推荐</b></header>
            <footer><button type="button" className="is-primary" disabled={readOnly || controlBusy !== null} onClick={() => void retryUnavailable()}><IconRefresh aria-hidden="true" />让 Agent 重新查找依据</button><button type="button" onClick={() => void deferAndClose()} disabled={controlBusy !== null}>暂不处理此分支</button></footer>
            <details className="gap-extra-hint"><summary>我有额外线索</summary><label className="decision-feedback"><span>给 Agent 的线索（可选）</span><textarea value={decisionFeedback} onChange={(event) => setDecisionFeedback(event.target.value)} placeholder="例如：同时核对版本号和测试日期" /></label></details>
          </section>}
          <details className={`evidence-workbench-disclosure${request.kind === "gap" || isDirectRetryResolution ? " is-gap" : ""}`} open={request.kind === "gap" || isDirectRetryResolution ? undefined : true}>
            <summary>{request.kind === "gap" || isDirectRetryResolution ? "为什么停下 / 查看相关文件" : "证据与资料"}</summary>
            {request.kind === "gap" && request.gapRecovery && <ol className="gap-recovery-facts">
              <li><b>1</b><span><strong>原本要确认</strong>{request.gapRecovery.branchObjective}</span></li>
              <li><b>2</b><span><strong>Agent 已尝试</strong>{request.gapRecovery.attemptedFileRefs.length} 份文件 · {request.gapRecovery.analysisCalled ? "模型已调用" : "尚未完成模型调用"} · {request.gapRecovery.analysisOutputUsed ? "可核对部分已保留" : "返回内容未采用"}</span></li>
              <li><b>3</b><span><strong>已经保留</strong>{request.gapRecovery.verifiedFileRefs.length} 份已核对来源、其他分支和已有成果版本均不回退。</span></li>
              <li><b>4</b><span><strong>不会发生</strong>不会要求你改源文件，也不会执行外部动作。</span></li>
            </ol>}
            <div className="evidence-review-workbench">
            <div className="evidence-review-index">
              {request.kind === "resolution" && request.resolution?.status !== "rejected" && request.resolution?.candidates.length ? <section className="evidence-review-pinpoint" aria-labelledby="evidence-pinpoint-title">
                <header><div><span>候选原文对照</span><h3 id="evidence-pinpoint-title">先比较真实位置，再选择要恢复的候选</h3><p className="evidence-revision-note">{evidenceRevisionLabel(request.resolution.source_revision || request.resolution.candidates[0]?.source_revision)} · 候选不会自动替你选择</p></div><b>{request.resolution.candidates.length} 个候选</b></header>
                <div className="evidence-anchor-map resolution-candidate-map">
                  {request.resolution.candidates.map((candidate, index) => {
                    const file = files.find((item) => item.file_ref === candidate.file_ref);
                    const anchorIndex = reviewAnchors.findIndex((anchor) => anchor.file_ref === candidate.file_ref && anchor.start === candidate.start && anchor.end === candidate.end && anchor.excerpt === candidate.excerpt);
                    const active = anchorIndex === activeAnchorIndex;
                    const selected = selectedCandidateId === candidate.candidate_id;
                    const difference = candidate.context_before || candidate.context_after
                      ? `上下文：${[candidate.context_before, candidate.context_after].filter(Boolean).join(" … ")}`
                      : `区别依据：${file?.display_label ?? "文件"} · ${evidenceLocationLabel(candidate, file)}`;
                    return <button
                      type="button"
                      key={candidate.candidate_id}
                      className={`evidence-anchor-item is-${request.resolution?.role ?? "context"}${active ? " is-active" : ""}${selected ? " is-chosen" : ""}`}
                      onClick={() => { if (anchorIndex >= 0) selectAnchor(anchorIndex); else { setActiveAnchorIndex(-1); setSelectedFileRef(candidate.file_ref); } setSelectedCandidateId(candidate.candidate_id); }}
                      aria-label={`选择候选原文 ${index + 1}：${file?.display_label ?? "允许范围内文件"} ${evidenceLocationLabel(candidate, file)}`}
                    >
                      <b>{selected ? <IconCheck aria-hidden="true" /> : index + 1}</b>
                      <span><small>{resolutionStatusLabel(request.resolution?.status ?? "ambiguous")} · 候选 {index + 1} · {evidenceLocatorLabel(candidate.locator_kind)}</small><strong>{file?.display_label ?? "允许范围内文件"} · {evidenceLocationLabel(candidate, file)}</strong><em>{evidenceRevisionLabel(candidate.source_revision || request.resolution?.source_revision)}</em><q>{candidate.excerpt}</q><small className="evidence-candidate-difference">{difference}</small></span>
                    </button>;
                  })}
                </div>
                {isAmbiguousResolution && <div className="resolution-choice-action" role="status"><span>{selectedCandidateId ? "已选 1 个位置。确认后只继续受影响部分，其他成果不变。" : `请先从上方 ${request.resolution?.candidates.length ?? 0} 个位置中选 1 个。`}</span><button type="button" className="is-primary" disabled={readOnly || !selectedCandidateId || controlBusy !== null} onClick={() => void resolveEvidence()}><IconPlayerPlay aria-hidden="true" />确认位置并继续</button></div>}
              </section> : reviewAnchors.length > 0 ? <section className="evidence-review-pinpoint" aria-labelledby="evidence-pinpoint-title">
                <header><div><span>证据定位</span><h3 id="evidence-pinpoint-title">选择一条，右侧打开真实文件并高亮对应位置</h3></div><b>{reviewAnchors.length} 处</b></header>
                <div className="evidence-anchor-map">
                  {reviewAnchors.map((anchor, index) => {
                    const file = files.find((item) => item.file_ref === anchor.file_ref);
                    return <button type="button" key={`${anchor.file_ref}:${anchor.locator_kind}:${anchor.start}:${anchor.end}:${index}`} className={`evidence-anchor-item is-${anchor.role}${index === activeAnchorIndex ? " is-active" : ""}`} onClick={() => selectAnchor(index)} aria-label={`定位证据 ${index + 1}：${anchor.label}`}>
                      <b>{index + 1}</b><span><small>{EVIDENCE_ROLE_LABELS[anchor.role]}</small><strong>{anchor.label}</strong><em>来自 {file?.display_label ?? "允许范围内文件"} · {evidenceLocationLabel(anchor, file)} · 服务端逐字匹配</em><q>{anchor.excerpt}</q></span>
                    </button>;
                  })}
                </div>
              </section> : <div className="evidence-review-unlocated"><IconAlertTriangle aria-hidden="true" /><p><b>{request.kind === "gap" ? "这里没有高亮，不是让你猜哪一行" : "当前只能定位到文件，不能定位到具体原文"}</b><span>{request.kind === "gap" ? "Agent 本轮没有交付可唯一定位的引用。源文件没有被判错，你也不需要代替 Agent 在文件中找答案。" : request.kind === "finding" ? "这是旧结果或服务端没有找到唯一片段；系统不会伪造行号或高亮。" : "该记录没有逐段证据锚点，请按关联文件或下一轮候选范围核对。"}</span></p></div>}
              <section className="evidence-review-source" aria-label="相关资料">
                <header><div><span>关联文件</span><h3>{reviewAnchors.length ? "每处证据都来自下列真实文件" : "点击文件查看完整内容"}</h3></div><b>{reviewFiles.length} 份</b></header>
                {reviewFiles.length > 0 ? <div className="evidence-review-files">{reviewFiles.map((file) => { const anchorCount = reviewAnchors.filter((anchor) => anchor.file_ref === file.file_ref).length; return <button type="button" key={file.file_ref} className={file.file_ref === selectedFileRef ? "is-active" : ""} onClick={() => selectFile(file.file_ref)}><IconFile aria-hidden="true" /><span><b>{file.display_label}</b><small>{file.display_path}{anchorCount ? ` · ${anchorCount} 处定位` : ""}</small></span></button>; })}</div> : <p className="evidence-review-no-source">当前服务端事实没有提供可打开的关联文件。系统不会用静态示例补齐。</p>}
              </section>
            </div>
            <section className="evidence-review-preview" aria-label="资料原文预览">
              {activeAnchor && selectedFile && <div className="active-evidence-callout"><span>正在核对第 {activeAnchorIndex + 1} 处</span><b>{selectedFile.display_label} · {evidenceLocationLabel(activeAnchor, selectedFile)}</b><q>{activeAnchor.excerpt}</q><small>下方黄色区域是这段内容在文件预览中的实际位置。</small></div>}
              {request.kind === "gap" && selectedFile && !activeAnchor && <div className="gap-preview-callout"><span>本轮尝试过的文件</span><b>{selectedFile.display_label}</b><small>下方展示原始内容，但不会高亮：服务端尚未收到可唯一定位的逐字引用。</small></div>}
              <FilePreview preview={preview} file={selectedFile} loading={previewLoading} error={previewError} anchor={activeAnchor} />
              {selectedFile && <button type="button" className="evidence-review-open-workspace" onClick={async () => { await deferAndClose(); onOpenFile(selectedFile); }}><IconArrowRight aria-hidden="true" />回到资料库中打开</button>}
            </section>
            </div>
          </details>
          {request.decisionRecord && <section className="decision-record-receipt" role="status">
            <IconCircleCheck aria-hidden="true" />
            <div><span>人工决定已记录 · 当前任务版本</span><b>{request.decisionRecord.action === "accept" ? "已接受" : request.decisionRecord.action === "decline" ? "已否决" : request.decisionRecord.action === "cancel" ? "已取消" : "已暂缓"}</b><p>这次处理不会修改原文件，也不会执行外部动作。</p></div>
          </section>}
          {request.kind === "resolution" && request.resolution ? <details className={`resolution-audit-details${isAmbiguousResolution || isDirectRetryResolution ? " is-collapsed" : ""}`} open={isAmbiguousResolution || isDirectRetryResolution ? undefined : true}>
            <summary>{isAmbiguousResolution || isDirectRetryResolution ? "查看技术回执与其他处理方式" : "证据定位处理"}</summary>
            <section className="evidence-resolution-decision" aria-labelledby="resolution-decision-title">
            <header><div><span>证据定位状态</span><h3 id="resolution-decision-title">{request.resolution.status === "ambiguous" ? `${request.resolution.candidates.length} 个位置都匹配，需要你选择` : `${resolutionStatusLabel(request.resolution.status)}，需要决定恢复方式`}</h3><p>{request.resolution.reason}</p></div><b>{request.resolution.status === "ambiguous" ? `${request.resolution.candidates.length} 个候选` : resolutionStatusLabel(request.resolution.status)}</b></header>
            {request.decisionRequest && <p className="decision-request-meta">服务端已保留本次待决，并将选择限定在下方真实候选范围内。</p>}
            <ol className="resolution-impact-list">
              <li><b>1</b><span><strong>只影响哪里</strong>{request.branchTitle || "当前待处理分支"}</span></li>
              <li><b>2</b><span><strong>已经保留什么</strong>已完成分支、可核对发现和已有成果版本均不回退。</span></li>
              <li><b>3</b><span><strong>继续后做什么</strong>{request.resolution.status === "ambiguous" ? "确认后只继续受影响部分，其他成果不变。" : "让 Agent 重新查找依据；仍找不到就保留缺口。"}</span></li>
              <li><b>4</b><span><strong>不会发生什么</strong>不会改原文件，不会调用外部业务系统。</span></li>
            </ol>
            {request.resolution.status === "ambiguous" && <p className="resolution-choice-status">{selectedCandidateId ? "已选择一个真实位置；请再确认是否从这里继续。" : "请先在上方候选原文中选择一个位置。"}</p>}
            <label className="decision-feedback"><span>{sourceHintMode ? "补充来源线索（可选，不要填写内部路径）" : "补充给这一项的说明（可选）"}</span><textarea value={decisionFeedback} onChange={(event) => setDecisionFeedback(event.target.value)} placeholder={sourceHintMode ? "例如：优先查找与 F07 同一版本的兼容测试记录" : "例如：同时核对版本号和测试日期，不要只比较结论字段"} /></label>
            <footer>
              <div className="resolution-secondary-actions">
                <button type="button" onClick={() => void deferAndClose()} disabled={controlBusy !== null}>保留现有结果，稍后处理</button>
                <button type="button" onClick={() => setSourceHintMode(true)} disabled={readOnly || controlBusy !== null || sourceHintMode}>补充来源</button>
                <button type="button" onClick={() => void cancelDecision()} disabled={readOnly || controlBusy !== null}>取消这次待决</button>
                <button type="button" onClick={async () => { if (!readOnly && await onControl("stop")) onClose(); }} disabled={readOnly || controlBusy !== null}><IconPlayerStop aria-hidden="true" />结束并保留</button>
              </div>
              {!isAmbiguousResolution && !isDirectRetryResolution && <button type="button" className="is-primary" disabled={readOnly || controlBusy !== null} onClick={() => void retryUnavailable()}><IconRefresh aria-hidden="true" />让 Agent 重新查找依据</button>}
            </footer>
            </section>
          </details> : null}
          {readOnly && <p className="read-only-banner" role="status"><IconEye aria-hidden="true" />历史 Run 只读查看；此页不记录暂缓、决策、恢复或新任务操作。</p>}
          {request.review?.requires_human_decision ? <section className="evidence-review-decision" aria-labelledby="review-decision-title">
            <header><div><span>需要你决断</span><h3 id="review-decision-title">{request.review.question}</h3><p>{request.review.why_human}</p></div><b>后续尚未执行</b></header>
            <div className="decision-options" role="radiogroup" aria-label="处理口径">
              {request.review.options.map((option) => <label key={option.option_id} className={selectedOptionId === option.option_id ? "is-selected" : ""}>
                <input type="radio" name="finding-decision" value={option.option_id} checked={selectedOptionId === option.option_id} onChange={() => setSelectedOptionId(option.option_id)} />
                <b>{option.option_id}</b>
                <span><strong>{option.label}{showRecommendation && request.review?.recommended_option_id === option.option_id ? " · Agent 推荐" : ""}</strong><small>{option.meaning}</small><em>确认后：{option.agent_next_step}</em><small className="decision-option-impact">影响 {option.affected_branch_ids.length || request.affectedBranchIds.length || 1} 个工作分支 · 需要 {option.required_file_refs.length || request.fileRefs.length} 份来源 · 预计最多 {Math.max(1, option.estimated_additional_rounds)} 轮 · 外部动作：无</small></span>
              </label>)}
            </div>
            {request.review.recommended_option_id && !showRecommendation && <div className="decision-recommendation-gate"><span><b>先形成你的判断</b><small>为避免 Agent 的解释先影响你的选择，推荐项默认隐藏。</small></span><button type="button" disabled={!selectedOptionId} onClick={() => setShowRecommendation(true)}><IconEye aria-hidden="true" />{selectedOptionId ? "对照 Agent 建议" : "先选择一个口径"}</button></div>}
            {request.review.recommended_option_id && showRecommendation && <p className="decision-reason"><b>Agent 推荐 {request.review.recommended_option_id}</b>{request.review.recommendation_reason}{selectedOptionId && selectedOptionId !== request.review.recommended_option_id ? ` 你的选择是 ${selectedOptionId}，系统不会替你改选。` : ""}</p>}
            <label className="decision-feedback"><span>补充给 Agent 的反馈（可选）</span><textarea value={decisionFeedback} onChange={(event) => setDecisionFeedback(event.target.value)} placeholder="例如：先以 PRD 为准，但把兼容测试的代码版本也核对清楚" /></label>
            <footer><div><IconShieldCheck aria-hidden="true" /><span><b>{request.review.after_confirmation}</b><small>决定会先写入当前 Run 的版本化回执；接受后才启动新的只读 Control Loop。</small></span></div><div className="decision-footer-actions"><button type="button" onClick={() => void deferAndClose()} disabled={controlBusy !== null}>暂缓处理</button><button type="button" onClick={() => void cancelDecision()} disabled={readOnly || controlBusy !== null}>取消这次待决</button><button type="button" onClick={() => void declineFinding()} disabled={readOnly || controlBusy !== null}>否决这条发现</button><button type="button" className="is-primary" disabled={readOnly || !selectedOption || starting || controlBusy !== null} onClick={() => void startDecisionTask()}><IconPlayerPlay aria-hidden="true" />{starting || controlBusy === "decision" ? "正在记录" : "接受并交给 Agent"}</button></div></footer>
          </section> : null}
        </main>
      </div>
    </section>
  </div>;
}

export function HarnessWorkbench({ onActivityChange, capabilitiesOnly = false, activityOpen = false, onToggleActivity }: { onActivityChange?: (state: HarnessActivityState | null) => void; capabilitiesOnly?: boolean; activityOpen?: boolean; onToggleActivity?: () => void }) {
  const [workspace, setWorkspace] = useState<HarnessWorkspace | null>(null);
  const [activeFileRef, setActiveFileRef] = useState("");
  const [preview, setPreview] = useState<HarnessPreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [previewAnchor, setPreviewAnchor] = useState<EvidenceAnchor | null>(null);
  const [previewRequested, setPreviewRequested] = useState(false);
  const previewSurfaceRef = useRef<HTMLDivElement>(null);
  const [instruction, setInstruction] = useState("");
  const [outputPreference, setOutputPreference] = useState<OutputPreference>("auto");
  const [maxRounds, setMaxRounds] = useState(12);
  const [maxFilesPerRound, setMaxFilesPerRound] = useState(16);
  const [maxModelCalls, setMaxModelCalls] = useState(30);
  const [deadlineSeconds, setDeadlineSeconds] = useState(7200);
  const [fileSearch, setFileSearch] = useState("");
  const [fileTypeFilter, setFileTypeFilter] = useState<FileTypeFilter>("ALL");
  const [expandedFolderPaths, setExpandedFolderPaths] = useState<Set<string>>(() => new Set());
  const [filterCollapsedPaths, setFilterCollapsedPaths] = useState<Set<string>>(() => new Set());
  const [reviewRequest, setReviewRequest] = useState<EvidenceReviewRequest | null>(null);
  const [view, setView] = useState<WorkspaceView>("loop");
  const [space, setSpace] = useState<WorkbenchSpace>("solo");
  const [actionNavigationLocked, setActionNavigationLocked] = useState(false);
  const [batchNavigationLocked, setBatchNavigationLocked] = useState(false);
  const [focusNode, setFocusNode] = useState<string | null>(null);
  const [steerRequest, setSteerRequest] = useState<SteerRequest | null>(null);
  // Supplements submitted while the task is still running: they join the same task tree once it settles.
  const [queuedSupplies, setQueuedSupplies] = useState<{ id: string; taskId: string; instruction: string; subject: string; label: string }[]>([]);
  const queueFiringRef = useRef(false);
  const officeActionRef = useRef<HTMLDivElement | null>(null);
  const [minutesSeed, setMinutesSeed] = useState<MinutesSeed | null>(null);
  const [batchGeneration, setBatchGeneration] = useState(0);
  const [batchHasTasks, setBatchHasTasks] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const spaceDrafts = useRef<Partial<Record<WorkbenchSpace, string>>>({});
  const [filesExpanded, setFilesExpanded] = useState<boolean | null>(null);
  const filesVisible = filesExpanded ?? view === "data";
  const [run, setRun] = useState<HarnessRun | null>(null);
  const [sessionRuns, setSessionRuns] = useState<HarnessRun[]>([]);
  const [sessionsOpen, setSessionsOpen] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [newTaskDraft, setNewTaskDraft] = useState(false);
  const [actionHost, setActionHost] = useState<HTMLElement | null>(null);
  const [selectedRunCurrent, setSelectedRunCurrent] = useState<boolean | null>(null);
  const [adaptiveWorkbenchOpen, setAdaptiveWorkbenchOpen] = useState(false);
  const [taskPointer, setTaskPointer] = useState<TaskPointer | null>(null);
  const [taskPointerError, setTaskPointerError] = useState("");
  const [workspaceStatus, setWorkspaceStatus] = useState<WorkspaceStatus>("checking");
  const [workspaceError, setWorkspaceError] = useState("");
  const [starting, setStarting] = useState(false);
  const [controlBusy, setControlBusy] = useState<LoopCommand | null>(null);
  const [error, setError] = useState("");
  const [connection, setConnection] = useState<ConnectionState>("connecting");
  const eventSourceRef = useRef<EventSource | null>(null);
  const reconnectTimerRef = useRef<number | undefined>(undefined);
  const requestRef = useRef(0);
  const previewRequestRef = useRef(0);
  const generationRef = useRef(0);
  const historyRequestRef = useRef(0);
  const runRef = useRef<HarnessRun | null>(null);
  const newTaskDraftRef = useRef(false);
  const instructionInputRef = useRef<HTMLTextAreaElement>(null);
  const lastSequenceRef = useRef(0);
  const startCommandRef = useRef<{ signature: string; key: string } | null>(null);
  const continuationCommandRef = useRef<{ signature: string; key: string } | null>(null);
  const [continuationUnknown, setContinuationUnknown] = useState(false);
  const controlCommandRef = useRef<{ signature: string; key: string } | null>(null);
  const restoreAttemptedRef = useRef(false);
  const taskFetchKeyRef = useRef<string | null>(null);

  const allFiles = useMemo(() => workspace?.folders.flatMap((folder) => folder.files) ?? [], [workspace]);
  const completeCatalog = workspaceStatus === "online" && workspace?.file_count === allFiles.length ? allFiles : undefined;
  const activeFile = allFiles.find((file) => file.file_ref === activeFileRef) ?? null;
  const availableFileTypes = useMemo(() => {
    return Array.from(new Set(allFiles.map((file) => file.extension))).sort((left, right) => left.localeCompare(right));
  }, [allFiles]);
  const workspaceTree = useMemo(() => workspace ? buildWorkspaceTree(workspace) : [], [workspace]);
  const filteredWorkspaceTree = useMemo(() => workspaceTree
    .map((folder) => filterWorkspaceTree(folder, fileSearch, fileTypeFilter))
    .filter((folder): folder is WorkspaceTreeFolder => folder !== null), [workspaceTree, fileSearch, fileTypeFilter]);
  const visibleFileCount = useMemo(() => filteredWorkspaceTree.reduce((total, folder) => total + treeFileCount(folder), 0), [filteredWorkspaceTree]);
  const sessionTaskCount = useMemo(() => new Set(sessionRuns.map((item) => item.task_id)).size, [sessionRuns]);
  useEffect(() => {
    if (space !== "team") return;
    const timer = window.setInterval(() => { void loadSessionRuns(true); }, 3000);
    return () => window.clearInterval(timer);
  }, [space]);
  const forceTreeExpanded = Boolean(fileSearch.trim() || fileTypeFilter !== "ALL");

  function closeTransport() {
    eventSourceRef.current?.close();
    eventSourceRef.current = null;
    window.clearTimeout(reconnectTimerRef.current);
    reconnectTimerRef.current = undefined;
  }

  function beginNewTask() {
    if (continuationUnknown) {
      setError("后续分支回执未确认，请先用相同操作重试。");
      return;
    }
    closeTransport();
    generationRef.current += 1;
    runRef.current = null;
    newTaskDraftRef.current = true;
    lastSequenceRef.current = 0;
    startCommandRef.current = null;
    controlCommandRef.current = null;
    taskFetchKeyRef.current = null;
    window.sessionStorage.removeItem(RUN_SESSION_KEY);
    window.sessionStorage.setItem(NEW_TASK_DRAFT_SESSION_KEY, "1");
    setRun(null);
    setTaskPointer(null);
    setTaskPointerError("");
    setSelectedRunCurrent(null);
    setReviewRequest(null);
    setAdaptiveWorkbenchOpen(false);
    setPreviewRequested(false);
    setSessionsOpen(false);
    setInstruction("");
    setOutputPreference("auto");
    setControlBusy(null);
    setStarting(false);
    setView("data");
    setFilesExpanded(null);
    setError("");
    setConnection("available");
    setNewTaskDraft(true);
    window.requestAnimationFrame(() => instructionInputRef.current?.focus());
  }

  function chooseTaskMode(actionMode: boolean) {
    if (runRef.current || (view === "actions") === actionMode) return;
    generationRef.current += 1;
    setView(actionMode ? "actions" : "data");
    setSpace(actionMode ? "copilot" : "solo");
  }

  function selectSpace(next: WorkbenchSpace) {
    if (starting || controlBusy || actionNavigationLocked || next === space) return;
    if (!run) spaceDrafts.current[space] = instruction;
    beginNewTask();
    setSpace(next);
    setInstruction(spaceDrafts.current[next] ?? "");
    setView(next === "copilot" ? "actions" : "loop");
  }

  function openMinutesBatch(seed: Omit<MinutesSeed, "id">) {
    setBatchGeneration(value => value + 1);
    setBatchHasTasks(false);
    setMinutesSeed({ ...seed, id: Date.now() });
    selectSpace("team");
  }

  function newSpaceTask() {
    if (actionNavigationLocked) return;
    if (space === "team") { setBatchGeneration(value => value + 1); setBatchHasTasks(false); setMinutesSeed(null); }
    beginNewTask();
    setView(space === "copilot" ? "actions" : "loop");
  }

  function applySnapshot(snapshot: HarnessRun, generation: number) {
    if (generation !== generationRef.current) return false;
    const current = runRef.current;
    const switchedRun = Boolean(current && current.run_id !== snapshot.run_id);
    // Versions and event sequences are scoped to a Run. A continuation creates
    // a child Run whose counters legitimately restart at 1; only enforce
    // monotonicity while applying snapshots within the same Run.
    if (!switchedRun && (snapshot.last_event_sequence < lastSequenceRef.current || (current && snapshot.version < current.version))) return false;
    runRef.current = snapshot;
    setSessionRuns((currentSessions) => {
      const index = currentSessions.findIndex((item) => item.run_id === snapshot.run_id);
      if (index >= 0) {
        const next = [...currentSessions];
        next[index] = snapshot;
        return next;
      }
      return [snapshot, ...currentSessions].slice(0, 20);
    });
    lastSequenceRef.current = switchedRun ? snapshot.last_event_sequence : Math.max(lastSequenceRef.current, snapshot.last_event_sequence);
    window.sessionStorage.setItem(RUN_SESSION_KEY, snapshot.run_id);
    window.sessionStorage.removeItem(NEW_TASK_DRAFT_SESSION_KEY);
    newTaskDraftRef.current = false;
    setNewTaskDraft(false);
    setRun(snapshot);
    const taskFetchKey = `${snapshot.task_id}:${snapshot.run_id}:${snapshot.task_version}`;
    if (taskFetchKeyRef.current !== taskFetchKey) {
      setTaskPointerError("");
      refreshTaskPointer(snapshot.task_id, generation, snapshot.run_id, snapshot.task_version);
    }
    if (snapshot.events.length && selectedRunCurrent !== false) setConnection(TERMINAL_STATUSES.has(snapshot.status) ? "available" : "live");
    return true;
  }

  async function refreshRun(runId: string, generation: number) {
    const response = await fetch(`${API_BASE}/v1/harness/runs/${encodeURIComponent(runId)}`, { headers: HEADERS });
    if (!response.ok) throw new Error("无法读取最新任务状态");
    const snapshot = normalizeRun(await response.json());
    if (!snapshot) throw new Error("任务状态格式无效");
    return applySnapshot(snapshot, generation) ? snapshot : runRef.current;
  }

  function refreshTaskPointer(taskId: string, generation: number, runId: string, taskVersion: number, force = false) {
    const taskFetchKey = `${taskId}:${runId}:${taskVersion}`;
    if (!force && taskFetchKeyRef.current === taskFetchKey) return;
    taskFetchKeyRef.current = taskFetchKey;
    const clearFailedTaskFetch = () => {
      if (generation !== generationRef.current || taskFetchKeyRef.current !== taskFetchKey) return;
      if (taskFetchKeyRef.current === taskFetchKey) taskFetchKeyRef.current = null;
      setSelectedRunCurrent(null);
      if (generation === generationRef.current) setTaskPointerError("任务台账暂时无法读取，请重试");
    };
    void fetch(`${API_BASE}/v1/harness/tasks/${encodeURIComponent(taskId)}`, { headers: HEADERS })
      .then((response) => {
        if (!response.ok) {
          clearFailedTaskFetch();
          return null;
        }
        return response.json().catch(() => {
          clearFailedTaskFetch();
          return null;
        });
      })
      .then((payload) => {
        if (generation !== generationRef.current || taskFetchKeyRef.current !== taskFetchKey) return;
        if (!payload || typeof payload !== "object") {
          clearFailedTaskFetch();
          return;
        }
        const raw = payload as Record<string, unknown>;
        const currentRunId = asText(raw.current_run_id);
        if (!currentRunId) {
          clearFailedTaskFetch();
          return;
        }
        const returnedTaskId = asText(raw.task_id);
        if (returnedTaskId !== taskId) {
          clearFailedTaskFetch();
          return;
        }
        const lineage = Array.isArray(raw.lineage)
          ? raw.lineage.filter((item): item is Record<string, unknown> => Boolean(item && typeof item === "object"))
            .map((item) => ({
              run_id: asText(item.run_id),
              run_sequence: asNumber(item.run_sequence, 1),
              parent_run_id: asText(item.parent_run_id) || null,
              status: asText(item.status, "unknown"),
              instruction: asText(item.instruction),
            })).filter((item) => item.run_id)
          : [];
        setTaskPointer({
          task_id: asText(raw.task_id, taskId),
          goal: asText(raw.goal),
          task_version: asNumber(raw.task_version, 1),
          current_run_id: currentRunId,
          run_sequence: asNumber(raw.run_sequence, 1),
          parent_run_id: asText(raw.parent_run_id) || null,
          current_artifact_id: asText(raw.current_artifact_id) || null,
          current_artifact_version: typeof raw.current_artifact_version === "number" ? raw.current_artifact_version : null,
          current_commit_id: asText(raw.current_commit_id) || null,
          lineage,
        });
        setSelectedRunCurrent(currentRunId === runId);
        setTaskPointerError("");
        const current = runRef.current;
        if (current?.run_id === runId && current.office_action) {
          if (currentRunId !== runId || TERMINAL_STATUSES.has(current.status)) closeTransport();
          else if (!eventSourceRef.current) connectEvents(runId, generation, current.last_event_sequence);
        }
      })
      .catch(clearFailedTaskFetch);
  }

  function connectEvents(runId: string, generation: number, after: number) {
    closeTransport();
    if (generation !== generationRef.current) return;
    setConnection("connecting");
    const source = new EventSource(`${API_BASE}/v1/harness/runs/${encodeURIComponent(runId)}/events?after=${after}`);
    eventSourceRef.current = source;
    source.onopen = () => { if (generation === generationRef.current) setConnection("live"); };
    for (const eventName of NAMED_EVENTS) {
      source.addEventListener(eventName, () => {
        if (generation !== generationRef.current) return;
        void refreshRun(runId, generation).then((snapshot) => {
          if (snapshot && (TERMINAL_EVENTS.has(eventName) || TERMINAL_STATUSES.has(snapshot.status))) {
            closeTransport();
            setConnection("available");
          }
        }).catch(() => setConnection("reconnecting"));
      });
    }
    source.onerror = () => {
      source.close();
      if (eventSourceRef.current === source) eventSourceRef.current = null;
      if (generation !== generationRef.current || TERMINAL_STATUSES.has(runRef.current?.status ?? "")) return;
      setConnection("reconnecting");
      reconnectTimerRef.current = window.setTimeout(async () => {
        try {
          const snapshot = await refreshRun(runId, generation);
          if (snapshot && !TERMINAL_STATUSES.has(snapshot.status)) connectEvents(runId, generation, snapshot.last_event_sequence);
          else setConnection("available");
        } catch {
          if (generation === generationRef.current) connectEvents(runId, generation, lastSequenceRef.current);
        }
      }, 800);
    };
  }

  async function loadWorkspace() {
    const requestId = ++requestRef.current;
    setWorkspaceStatus("checking"); setWorkspaceError(""); setConnection("connecting");
    try {
      const response = await fetchWithTimeout(`${API_BASE}/v1/harness/workspace`, { headers: HEADERS });
      if (!response.ok) throw new Error(response.status === 503 ? "办公资料库完整性校验未通过" : "办公资料库暂时无法读取");
      const normalized = normalizeWorkspace(await response.json());
      if (!normalized || normalized.file_count !== normalized.folders.reduce((total, folder) => total + folder.files.length, 0)) throw new Error("办公资料库返回内容不完整");
      if (requestId !== requestRef.current) return;
      setWorkspace(normalized); setWorkspaceStatus("online"); setConnection("available");
      const firstFolder = normalized.folders.find((folder) => folder.files.length > 0);
      const firstFile = firstFolder?.files[0];
      setActiveFileRef((current) => current || firstFile?.file_ref || "");
      if (firstFile) setExpandedFolderPaths((current) => current.size ? current : new Set(fileAncestorPaths(firstFile)));
    } catch (caught) {
      if (requestId !== requestRef.current) return;
      const message = caught instanceof Error ? caught.message : "办公资料库暂时无法读取";
      setWorkspace(null); setWorkspaceStatus("unavailable"); setWorkspaceError(message); setConnection("offline");
    }
  }

  async function loadSessionRuns(quiet = false) {
    const generation = generationRef.current;
    const requestId = ++historyRequestRef.current;
    if (!quiet) setHistoryLoading(true);
    setHistoryError("");
    try {
      const response = await fetch(`${API_BASE}/v1/harness/runs?limit=20`, { headers: HEADERS });
      if (!response.ok) throw new Error("任务会话历史暂时无法读取");
      const payload = await response.json() as { runs?: unknown[] };
      if (generation !== generationRef.current || requestId !== historyRequestRef.current) return [];
      const runs = Array.isArray(payload.runs)
        ? payload.runs.map(normalizeRun).filter((item): item is HarnessRun => item !== null)
        : [];
      setSessionRuns(current => runs.map(next => {
        const previous = current.find(item => item.run_id === next.run_id);
        return previous && previous.version > next.version ? previous : next;
      }));
      return runs;
    } catch (caught) {
      if (generation !== generationRef.current || requestId !== historyRequestRef.current) return [];
      setHistoryError("任务记录暂时无法读取，请刷新重试。");
      setError(caught instanceof Error ? caught.message : "任务会话历史暂时无法读取");
      return [];
    } finally {
      if (requestId === historyRequestRef.current) setHistoryLoading(false);
    }
  }

  async function openSessionRun(snapshot: HarnessRun) {
    if (continuationUnknown) {
      setError("后续分支回执未确认，请先用相同操作重试。");
      return;
    }
    setPreviewRequested(false);
    const generation = generationRef.current + 1;
    closeTransport();
    generationRef.current = generation;
    runRef.current = null;
    newTaskDraftRef.current = false;
    lastSequenceRef.current = 0;
    window.sessionStorage.removeItem(NEW_TASK_DRAFT_SESSION_KEY);
    setNewTaskDraft(false);
    setSelectedRunCurrent(null);
    setControlBusy(null);
    setStarting(false);
    setRun(null);
    setTaskPointer(null);
    taskFetchKeyRef.current = null;
    setAdaptiveWorkbenchOpen(false);
    setReviewRequest(null);
    setError("");
    try {
      const taskResponse = await fetch(`${API_BASE}/v1/harness/tasks/${encodeURIComponent(snapshot.task_id)}`, { headers: HEADERS });
      if (!taskResponse.ok) throw new Error("任务台账暂时无法确认当前 Run");
      const taskPayload = await taskResponse.json() as Record<string, unknown>;
      if (generation !== generationRef.current) return;
      const currentRunId = asText(taskPayload.current_run_id);
      if (!currentRunId) throw new Error("任务台账缺少当前 Run");
      // One task, one tree: opening any run of a task opens the task as it stands now.
      const response = await fetch(`${API_BASE}/v1/harness/runs/${encodeURIComponent(currentRunId)}`, { headers: HEADERS });
      if (!response.ok) throw new Error("无法读取任务会话");
      const latest = normalizeRun(await response.json());
      if (generation !== generationRef.current) return;
      if (!latest) throw new Error("任务会话回执格式无效");
      const selectedIsCurrent = currentRunId === latest.run_id;
      setSelectedRunCurrent(selectedIsCurrent);
      if (!applySnapshot(latest, generation)) throw new Error("任务会话已更新，请重试");
      setSpace(runSpace(latest));
      setInstruction(latest.instruction);
      setView(latest.office_action ? "actions" : latest.result && TERMINAL_STATUSES.has(latest.status) ? "result" : "loop");
      setSessionsOpen(false);
      if (selectedIsCurrent && !TERMINAL_STATUSES.has(latest.status)) connectEvents(latest.run_id, generation, latest.last_event_sequence);
      else setConnection("available");
    } catch (caught) {
      if (generation !== generationRef.current) return;
      setError(caught instanceof Error ? caught.message : "无法读取任务会话");
    }
  }

  async function restoreLatestRun() {
    if (restoreAttemptedRef.current) return;
    restoreAttemptedRef.current = true;
    let generation = generationRef.current;
    try {
      if (window.sessionStorage.getItem(NEW_TASK_DRAFT_SESSION_KEY) === "1") {
        newTaskDraftRef.current = true;
        setNewTaskDraft(true);
        await loadSessionRuns();
        if (generation !== generationRef.current) return;
        setConnection("available");
        return;
      }
      let snapshot: HarnessRun | null = null;
      const storedRunId = window.sessionStorage.getItem(RUN_SESSION_KEY);
      if (storedRunId) {
        const response = await fetch(`${API_BASE}/v1/harness/runs/${encodeURIComponent(storedRunId)}`, { headers: HEADERS });
        if (generation !== generationRef.current) return;
        if (response.ok) snapshot = normalizeRun(await response.json());
        else if (response.status === 404) window.sessionStorage.removeItem(RUN_SESSION_KEY);
      }
      if (generation !== generationRef.current || newTaskDraftRef.current) return;
      const candidates = await loadSessionRuns();
      if (generation !== generationRef.current || newTaskDraftRef.current) return;
      let currentRunId: string | null = null;
      let taskPointerFailure = false;
      const readTaskCurrent = async (taskId: string) => {
        const response = await fetch(`${API_BASE}/v1/harness/tasks/${encodeURIComponent(taskId)}`, { headers: HEADERS });
        if (!response.ok) throw new Error("任务台账暂时无法确认当前 Run，请重试");
        return asText((await response.json() as Record<string, unknown>).current_run_id);
      };
      if (snapshot) {
        currentRunId = await readTaskCurrent(snapshot.task_id);
        if (generation !== generationRef.current) return;
        if (currentRunId !== snapshot.run_id) snapshot = null;
      }
      if (!snapshot) {
        for (const candidate of candidates) {
          try {
            const candidateCurrentRunId = await readTaskCurrent(candidate.task_id);
            if (generation !== generationRef.current) return;
            if (candidateCurrentRunId === candidate.run_id) {
              snapshot = candidate;
              currentRunId = candidateCurrentRunId;
              break;
            }
          } catch {
            if (generation !== generationRef.current) return;
            // A missing Task pointer is not permission to guess from list order.
            taskPointerFailure = true;
          }
        }
      }
      if (generation !== generationRef.current || newTaskDraftRef.current) return;
      if (!snapshot) {
        if (taskPointerFailure) throw new Error("任务台账暂时无法确认当前 Run，请重试");
        return;
      }
      generation += 1;
      generationRef.current = generation;
      runRef.current = null;
      lastSequenceRef.current = 0;
      setSelectedRunCurrent(currentRunId === snapshot.run_id);
      if (!applySnapshot(snapshot, generation)) return;
      setInstruction(snapshot.instruction);
      setView(snapshot.office_action ? "actions" : snapshot.result && TERMINAL_STATUSES.has(snapshot.status) ? "result" : "loop");
      setSpace(runSpace(snapshot));
      const selectedIsCurrent = currentRunId === snapshot.run_id;
      setSelectedRunCurrent(selectedIsCurrent);
      if (selectedIsCurrent && !TERMINAL_STATUSES.has(snapshot.status)) {
        connectEvents(snapshot.run_id, generation, snapshot.last_event_sequence);
      } else setConnection("available");
    } catch (caught) {
      if (generation !== generationRef.current) return;
      setTaskPointerError(caught instanceof Error ? caught.message : "任务台账暂时无法确认当前 Run，请重试");
      setError(caught instanceof Error ? caught.message : "任务台账暂时无法确认当前 Run，请重试");
      setConnection("available");
    }
  }

  useEffect(() => { void loadWorkspace(); return closeTransport; }, []);

  useEffect(() => { setFilterCollapsedPaths(new Set()); }, [fileSearch, fileTypeFilter]);

  useEffect(() => {
    if (workspaceStatus === "online") void restoreLatestRun();
  }, [workspaceStatus]);

  useEffect(() => {
    if (!activeFileRef) { setPreview(null); return; }
    const requestId = ++previewRequestRef.current;
    setPreviewLoading(true); setPreviewError("");
    void fetch(`${API_BASE}/v1/harness/workspace/files/${encodeURIComponent(activeFileRef)}`, { headers: HEADERS })
      .then(async (response) => {
        if (!response.ok) throw new Error(response.status === 503 ? "文件完整性校验未通过" : "文件预览暂时不可用");
        const normalized = normalizePreview(await response.json());
        if (!normalized) throw new Error("文件预览格式无效");
        if (requestId === previewRequestRef.current) setPreview(normalized);
      })
      .catch((caught) => {
        if (requestId === previewRequestRef.current) {
          setPreview(null); setPreviewError(caught instanceof Error ? caught.message : "文件预览暂时不可用");
        }
      })
      .finally(() => { if (requestId === previewRequestRef.current) setPreviewLoading(false); });
  }, [activeFileRef]);

  useEffect(() => {
    const artifactCheckSummary = summarizeArtifactChecks(run?.workspace_artifacts ?? []);
    onActivityChange?.({
      officeAction: run?.office_action,
      workspaceTitle: workspace?.title ?? "FORTE 公开办公资料库",
      instruction: run?.instruction ?? null,
      runStatus: run?.status ?? null,
      connection,
      planningReceipt: run?.model_receipt ?? null,
      analysisReceipt: run?.analysis_receipt ?? null,
      events: run?.events ?? [],
      resultReady: Boolean(run?.result),
      verifiedEffectReady: Boolean(
        run?.effect_receipts.some((receipt) => receipt.status === "passed")
        && run.workspace_artifacts.length > 0
        && run.workspace_artifacts.every((artifact) => artifact.verifier_status === "passed")
      ),
      passedArtifactChecks: artifactCheckSummary.passed,
      totalArtifactChecks: artifactCheckSummary.total,
      contract: run?.contract ?? null,
      budget: run?.budget ?? null,
      rounds: run?.rounds ?? [],
      currentRound: run?.current_round ?? 0,
      controlState: run?.control_state ?? null,
      brief: run?.brief ?? null,
      error: error || run?.validation_errors[0] || null,
    });
  }, [workspace, run, connection, error, onActivityChange]);

  function openFile(file: HarnessFile, anchor: EvidenceAnchor | null = null) {
    setPreviewRequested(true);
    setPreviewAnchor(anchor);
    setFilesExpanded(true);
    setExpandedFolderPaths((current) => {
      const next = new Set(current);
      for (const path of fileAncestorPaths(file)) next.add(path);
      return next;
    });
    setActiveFileRef(file.file_ref); setView("data");
    requestAnimationFrame(() => {
      previewSurfaceRef.current?.scrollIntoView({ block: "start" });
      previewSurfaceRef.current?.focus({ preventScroll: true });
    });
  }

  function toggleFolder(path: string) {
    if (forceTreeExpanded) {
      setFilterCollapsedPaths((current) => {
        const next = new Set(current);
        if (next.has(path)) next.delete(path);
        else next.add(path);
        return next;
      });
      return;
    }
    setExpandedFolderPaths((current) => {
      const next = new Set(current);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  }

  async function startTask(suggestedInstruction?: string) {
    if (runRef.current) {
      if (!TERMINAL_STATUSES.has(runRef.current.status)) {
        setError("当前分支尚未结束，请先处理待办或结束并保留，再执行后续建议。");
        return false;
      }
      return continueTask(undefined, suggestedInstruction || instruction);
    }
    const taskInstruction = suggestedInstruction?.trim() || instruction.trim();
    if (!workspace || taskInstruction.length < 3) return false;
    if (suggestedInstruction) setInstruction(taskInstruction);
    const signature = JSON.stringify({
      instruction: taskInstruction,
      outputPreference,
      loop: { maxRounds, maxFilesPerRound, maxModelCalls, deadlineSeconds },
    });
    const command = startCommandRef.current?.signature === signature
      ? startCommandRef.current
      : { signature, key: randomKey() };
    startCommandRef.current = command;
    setStarting(true); setError(""); closeTransport();
    const generation = generationRef.current + 1;
    generationRef.current = generation;
    try {
      const response = await fetch(`${API_BASE}/v1/harness/runs`, {
        method: "POST",
        headers: HEADERS,
        body: JSON.stringify({
          workspace_id: workspace.workspace_id,
          idempotency_key: command.key,
          expected_version: 1,
          instruction: taskInstruction,
          ...simulatedBody(),
          ...(outputPreference === "auto" ? {} : { output_preference: outputPreference }),
          loop: {
            max_rounds: maxRounds,
            max_files_per_round: maxFilesPerRound,
            max_model_calls: maxModelCalls,
            deadline_seconds: deadlineSeconds,
          },
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (generation !== generationRef.current) return false;
      if (!response.ok) {
        const detail = (payload as Record<string, unknown>).detail;
        const message = Array.isArray(detail) ? detail.map((item) => asText(item?.msg).replace(/^Value error, /, "")).filter(Boolean).join("；") : asText(detail);
        throw new Error(message || "任务没有启动");
      }
      const snapshot = normalizeRun(payload);
      if (!snapshot || !applySnapshot(snapshot, generation)) throw new Error("任务回执格式无效");
      startCommandRef.current = null;
      setView("loop");
      if (!TERMINAL_STATUSES.has(snapshot.status)) connectEvents(snapshot.run_id, generation, snapshot.last_event_sequence);
      else setConnection("available");
      return true;
    } catch (caught) {
      if (generation !== generationRef.current) return false;
      setError(caught instanceof Error ? caught.message : "任务没有启动");
      setConnection("available");
      return false;
    } finally { if (generation === generationRef.current) setStarting(false); }
  }

  async function continueTask(branchId?: string, instructionOverride?: string) {
    const current = runRef.current;
    const generation = generationRef.current;
    if (!current || selectedRunCurrent !== true || !workspace || !TERMINAL_STATUSES.has(current.status)) return false;
    const signature = JSON.stringify({ runId: current.run_id, version: current.version, taskVersion: current.task_version, branchId, instructionOverride });
    if (continuationUnknown && continuationCommandRef.current?.signature !== signature) {
      setError("上一条后续分支的回执尚未确认，请先重试原操作。");
      return false;
    }
    const command = continuationCommandRef.current?.signature === signature ? continuationCommandRef.current : { signature, key: `continue-${randomKey()}` };
    continuationCommandRef.current = command;
    setStarting(true); setError("");
    // Keep the parent's stream and generation alive while the child command is
    // in flight. A failed/invalid request must leave the parent UI recoverable;
    // only a validated child snapshot switches the active lineage.
    const nextGeneration = generation + 1;
    let applied = false;
    try {
      const response = await fetch(`${API_BASE}/v1/harness/runs/${encodeURIComponent(current.run_id)}/continue`, {
        method: "POST", headers: HEADERS,
        body: JSON.stringify({
          branch_id: branchId,
          ...(branchId ? {} : { purpose: "follow_up" }),
          idempotency_key: command.key,
          expected_version: current.version,
          expected_task_version: current.task_version,
          instruction: instructionOverride?.trim() || undefined,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (generation !== generationRef.current) return false;
      if (!response.ok) {
        setContinuationUnknown(false);
        continuationCommandRef.current = null;
        if (response.status === 409) {
          refreshTaskPointer(current.task_id, generation, current.run_id, current.task_version, true);
          throw new Error("任务或运行状态已更新");
        }
        throw new Error(asText((payload as Record<string, unknown>).detail, "任务没有继续"));
      }
      const snapshot = normalizeRun(payload);
      if (!snapshot || snapshot.task_id !== current.task_id || snapshot.parent_run_id !== current.run_id) throw new Error("后续分支回执未确认，请用相同操作重试");
      // Continuation switches to a new Run lineage. Reset the per-Run
      // monotonic cursors only after a valid child snapshot is available so a
      // failed request leaves the parent Run rendered and recoverable.
      if (snapshot) {
        closeTransport();
        generationRef.current = nextGeneration;
        applied = true;
        runRef.current = null;
        lastSequenceRef.current = 0;
        setTaskPointer(null);
        taskFetchKeyRef.current = null;
        setSelectedRunCurrent(null);
      }
      if (!snapshot || !applySnapshot(snapshot, nextGeneration)) throw new Error("续办任务回执格式无效");
      continuationCommandRef.current = null;
      setContinuationUnknown(false);
      setView("loop");
      if (!TERMINAL_STATUSES.has(snapshot.status)) connectEvents(snapshot.run_id, nextGeneration, snapshot.last_event_sequence);
      return true;
    } catch (caught) {
      if (generationRef.current !== (applied ? nextGeneration : generation)) return false;
      setError(continuationCommandRef.current ? "后续分支回执未确认，请用相同操作重试" : caught instanceof Error ? caught.message : "任务没有继续");
      if (continuationCommandRef.current) setContinuationUnknown(true);
      return false;
    } finally { if (generationRef.current === (applied ? nextGeneration : generation)) setStarting(false); }
  }

  async function supplyToTask(current: HarnessRun, instruction: string, subject: string, label: string) {
    if (TERMINAL_STATUSES.has(current.status) && !starting && selectedRunCurrent === true) return continueTask(undefined, instruction);
    // Still running (or waiting for a start): note it now, it joins the same tree as soon as the run settles.
    setQueuedSupplies(items => [...items, { id: randomKey(), taskId: current.task_id, instruction, subject, label }]);
    return true;
  }

  // Queued supplements fire one at a time, as soon as the task has settled.
  useEffect(() => {
    if (!run || run.office_action || !TERMINAL_STATUSES.has(run.status) || starting || selectedRunCurrent !== true || continuationUnknown || queueFiringRef.current) return;
    const next = queuedSupplies.find(item => item.taskId === run.task_id);
    if (!next) return;
    queueFiringRef.current = true;
    setQueuedSupplies(items => items.filter(item => item.id !== next.id));
    void continueTask(undefined, next.instruction).then(ok => {
      if (!ok) setError(`排队的补充「${next.subject}」没有提交成功，请重新补充。`);
    }).finally(() => { queueFiringRef.current = false; });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run?.run_id, run?.status, run?.version, starting, selectedRunCurrent, queuedSupplies, continuationUnknown]);

  async function openCurrentTask() {
    const current = runRef.current;
    const pointer = taskPointer;
    const sourceGeneration = generationRef.current;
    let applied = false;
    if (!current || !pointer || pointer.task_id !== current.task_id || pointer.current_run_id === current.run_id) return false;
    setStarting(true); setError("");
    try {
      const taskResponse = await fetch(`${API_BASE}/v1/harness/tasks/${encodeURIComponent(pointer.task_id)}`, { headers: HEADERS });
      if (!taskResponse.ok) throw new Error("无法读取当前任务");
      const taskPayload = await taskResponse.json() as Record<string, unknown>;
      if (sourceGeneration !== generationRef.current) return false;
      const taskId = asText(taskPayload.task_id);
      const currentRunId = asText(taskPayload.current_run_id);
      if (taskId !== pointer.task_id || !currentRunId) throw new Error("当前任务回执格式无效");
      const runResponse = await fetch(`${API_BASE}/v1/harness/runs/${encodeURIComponent(currentRunId)}`, { headers: HEADERS });
      if (!runResponse.ok) throw new Error("无法读取当前 Run");
      const snapshot = normalizeRun(await runResponse.json());
      if (sourceGeneration !== generationRef.current) return false;
      if (!snapshot || snapshot.task_id !== taskId || snapshot.run_id !== currentRunId) throw new Error("当前 Run 回执格式无效");
      const generation = generationRef.current + 1;
      closeTransport();
      generationRef.current = generation;
      applied = true;
      runRef.current = null;
      lastSequenceRef.current = 0;
      setTaskPointer(null);
      taskFetchKeyRef.current = null;
      setSelectedRunCurrent(null);
      if (!applySnapshot(snapshot, generation)) throw new Error("当前任务无法打开");
      setView(snapshot.office_action ? "actions" : TERMINAL_STATUSES.has(snapshot.status) && snapshot.result ? "result" : "loop");
      if (!TERMINAL_STATUSES.has(snapshot.status)) connectEvents(snapshot.run_id, generation, snapshot.last_event_sequence);
      return true;
    } catch (caught) {
      if (generationRef.current !== sourceGeneration + (applied ? 1 : 0)) return false;
      setError(caught instanceof Error ? caught.message : "无法打开当前任务");
      return false;
    } finally { if (generationRef.current === sourceGeneration + (applied ? 1 : 0)) setStarting(false); }
  }

  async function executeWorkers() {
    const current = runRef.current;
    const generation = generationRef.current;
    if (!current || selectedRunCurrent !== true || current.status !== "waiting_input" || current.topology_admission?.mode !== "adaptive_readonly_workers") return false;
    const advertisedReady = new Set(current.rounds.at(-1)?.next_step?.ready_branch_ids ?? []);
    const branchIds = current.branches
      .filter((branch) => branch.status === "running" && advertisedReady.has(branch.branch_id))
      .slice(0, 3)
      .map((branch) => branch.branch_id);
    if (branchIds.length < (current.worker_runs.length === 0 ? 2 : 1)) {
      setError(current.worker_runs.length === 0 ? "没有足够的独立分支可启动只读 Worker" : "当前没有服务端标记为 ready 的分支");
      return false;
    }
    setStarting(true); setError("");
    try {
      const response = await fetch(`${API_BASE}/v1/harness/runs/${encodeURIComponent(current.run_id)}/workers`, {
        method: "POST", headers: HEADERS,
        body: JSON.stringify({
          branch_ids: branchIds,
          expected_version: current.version,
          idempotency_key: `workers-${randomKey()}`,
          confirmed: true,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (generation !== generationRef.current) return false;
      if (!response.ok) throw new Error(asText((payload as Record<string, unknown>).detail, "只读 Worker 没有启动"));
      const snapshot = normalizeRun(payload);
      if (!snapshot || !applySnapshot(snapshot, generation)) throw new Error("Worker 回执格式无效");
      return true;
    } catch (caught) {
      if (generation !== generationRef.current) return false;
      setError(caught instanceof Error ? caught.message : "只读 Worker 没有启动");
      return false;
    } finally { if (generation === generationRef.current) setStarting(false); }
  }

  async function controlLoop(command: LoopCommand, options: LoopControlOptions = {}) {
    const current = runRef.current;
    const generation = generationRef.current;
    if (!current || selectedRunCurrent !== true || (TERMINAL_STATUSES.has(current.status) && !["rollback", "decision"].includes(command))) return false;
    const normalizedInstruction = options.instruction?.trim() || undefined;
    const normalizedFeedback = options.feedback?.trim() || undefined;
    const signature = JSON.stringify({ command, instruction: normalizedInstruction, branchId: options.branchId, artifactVersion: options.artifactVersion, decisionAction: options.decisionAction, findingId: options.findingId, resolutionId: options.resolutionId, selectedOptionId: options.selectedOptionId, selectedCandidateId: options.selectedCandidateId, decisionRequestId: options.decisionRequestId, sourceRevision: options.sourceRevision, feedback: normalizedFeedback, topologyMode: options.topologyMode, runId: current.run_id });
    const controlCommand = controlCommandRef.current?.signature === signature
      ? controlCommandRef.current
      : { signature, key: `control-${randomKey()}` };
    controlCommandRef.current = controlCommand;
    setControlBusy(command); setError("");
    try {
      const response = await fetch(`${API_BASE}/v1/harness/runs/${encodeURIComponent(current.run_id)}/controls`, {
        method: "POST",
        headers: HEADERS,
        body: JSON.stringify({
          command,
          idempotency_key: controlCommand.key,
          expected_version: current.version,
          instruction: normalizedInstruction,
          branch_id: options.branchId,
          artifact_version: options.artifactVersion,
          decision_action: options.decisionAction,
          finding_id: options.findingId,
          resolution_id: options.resolutionId,
          selected_option_id: options.selectedOptionId,
          selected_candidate_id: options.selectedCandidateId,
          decision_request_id: options.decisionRequestId,
          source_revision: options.sourceRevision,
          feedback: normalizedFeedback,
          topology_mode: options.topologyMode,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (generation !== generationRef.current) return false;
      if (!response.ok) {
        if (response.status === 409) await refreshRun(current.run_id, generation).catch(() => null);
        throw new Error(asText((payload as Record<string, unknown>).detail, "控制命令没有被服务端接受"));
      }
      const snapshot = normalizeRun(payload);
      if (!snapshot || !applySnapshot(snapshot, generation)) throw new Error("控制回执格式无效");
      controlCommandRef.current = null;
      if (!eventSourceRef.current && !TERMINAL_STATUSES.has(snapshot.status)) {
        connectEvents(snapshot.run_id, generation, snapshot.last_event_sequence);
      }
      return true;
    } catch (caught) {
      if (generation !== generationRef.current) return false;
      setError(caught instanceof Error ? caught.message : "控制命令没有被服务端接受");
      return false;
    } finally {
      if (generation === generationRef.current) setControlBusy(null);
    }
  }

  function acceptActionSnapshot(value: unknown, generation: number) {
    if (generation !== generationRef.current) return;
    const snapshot = normalizeRun(value);
    if (!snapshot) return;
    if (runRef.current?.run_id !== snapshot.run_id) {
      closeTransport(); generationRef.current += 1; runRef.current = null; lastSequenceRef.current = 0;
      taskFetchKeyRef.current = null;
      setTaskPointer(null); setSelectedRunCurrent(null); setReviewRequest(null);
    }
    if (!applySnapshot(snapshot, generationRef.current)) return;
    setConnection("available"); setView("actions");
    setSpace("copilot");
    if (TERMINAL_STATUSES.has(snapshot.status)) closeTransport();
    // Task GET establishes current/history authority before opening an action stream.
  }
  if (capabilitiesOnly && workspaceStatus !== "online") return <div className={`data-workbench-empty ${workspaceStatus === "unavailable" ? "is-error" : ""}`}>
    {workspaceStatus === "checking" ? <IconLoader2 aria-hidden="true" /> : <IconAlertTriangle aria-hidden="true" />}
    <h1>{workspaceStatus === "checking" ? "正在核对 Agent 能力资料范围" : "Agent 能力资料范围暂时无法读取"}</h1>
    <p>{workspaceStatus === "checking" ? "服务端正在校验公开文件清单、大小与完整性。" : workspaceError}</p>
    {workspaceStatus === "unavailable" && <button type="button" onClick={() => void loadWorkspace()}><IconRefresh aria-hidden="true" />重新读取</button>}
  </div>;

  if (capabilitiesOnly && !run?.office_action && view !== "actions") return <AgentCapabilitiesSurface
    files={allFiles}
    run={run}
    taskPointer={taskPointer}
    taskPointerError={taskPointerError}
    sessionRuns={sessionRuns}
    sessionsOpen={sessionsOpen}
    historyLoading={historyLoading}
    selectedRunCurrent={selectedRunCurrent}
    instruction={instruction}
    setInstruction={setInstruction}
    outputPreference={outputPreference}
    setOutputPreference={setOutputPreference}
    instructionInputRef={instructionInputRef}
    newTaskDraft={newTaskDraft}
    starting={starting}
    controlBusy={controlBusy}
    connection={connection}
    error={error}
    onStartTask={startTask}
    onControl={controlLoop}
    onContinueTask={continueTask}
    onCurrentTask={openCurrentTask}
    onRetryTaskPointer={() => run && refreshTaskPointer(run.task_id, generationRef.current, run.run_id, run.task_version, true)}
    onExecuteWorkers={executeWorkers}
    onRefreshSessions={() => void loadSessionRuns()}
    onToggleSessions={() => setSessionsOpen((current) => !current)}
    onSelectSession={(snapshot) => { void openSessionRun(snapshot); }}
    onNewTask={beginNewTask}
    onChooseAction={() => chooseTaskMode(true)}
    reviewRequest={reviewRequest}
    onReview={setReviewRequest}
    onOpenFile={openFile}
    onCloseReview={() => setReviewRequest(null)}
  />;

  if (workspaceStatus !== "online" || !workspace) return <div className={`data-workbench-empty ${workspaceStatus === "unavailable" ? "is-error" : ""}`}>
    {workspaceStatus === "checking" ? <IconLoader2 aria-hidden="true" /> : <IconAlertTriangle aria-hidden="true" />}
    <h1>{workspaceStatus === "checking" ? "正在核对办公资料库" : "办公资料库暂时无法读取"}</h1>
    <p>{workspaceStatus === "checking" ? "服务端正在校验公开文件清单、大小与完整性。" : workspaceError}</p>
    {workspaceStatus === "unavailable" && <button type="button" onClick={() => void loadWorkspace()}><IconRefresh aria-hidden="true" />重新读取</button>}
  </div>;

  const isReadOnlyRun = selectedRunCurrent !== true;
  const runActive = Boolean(run && !isReadOnlyRun && !TERMINAL_STATUSES.has(run.status));
  const latestRejectedNarrative = run?.events.filter(event => ["analysis_numeric_rejected", "narrative_reconciliation_rejected"].includes(event.eventName)).at(-1);
  const latestOutcomeReceipt = run?.events.filter(event => event.eventName === "artifact_version_restored" || (run.status === "failed" && event.eventName === "harness_failed")).at(-1);
  const importantNotices = [latestRejectedNarrative, latestOutcomeReceipt].filter((event): event is HarnessActivityItem => Boolean(event));
  const workspaceFacts = <div className="workspace-facts" aria-label="资料库信息">
    <span><strong>{workspace.file_count}</strong> 份文件统一检索</span>
    <span><strong>{workspace.previewable_file_count}</strong> 份可安全预览</span>
    <span><strong>只读</strong> 不改原文件</span>
    <span><strong>{workspace.license}</strong> 公开许可</span>
  </div>;

  const fileBrowser = <aside id="workspace-file-browser" className="dataset-browser" aria-label="FORTE 文件目录">
        <header>
          <div><IconDatabase aria-hidden="true" /><div><strong>共享资料库</strong><span>{workspace.file_count} 份文件 · 原件只读</span></div></div>
          <label><IconSearch aria-hidden="true" /><input value={fileSearch} onFocus={() => setFilesExpanded(true)} onChange={(event) => setFileSearch(event.target.value)} placeholder="搜索文件或目录" aria-label="搜索文件或目录" /></label>
          <label className="file-type-select"><span>文件类型</span><select aria-label="文件类型" value={fileTypeFilter} onChange={(event) => setFileTypeFilter(event.target.value)}>{["ALL", ...availableFileTypes].map((extension) => <option key={extension} value={extension}>{extension === "ALL" ? "全部类型" : extension}</option>)}</select></label>
        </header>
        <div className="file-manager-columns" aria-hidden="true"><span>目录 / 文件</span><span>{forceTreeExpanded ? `${visibleFileCount} 个结果` : `${workspace.file_count} 份文件`}</span></div>
        {filteredWorkspaceTree.length ? <ul className="workspace-tree" role="tree" aria-label="办公资料库目录树">
          {filteredWorkspaceTree.map((folder) => <WorkspaceTreeNode
            key={folder.path}
            node={folder}
            depth={0}
            activeFileRef={activeFileRef}
            expandedPaths={expandedFolderPaths}
            filterCollapsedPaths={filterCollapsedPaths}
            forceExpanded={forceTreeExpanded}
            onToggle={toggleFolder}
            onOpenFile={openFile}
          />)}
        </ul> : <p className="dataset-unavailable">没有符合当前筛选条件的文件或目录。</p>}
      </aside>;
  const actionDraft = !run && space === "copilot";
  const actionMode = Boolean(run?.office_action) || actionDraft;
  return <UnifiedWorkbench space={space} onSpace={selectSpace} run={run} runs={sessionRuns} batchActive={batchHasTasks}
    loading={historyLoading} historyError={historyError} locked={starting || continuationUnknown || controlBusy !== null || actionNavigationLocked || batchNavigationLocked}
    onNew={newSpaceTask} onRefresh={() => void loadSessionRuns()} onSelect={snapshot => { void openSessionRun(snapshot); }}
    onHistory={() => setSessionsOpen(current => !current)} files={fileBrowser}
    activity={<><span className={`unified-connection is-${connection}`}>{connection === "offline" ? "连接中断" : connection === "reconnecting" ? "正在重连" : "资料已连接"}</span>{onToggleActivity && <button id="activity-toggle" type="button" aria-label="过程记录" title="过程记录" aria-controls="activity-panel" aria-expanded={activityOpen} onClick={onToggleActivity}><IconRoute aria-hidden="true" /></button>}</>}
    footer={run && !run.office_action && (run.workspace_artifacts.length > 0 || run.artifact_versions.length > 0) ? <><IconFileDescription aria-hidden="true"/><strong>{run.workspace_artifacts.length ? `${run.workspace_artifacts.length} 份文件成果` : "分析草稿"}</strong><span>已保留</span><button onClick={() => setView("result")}>查看成果<IconChevronRight aria-hidden="true"/></button></> : undefined}>
    {sessionsOpen && <SessionHistory runs={sessionRuns} activeRunId={run?.run_id ?? null} loading={historyLoading} onRefresh={() => void loadSessionRuns()} onSelect={(snapshot) => { void openSessionRun(snapshot); }} />}
    {selectedRunCurrent === false && run && <p className="read-only-banner" role="status"><IconEye aria-hidden="true" />历史运行，只读查看。<button onClick={() => void openCurrentTask()}>打开当前任务</button></p>}
    {newTaskDraft && space !== "team" && <p className="unified-draft-notice" role="status">新任务草稿 · 之前的任务保留在历史记录中</p>}
    {space === "team" && run && batchHasTasks && <button className="result-return todo-return" disabled={batchNavigationLocked || starting || continuationUnknown || controlBusy !== null} onClick={beginNewTask}><IconArrowLeft aria-hidden="true"/>返回本次待办</button>}
    <div hidden={space !== "team" || Boolean(run)}><TodoBatch key={batchGeneration} apiBase={API_BASE} headers={HEADERS} normalize={normalizeRun} runs={sessionRuns} catalogFiles={completeCatalog} onLock={setBatchNavigationLocked} onSwitchSolo={() => selectSpace("solo")} seed={minutesSeed} minutesIntake={space === "team" && !run ? <MinutesIntake apiBase={API_BASE} headers={HEADERS} onList={openMinutesBatch}/> : null} onOpen={snapshot => { void openSessionRun(snapshot); }} onCreated={snapshot => { setBatchHasTasks(true); setSessionRuns(current => [snapshot, ...current.filter(item => item.run_id !== snapshot.run_id)]); }}/></div>
      <section className="data-task-surface" hidden={space === "team" && !run}>
        {run?.office_action && <header className="workspace-current-task unified-action-heading"><div><span>{run?.office_action ? `第 ${run.office_action.revision} 版` : "新建事项"}</span><h1>{run?.office_action?.input.title ?? "这次，需要完成什么？"}</h1></div></header>}
        {run && !run.office_action && <header className="workspace-current-task"><div><span>{run.run_sequence === 1 ? "初始处理" : `同一任务 · 已追加 ${run.run_sequence - 1} 次`}</span><h1 title={taskPointer?.goal || run.instruction}>{officeTaskTitle(taskPointer?.goal || run.instruction)}</h1></div><b>{statusLabel(run.status)}</b></header>}
        {run && !run.office_action && <div className="unified-task-facts" aria-label="本次任务概况"><div><IconFolder aria-hidden="true"/><span>已选资料<strong>{new Set(run.branches.flatMap(branch => branch.input_file_refs)).size} 份</strong></span></div><IconChevronRight aria-hidden="true"/><div><IconShieldCheck aria-hidden="true"/><span>工作项<strong>{run.branches.filter(branch => branch.status === "completed").length} / {run.branches.length} 已完成</strong></span></div><IconChevronRight aria-hidden="true"/><div><IconFileDescription aria-hidden="true"/><span>保留成果<strong>{run.workspace_artifacts.length ? `${run.workspace_artifacts.length} 份文件` : run.artifact_versions.length ? `草稿 v${run.artifact_versions.at(-1)?.version}` : "尚未生成"}</strong></span></div></div>}
        {run && !run.office_action && importantNotices.length > 0 && <section className="workspace-notices" aria-label="重要执行回执" aria-live="polite">{importantNotices.map(notice => <div key={notice.sequence} className={`is-${notice.tone}`}><IconInfoCircle aria-hidden="true" /><div><span>本次执行记录</span><strong>{notice.label}</strong><p>{notice.detail}</p></div></div>)}</section>}
        <details key={run?.run_id ?? "draft"} className={`workspace-task-settings${run ? "" : " is-draft"}`} open={!run} hidden={Boolean(run?.office_action) || (space === "team" && !run)}>
          <summary><IconAdjustments aria-hidden="true" />任务要求与运行设置<IconChevronDown aria-hidden="true" /></summary>
        <section className="task-composer" aria-labelledby="task-composer-title" hidden={Boolean(run?.office_action)}>
          <div><span>办公资料库</span><div className="task-composer-title-row"><h2 id="task-composer-title">这次，需要完成什么？</h2>{!run && space === "solo" && <button type="button" className="mode-switch" onClick={() => selectSpace("team")} disabled={starting || controlBusy !== null || actionNavigationLocked} title="切换到多任务待办（Demo 2）"><IconListCheck aria-hidden="true" />切换多任务模式</button>}</div></div>
          {run?.recovered && <div className="checkpoint-restored"><IconRefresh aria-hidden="true" /><span><b>服务端检查点已恢复</b> 未完成的模型调用没有重放，你可以检查轨迹后继续。</span></div>}
          {actionDraft ? <div ref={setActionHost} className="office-composer-host" /> : <>
          <textarea ref={instructionInputRef} value={instruction} disabled={runActive} onChange={(event) => setInstruction(event.target.value)} placeholder="例如：研究整个资料库，找出需要继续推动的工作，并逐条说明文件依据" aria-label="任务指令" />
          <details className="unified-output-settings"><summary>交付要求</summary><OutputAgreement value={runActive && run ? run.contract.output_policy : outputPreference} onChange={setOutputPreference} disabled={runActive || starting} /></details>
          <details className="loop-contract-settings">
            <summary><IconAdjustments aria-hidden="true" />运行设置</summary>
            <div>
              <label><span>最大轮次</span><input type="number" min="1" max="24" value={maxRounds} disabled={runActive} onChange={(event) => setMaxRounds(Math.max(1, Math.min(24, Number(event.target.value) || 1)))} /></label>
              <label><span>每轮文件</span><input type="number" min="1" max="24" value={maxFilesPerRound} disabled={runActive} onChange={(event) => setMaxFilesPerRound(Math.max(1, Math.min(24, Number(event.target.value) || 1)))} /></label>
              <label><span>模型调用</span><input type="number" min="2" max="60" value={maxModelCalls} disabled={runActive} onChange={(event) => setMaxModelCalls(Math.max(2, Math.min(60, Number(event.target.value) || 2)))} /></label>
              <label><span>Agent 执行时间</span><input type="number" min="20" max="14400" step="60" value={deadlineSeconds} disabled={runActive} onChange={(event) => setDeadlineSeconds(Math.max(20, Math.min(14400, Number(event.target.value) || 20)))} /></label>
            </div>
          </details>
          {!run && space === "solo" && <MinutesIntake apiBase={API_BASE} headers={HEADERS} disabled={runActive || starting}
            onSingle={text => { setInstruction(text); setOutputPreference("analysis_only"); }}
            onList={openMinutesBatch} />}
          {!run && <details className="office-division-examples"><summary>办公任务与人机分工示例</summary><div className="office-task-examples">{OFFICE_EXAMPLES.map(example => <button type="button" key={example.title} disabled={runActive || starting} onClick={() => { setInstruction(example.instruction); setOutputPreference("analysis_only"); }}><IconFileDescription/><span>{example.title}</span></button>)}</div></details>}
          <footer>
            <button type="button" onClick={() => void startTask()} disabled={runActive || starting || instruction.trim().length < 3}>{starting ? <IconLoader2 aria-hidden="true" /> : <IconSend aria-hidden="true" />}{starting ? "正在启动" : runActive ? "当前 Loop 运行中" : "启动 Control Loop"}</button>
          </footer>
          </>}
        </section>
        </details>
        <nav className="workspace-tabs" aria-label="工作区视图">
          <button type="button" aria-current={view === "loop" || view === "actions" ? "page" : undefined} className={view === "loop" || view === "actions" ? "is-active" : ""} onClick={() => setView(actionMode ? "actions" : "loop")}>任务</button>
          <button type="button" aria-current={view === "data" ? "page" : undefined} className={view === "data" ? "is-active" : ""} onClick={() => setView("data")}>依据</button>
          <button type="button" aria-current={view === "result" ? "page" : undefined} className={view === "result" ? "is-active" : ""} onClick={() => setView("result")}>成果{run?.workspace_artifacts.length ? <b>{run.workspace_artifacts.length}</b> : null}</button>
        </nav>
        <div className="workspace-content">
          {view === "actions" && run?.office_action && run.workflow && <>
            <TaskSteer disabled={isReadOnlyRun} />
            <WorkflowTree graph={run.workflow} title="办理流程（固定规则）" focusId={focusNode} />
            <TaskBoard run={run} graph={run.workflow} onFocus={setFocusNode} onFinding={() => undefined} onEvidence={() => setView("data")} onConfirm={() => officeActionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })} />
          </>}
          <div ref={officeActionRef} hidden={view !== "actions"}><OfficeActionWorkbench
            quietStatus={workspaceStatus === "online" ? workspace?.quietStatus : undefined}
            composerHost={actionHost} onAnother={newSpaceTask} onNavigationLockChange={setActionNavigationLocked} sessionGeneration={generationRef.current} isSessionCurrent={(generation) => generation === generationRef.current} run={run} files={allFiles} apiBase={API_BASE} headers={HEADERS} onSnapshot={acceptActionSnapshot} onOpenSource={(ref) => { const file = allFiles.find(item => item.file_ref === ref); if (file) openFile(file); }} blocked={runActive && !run?.office_action} readOnly={Boolean(run?.office_action) && isReadOnlyRun} /></div>
          {view === "data" && <><TaskEvidence run={run} files={allFiles} onReview={setReviewRequest} onWorkers={() => setAdaptiveWorkbenchOpen(true)} onOpenFile={openFile}/>{activeFile && previewRequested && <div ref={previewSurfaceRef} tabIndex={-1} className="task-file-preview"><FilePreview key={activeFile.file_ref} preview={preview} file={activeFile} loading={previewLoading} error={previewError} anchor={previewAnchor?.file_ref === activeFile.file_ref ? previewAnchor : null} /></div>}</>}
          {view === "loop" && run && !run.office_action && run.workflow && <>
            <TaskSteer disabled={isReadOnlyRun} running={runActive} files={allFiles} request={steerRequest} canSupply={!starting} queued={queuedSupplies.filter(item => item.taskId === run.task_id).map(item => item.label)} onSupply={(instruction, subject, label) => supplyToTask(run, instruction, subject, label)} />
            <WorkflowTree graph={run.workflow} title={run.workflow.swarm ? "任务流程 · 蜂群调度" : "任务流程"} focusId={focusNode} interruptBusy={controlBusy !== null || starting} onInterrupt={isReadOnlyRun ? undefined : () => void controlLoop("stop")} />
            <TaskBoard run={run} graph={run.workflow} onFocus={setFocusNode} onEvidence={() => setView("data")} busy={starting} onStart={isReadOnlyRun ? undefined : () => void executeWorkers()} queued={queuedSupplies.filter(item => item.taskId === run.task_id).map(item => item.subject)} onSupply={isReadOnlyRun ? undefined : node => setSteerRequest({ nonce: Date.now(), subject: node.label.replace(/^缺少来源：/, "").replace(/…$/, ""), mode: node.ref_kind === "missing" ? "supply" : "reply" })} onRecovery={branchId => {
              const round = run.rounds.at(-1);
              const branch = run.branches.find(item => item.branch_id === branchId);
              if (round && branch) setReviewRequest(branchReviewRequest(branch, round.evidence_gaps, round, run));
            }} onFinding={finding => {
              const findings = run.result?.findings ?? run.artifact_versions.at(-1)?.findings ?? [];
              const artifact = run.artifact_versions.find(item => item.findings.some(saved => saved.finding_id && saved.finding_id === finding.finding_id));
              setReviewRequest(findingReviewRequest(finding, Math.max(0, findings.indexOf(finding)), artifact?.round_number ?? run.current_round, run.decision_records, run.decision_requests));
            }} />
          </>}
          {view === "loop" && run && <details className="task-controls"><summary>过程记录与运行控制</summary><div><LoopView key={run.run_id} compact onOpenResult={() => setView("result")} delivery={(!run.workspace_artifacts.length || run.branches.some(branch => branch.status !== "completed")) ? <TaskDeliveryLedger pendingFirst showOutcome={!run.workspace_artifacts.length} outcomeOnly={run.branches.every(branch => branch.status === "completed")} run={run} onReview={setReviewRequest} onResult={() => setView("result")} readOnly={isReadOnlyRun || starting || controlBusy !== null} onReviewBranch={(branch) => {
            const round = [...run.rounds].reverse().find((item) => item.branch_ids.includes(branch.branch_id)) ?? run.rounds.at(-1);
            if (round) setReviewRequest(branchReviewRequest(branch, round.evidence_gaps, round, run));
          }} /> : null} run={run} taskPointer={taskPointer} taskPointerError={taskPointerError} files={allFiles} controlBusy={controlBusy} onControl={controlLoop} onReview={setReviewRequest} onStartTask={startTask} onContinueTask={continueTask} onOpenCurrentTask={openCurrentTask} onRetryTaskPointer={() => run && refreshTaskPointer(run.task_id, generationRef.current, run.run_id, run.task_version, true)} onExecuteWorkers={executeWorkers} onOpenAdaptiveWorkbench={() => setAdaptiveWorkbenchOpen(true)} readOnly={isReadOnlyRun} starting={starting} /></div></details>}
          {view === "result" && (run?.office_action ? <section className="unified-action-result"><h2>{run.office_action.receipt ? "结果记录" : "尚无结果记录"}</h2><p>{run.office_action.result_message}</p>{run.office_action.receipt && <pre>{run.office_action.receipt.content}</pre>}<p>测试记录，不表示真实发送或业务批准。</p><button onClick={() => setView("actions")}>返回事项与操作</button></section> : <><button type="button" className="result-return" onClick={() => setView("loop")}><IconArrowLeft aria-hidden="true" />返回任务</button><ResultView result={run?.result ?? null} artifacts={run?.artifact_versions ?? []} workspaceArtifacts={run?.workspace_artifacts ?? []} receipts={run?.effect_receipts ?? []} reconciliation={run?.narrative_reconciliation ?? null} commit={run?.last_commit ?? null} decisions={run?.decision_records ?? []} decisionRequests={run?.decision_requests ?? []} files={allFiles} onOpenFile={openFile} onReview={setReviewRequest} onStartTask={startTask} starting={starting} readOnly={isReadOnlyRun} /></>)}
        </div>
        <details className="workspace-boundary"><summary><IconShieldCheck aria-hidden="true" />数据与执行边界</summary>{run && view === "loop" && workspaceFacts}<p>{workspace.data_boundary} Agent 可以检索整个资料库，但每轮只读取服务端校验通过且受预算约束的文件；本轮不会修改原文件或执行外部动作。</p></details>
        {error && run?.status !== "failed" && <div className="workspace-error" role="alert"><IconAlertTriangle aria-hidden="true" /><span>{error}</span></div>}
      </section>
    {reviewRequest && <EvidenceReviewDialog request={reviewRequest} files={allFiles} onClose={() => setReviewRequest(null)} onOpenFile={openFile} onStartTask={startTask} onContinueTask={continueTask} onControl={controlLoop} starting={starting} controlBusy={controlBusy} readOnly={selectedRunCurrent !== true} terminalRun={Boolean(run && TERMINAL_STATUSES.has(run.status))} />}
    {adaptiveWorkbenchOpen && run && <AdaptiveSwarmWorkbench run={run} files={allFiles} readOnly={isReadOnlyRun} starting={starting} onClose={() => setAdaptiveWorkbenchOpen(false)} onExecuteWorkers={executeWorkers} />}
  </UnifiedWorkbench>;
}

function assignmentSummary(run: HarnessRun) {
  const mode = run.topology_admission?.mode;
  if (mode === "adaptive_readonly_workers") return run.work_units.some(unit => unit.depends_on.length > 0)
    ? "先分别分析独立工作，再把结果交给后续 Agent 核对与汇总。"
    : "这些工作可以分别分析，由协调 Agent 汇总通过核对的结果。";
  return mode === "fixed_workflow" ? "按已校验的固定流程依次处理。" : "由一个 Agent 按计划处理，不额外派发协作 Agent。";
}

function TaskExecutionGraph({ run, onDetails }: { run: HarnessRun; onDetails?: () => void }) {
  const mode = run.topology_admission?.mode;
  const stages = workerStages(run.work_units);
  const adjustments = run.adaptive_reviews ?? [];
  const promoted = adjustments.some(item => item.origin === "single_agent" && item.status === "expanded" && item.added_branch_ids.length > 0);
  return <section className="unified-team-graph" aria-label="Agent 分工">
    <header><h2>Agent 分工</h2>{onDetails && <button onClick={onDetails}>{run.execution_policy === "automatic_readonly" ? "查看协作记录" : "查看协作与派发"}<IconChevronRight aria-hidden="true"/></button>}</header>
    <div className="unified-coordinator"><IconRoute aria-hidden="true"/><strong>{promoted ? "单 Agent 起步 → 按结果追加核对" : mode === "adaptive_readonly_workers" ? "协调 Agent → 多 Agent 分工" : mode === "fixed_workflow" ? "单控制器 · 顺序处理" : mode ? "单 Agent 执行" : "正在评估执行方式"}</strong><span>{run.work_units.length ? `${run.work_units.length} 个工作包` : mode ? `${run.branches.length} 个工作项` : "尚未派发"}</span></div>
    {run.topology_admission && <><p className="unified-assignment-reason">{promoted ? "先保留已有分析，再针对新发现的问题追加核对。" : assignmentSummary(run)}</p><details className="unified-topology-reasons"><summary>查看分工依据</summary>{run.topology_admission.reasons.map((reason, index) => <p key={index}>{reason}</p>)}{Boolean(run.selected_skills?.length) && <p>选用方法：{run.selected_skills?.map(id => ({ source_extract: "原文清单整理", rule_compare: "规则与例外核对", table_reconcile: "表格口径核对" }[id] ?? id)).join("、")}</p>}</details></>}
    {adjustments.length > 0 && <section className="unified-adaptive-review" aria-label="执行调整">
      {adjustments.map(item => <div key={item.review_id} className={`is-${item.status}`}>
        <small>{item.origin === "single_agent" ? "单 Agent 处理后" : `第 ${item.after_wave} 批结果返回后`}</small>
        <strong>{item.status === "reviewing" ? "正在检查是否需要补充工作" : item.status === "expanded" ? `根据结果新增 ${item.added_branch_ids.length} 项工作` : item.status === "blocked" ? "调整未通过核对" : item.status === "discarded" ? "未执行本次调整" : "本次未新增工作"}</strong>
        {item.status === "unchanged" ? <details><summary>查看判断依据</summary><p>{item.reason}</p></details> : <p>{item.reason}</p>}
        {item.additions.length > 0 && <details><summary>查看新增原因</summary>{item.additions.map((addition, index) => <p key={index}><b>{addition.title}</b>：{addition.reason}</p>)}</details>}
      </div>)}
    </section>}
    {stages.map(stage => <section className="unified-worker-stage" key={stage.level ?? "unknown"} aria-label={stage.level === null ? "依赖待核对" : `协作阶段 ${stage.level + 1}`}>
      {stages.length > 1 && <h3>{stage.level === null ? "依赖待核对" : stage.level === 0 ? "先独立处理" : `前序完成后 · 第 ${stage.level + 1} 阶段`}<small>{stage.units.length} 个工作包</small></h3>}
    <div className="unified-workers">{stage.units.map(unit => {
      const branch = run.branches.find(item => item.branch_id === unit.branch_id);
      const contribution = run.contributions.find(item => item.contribution_id === unit.latest_contribution_id && item.attempt === unit.attempt && item.branch_id === unit.branch_id);
      const worker = contribution ? run.worker_runs.find(item => item.worker_run_id === contribution.worker_run_id && item.branch_id === unit.branch_id) : undefined;
      const inFlight = ["reserved", "running"].includes(unit.state);
      const adopted = !inFlight && contribution?.gate_status === "adopted" && contribution.attempt === unit.attempt;
      const parentUnits = unit.depends_on.map(ref => run.work_units.find(item => [item.work_unit_id, item.unit_id, item.branch_id].includes(ref)));
      const waitingForParents = parentUnits.some(parent => !parent || !run.branches.some(item => item.branch_id === parent.branch_id && item.status === "completed"));
      const status = inFlight ? unit.state === "reserved" ? "已预留，等待执行" : "执行中，等待回执" : adopted ? "成果已采用" : unit.state === "failed" ? "执行失败" : worker ? "已返回，未采用" : unit.state === "blocked" || waitingForParents ? "等待前序成果" : "尚未派发";
      const output = adopted ? (run.result?.findings ?? run.artifact_versions.at(-1)?.findings ?? []).find(item => item.affected_branch_ids.includes(unit.branch_id)) : undefined;
      const role = worker?.work_role ? ({ source_analysis: "来源分析", dependency_review: "交叉核对", synthesis_review: "核对与汇总" } as Record<string, string>)[worker.work_role] : null;
      return <article key={unit.work_unit_id} className={`is-${adopted ? "complete" : unit.state === "failed" ? "failed" : "pending"}`}>
        <div className="worker-identity"><IconRobot aria-hidden="true"/><b>Agent {run.work_units.indexOf(unit) + 1}</b></div>
        <div className="worker-assignment"><strong>{branch?.title ?? "工作包"}</strong><small>{role || "只读分析"}</small>{unit.depends_on.length > 0 && <small>依赖：{parentUnits.map(parent => run.branches.find(item => item.branch_id === parent?.branch_id)?.title ?? "前序工作包").join("、")}</small>}
          <details><summary>任务与来源</summary><p>{branch?.objective}</p><p>{unit.approved_file_refs.map(ref => run.source_documents.find(file => file.file_ref === ref)?.display_label ?? "批准来源").join("、")}</p><p>{worker?.model_called ? "已有模型调用回执" : inFlight ? "等待模型返回" : "暂无本次模型调用回执"}</p></details>
          {output && <details className="unified-worker-result"><summary>查看结果</summary><p className="unified-worker-output">{output.fact_summary || output.title}</p></details>}
        </div><div className="worker-progress"><span>{status}</span></div>
      </article>;
    })}</div></section>)}
    {run.work_units.length === 0 && (mode === "single_controller" ? <div className="unified-workers"><article className={run.analysis_receipt?.output_used ? "is-complete" : "is-pending"}><div className="worker-identity"><IconRobot aria-hidden="true"/><b>主 Agent</b></div><div className="worker-assignment"><strong>统一处理 {run.plan.length} 个工作项</strong><details><summary>任务与结果</summary>{run.branches.map(branch => <p key={branch.branch_id}>{branch.title} · {branchStatusLabel(branch.status)}</p>)}</details></div><div className="worker-progress"><span>{run.analysis_receipt?.output_used ? "分析已采用" : run.analysis_receipt?.called ? "已有调用，结果待核对" : "等待分析回执"}</span></div></article></div> : <p>{mode && mode !== "adaptive_readonly_workers" ? `不额外派发执行 Agent。${run.analysis_receipt?.called ? "分析模型已有调用回执。" : "尚无分析调用回执。"}` : "尚无执行 Agent 的调用回执。"}</p>)}
  </section>;
}

function TaskEvidence({ run, files, onReview, onOpenFile, onWorkers }: { run: HarnessRun | null; files: HarnessFile[]; onReview: (request: EvidenceReviewRequest) => void; onOpenFile: (file: HarnessFile) => void; onWorkers: () => void }) {
  const [showAll, setShowAll] = useState(false);
  useEffect(() => { setShowAll(false); }, [run?.run_id]);
  const retainedArtifact = run?.artifact_versions.at(-1);
  const usingRetained = !run?.result?.findings.length && Boolean(retainedArtifact?.findings.length);
  const findings = usingRetained ? retainedArtifact!.findings : run?.result?.findings ?? [];
  const action = run?.office_action;
  const refs = uniqueFileRefs([...(run?.branches.flatMap(branch => branch.input_file_refs) ?? []), ...findings.flatMap(finding => finding.file_refs)]);
  const pending = run?.branches.filter(branch => branch.status !== "completed") ?? [];
  const completed = run?.branches.filter(branch => branch.status === "completed") ?? [];
  const missingSources = run?.rounds.at(-1)?.uncovered_requirements ?? [];
  const visibleFindings = showAll ? findings : findings.filter((finding, index) => index < 3 || finding.review?.requires_human_decision);
  return <section className="unified-evidence" aria-label="任务依据">
    <header><h2>{action ? "本次材料" : "结论从哪里来"}</h2><span>{findings.length ? `${findings.length} 条发现` : "原文与来源"}</span></header>
    {usingRetained && <p className="unified-retained-evidence">以下来自已保留的成果 v{retainedArtifact?.version}。当前任务尚未全部完成。</p>}
    {action ? <div className="unified-source-pair"><article><h3>{action.input.operation === "compare_materials" ? "材料 A" : "原始内容"}</h3><pre>{action.source_excerpt || action.input.content}</pre></article>{action.input.alternative_content && <article><h3>材料 B</h3><pre>{action.input.alternative_content}</pre></article>}</div> : <>
      {completed.length > 0 && <div className="unified-evidence-complete"><IconCircleCheck aria-hidden="true"/><div><strong>{completed.length} 个工作项已自动完成</strong><p>{completed.map(branch => branch.title).join("、")}。已有成果保留；原文定位通过不代表业务结论已获批准。</p></div></div>}
      {missingSources.length > 0 && <section className="unified-evidence-missing"><h3>资料库中没有的证据</h3>{missingSources.map((item, index) => <div key={index}><strong>{item.title}</strong><p>{item.reason}</p></div>)}<p>不能用已有文件代替缺失材料，也不能据此作出批准结论。</p></section>}
      {pending.length > 0 && <div className="unified-evidence-pending"><strong>{pending.length} 个工作项尚未完成</strong>{pending.map(branch => {
        const round = [...(run?.rounds ?? [])].reverse().find(item => item.branch_ids.includes(branch.branch_id));
        const resolution = round?.next_step?.evidence_resolutions.find(item => item.branch_id === branch.branch_id && item.status === "ambiguous" && !item.selected_candidate_id);
        const request = run?.decision_requests.find(item => item.resolution_id === resolution?.resolution_id) ?? resolution?.decision_request;
        const resolved = run?.decision_records.some(item => item.resolution_id === resolution?.resolution_id && ["accept", "decline", "cancel"].includes(item.action));
        const sourceChoice = resolution && !resolved && !["accepted", "declined", "cancelled", "stale", "rejected"].includes(request?.state ?? "");
        const worker = run?.worker_runs.some(item => item.branch_id === branch.branch_id);
        const waiting = ["waiting_input", "failed", "stopped"].includes(branch.status);
        const gap = round?.evidence_gaps.find(item => item.branch_id === branch.branch_id);
        const issue = round?.next_step?.evidence_resolutions.find(item => item.branch_id === branch.branch_id && item.status !== "exact");
        return <div key={branch.branch_id}><section className="unified-evidence-issue"><strong>{branch.title}</strong><p>{sourceChoice ? `同一引用匹配到 ${resolution.candidates.length} 处原文，需要明确选一处。` : gap?.label ?? (waiting ? "这项分析尚未通过核对，已完成部分不重做。" : branchStatusLabel(branch.status))}</p>{issue?.query_excerpt && <details><summary>有疑问的引用</summary><blockquote>{issue.query_excerpt}</blockquote><p>{issue.reason}</p></details>}{gap?.detail && <details><summary>中断原因</summary><p>{gap.detail}</p></details>}<small>{branch.input_file_refs.map(ref => files.find(file => file.file_ref === ref)?.display_label ?? "批准来源").join(" · ")}</small></section>{round && run && (sourceChoice || waiting) ? <button onClick={() => {
          if (sourceChoice) onReview(resolutionReviewRequest(resolution, round.round_number, branch.title, run.decision_records, run.decision_requests));
          else if (worker) onWorkers();
          else onReview(branchReviewRequest(branch, round.evidence_gaps, round, run));
        }}>查看核对详情<IconChevronRight aria-hidden="true"/></button> : <small>{branchStatusLabel(branch.status)}</small>}</div>;
      })}</div>}
      {visibleFindings.map((finding, index) => {
        const review = findingReviewRequest(finding, findings.indexOf(finding), run?.current_round ?? null, run?.decision_records ?? [], run?.decision_requests ?? []);
        return <article className={`unified-evidence-finding${finding.review?.requires_human_decision ? " needs-decision" : ""}`} key={finding.finding_id ?? index}>
          <header><h3>{finding.title}</h3><span>{finding.review?.requires_human_decision ? "存在分歧，需人判断" : finding.evidence_anchors.length ? "原文已定位" : "原文位置待核对"}</span></header><p>{finding.fact_summary || finding.detail}</p>
          {finding.review?.requires_human_decision && <p className="unified-evidence-question">{finding.review.question}</p>}
          <div className="unified-source-pair">{finding.evidence_anchors.map((anchor, anchorIndex) => {
            const file = files.find(item => item.file_ref === anchor.file_ref);
            return <article key={anchorIndex}><header><IconFileDescription aria-hidden="true"/><strong>{file?.display_label ?? "批准来源"}</strong></header><small>{EVIDENCE_ROLE_LABELS[anchor.role]} · {anchor.locator_kind === "table_rows" ? "表格" : "文本"}第 {anchor.start}{anchor.end !== anchor.start ? `–${anchor.end}` : ""} 行</small><blockquote>{anchor.excerpt}</blockquote></article>;
          })}</div>
          {finding.evidence_anchors.length === 0 && <p>尚无可定位原文，仅支持文件级核对。</p>}
          <button onClick={() => onReview(review)}>{finding.review?.requires_human_decision ? "查看问题与选项" : "核对这条依据"}<IconChevronRight aria-hidden="true"/></button>
        </article>;
      })}
      {(showAll || findings.length > visibleFindings.length) && findings.length > 3 && <button onClick={() => setShowAll(!showAll)}>{showAll ? "收起其余发现" : `查看其余 ${findings.length - visibleFindings.length} 条发现`}</button>}
      {findings.length === 0 && <p className="unified-list-note">{run ? "尚未形成可展示的结论引用；已选资料不等于证据充分。" : "提交任务后，这里汇集结论引用。现在可从左侧查看资料。"}</p>}
      {refs.length > 0 && <details className="unified-source-files"><summary>本次已选资料 · {refs.length} 份</summary>{refs.map(ref => { const file = files.find(item => item.file_ref === ref); return file ? <button key={ref} onClick={() => onOpenFile(file)}><IconFileDescription aria-hidden="true"/>{file.display_label}</button> : <span key={ref}>来源当前不可预览</span>; })}</details>}
    </>}
  </section>;
}

function AnchoredRowFields({preview, anchor}: {preview: HarnessPreview; anchor: EvidenceAnchor}) {
  const [selected, setSelected] = useState<number[]>([]);
  const matches = preview.rows.filter(row => row.row_number === anchor.start);
  if (anchor.locator_kind !== "table_rows" || anchor.start !== anchor.end || anchor.file_ref !== preview.file_ref) return null;
  if (!preview.security.integrity_verified || !preview.security.read_only || matches.length !== 1
    || !preview.columns.length || matches[0].values.length !== preview.columns.length) {
    return <p className="unified-list-note">当前预览无法核实这一行的完整列值。</p>;
  }
  const row = matches[0];
  return <details className="anchored-row-fields">
    <summary>按列核对第 {row.row_number} 行</summary>
    <fieldset><legend>要核对的列</legend>{preview.columns.map((name, i) =>
      <label key={i}><input type="checkbox" checked={selected.includes(i)} onChange={() => setSelected(
        prev => prev.includes(i) ? prev.filter(n => n !== i) : [...prev, i]
      )}/><span>第 {i + 1} 列 · {name || "无表头"}</span></label>
    )}</fieldset>
    {selected.length > 0 && <dl aria-label="选中列的预览值">{preview.columns.map((name,i) => selected.includes(i) &&
      <div key={i}><dt>第 {i+1} 列 · {name || "无表头"}</dt><dd>{row.values[i] === "" ? <em>（空白）</em> : row.values[i]}</dd></div>
    )}</dl>}
  </details>;
}

function FilePreview({ preview, file, loading, error, anchor = null }: { preview: HarnessPreview | null; file: HarnessFile | null; loading: boolean; error: string; anchor?: EvidenceAnchor | null }) {
  const focusNodeRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!anchor || !preview || anchor.file_ref !== preview.file_ref) return;
    const frame = window.requestAnimationFrame(() => {
      const node = focusNodeRef.current;
      const container = node?.closest<HTMLElement>(".table-preview, .document-preview");
      if (!node || !container) return;
      const nodeBox = node.getBoundingClientRect();
      const containerBox = container.getBoundingClientRect();
      container.scrollTop += nodeBox.top - containerBox.top - (container.clientHeight - nodeBox.height) / 2;
    });
    return () => window.cancelAnimationFrame(frame);
  }, [anchor, preview]);
  if (!file) return <div className="file-preview-empty"><IconFile aria-hidden="true" /><h2>从文件列表打开一份资料</h2><p>浏览文件不会限制 Agent 的检索范围；任务启动后由 Agent 自己选择相关证据。</p></div>;
  if (loading) return <div className="file-preview-empty"><IconLoader2 aria-hidden="true" /><h2>正在安全读取</h2><p>服务端正在核对完整性并生成只读预览。</p></div>;
  if (error || !preview || preview.file_ref !== file.file_ref) return <div className="file-preview-empty is-error"><IconAlertTriangle aria-hidden="true" /><h2>文件预览不可用</h2><p>{error || "没有收到匹配的文件预览。"}</p></div>;
  const activeAnchor = anchor?.file_ref === preview.file_ref ? anchor : null;
  const textLines = (preview.text || "此文件没有可提取的文本层。").split("\n");
  return <article className="file-preview">
    <header><div><span>办公资料库</span><h2>{preview.display_label}</h2><p>{preview.display_path}</p></div><div className="file-meta"><b>{file.extension}</b><span>{formatSize(preview.size)}</span>{preview.page_count !== null && <span>{preview.page_count} 页</span>}{preview.total_rows !== null && <span>{preview.total_rows} 行</span>}</div></header>
    {activeAnchor && <div className="evidence-preview-locator" role="status"><IconEye aria-hidden="true" /><span><b>正在核对：{activeAnchor.label}</b><small>{evidenceLocationLabel(activeAnchor, file)} · 服务端已匹配原文</small></span></div>}
    {preview.kind === "table" && activeAnchor && <AnchoredRowFields key={JSON.stringify([preview.file_ref,preview.sheet_name,activeAnchor.start,activeAnchor.end,preview.columns])} preview={preview} anchor={activeAnchor}/>}
    {preview.kind === "table" ? <div className="table-preview"><table><thead><tr><th className="row-number">#</th>{preview.columns.map((column, index) => <th key={`${column}:${index}`}>{column || `列 ${index + 1}`}</th>)}</tr></thead><tbody>{preview.rows.map((row) => { const focused = activeAnchor?.locator_kind === "table_rows" && row.row_number >= activeAnchor.start && row.row_number <= activeAnchor.end; return <tr key={row.row_number} className={focused ? "is-evidence-focus" : ""} data-evidence-focus={focused ? "true" : undefined} ref={focused && row.row_number === activeAnchor?.start ? (node) => { focusNodeRef.current = node; } : undefined}><td className="row-number">{row.row_number}</td>{preview.columns.map((_, index) => <td key={index}>{row.values[index] ?? ""}</td>)}</tr>; })}</tbody></table></div> : activeAnchor?.locator_kind === "text_lines" ? <div className="document-preview is-annotated" role="document">{textLines.map((line, index) => { const lineNumber = index + 1; const focused = lineNumber >= activeAnchor.start && lineNumber <= activeAnchor.end; return <div key={lineNumber} className={`document-line${focused ? " is-evidence-focus" : ""}`} data-evidence-focus={focused ? "true" : undefined} ref={focused && lineNumber === activeAnchor.start ? (node) => { focusNodeRef.current = node; } : undefined}><span>{lineNumber}</span><code>{line || " "}</code>{focused && lineNumber === activeAnchor.start && <b>{EVIDENCE_ROLE_LABELS[activeAnchor.role]}</b>}</div>; })}</div> : <pre className="document-preview">{preview.text || "此文件没有可提取的文本层。"}</pre>}
    <footer className="preview-security"><IconShieldCheck aria-hidden="true" /><div><strong>安全预览</strong><span>{preview.security.notes.join(" · ")}</span>{preview.truncated && <span>当前仅显示部分内容</span>}</div></footer>
  </article>;
}

function SessionHistory({
  runs,
  activeRunId,
  loading,
  onSelect,
  onRefresh,
}: {
  runs: HarnessRun[];
  activeRunId: string | null;
  loading: boolean;
  onSelect: (run: HarnessRun, readOnly: boolean) => void;
  onRefresh: () => void;
}) {
  const groups = Array.from(runs.reduce((map, item) => {
    const current = map.get(item.task_id) ?? [];
    current.push(item);
    map.set(item.task_id, current);
    return map;
  }, new Map<string, HarnessRun[]>()).entries())
    .map(([taskId, taskRuns]) => [taskId, taskRuns] as const);
  return <section className="session-drawer" aria-label="任务会话历史" data-testid="task-session-history">
    <header><div><span>服务端历史</span><h2>任务会话</h2><p>最近 20 个 Run 涉及的任务；不同任务分开，同一任务的每个 Run 保留在时间线上。打开旧记录只读查看。</p></div><button type="button" className="icon-action" title="刷新任务会话" aria-label="刷新任务会话" onClick={onRefresh} disabled={loading}><IconRefresh aria-hidden="true" /></button></header>
    {loading && <p className="session-empty">正在读取服务端 runs...</p>}
    {!loading && groups.length === 0 && <p className="session-empty">还没有任务会话。启动一个目标后，它会出现在这里。</p>}
    {!loading && groups.map(([taskId, taskRuns], index) => {
      const latest = taskRuns[0];
      return <article className="task-session" key={taskId} data-testid="task-session">
        <header><div><span>任务会话 {index + 1}</span><strong>{latest?.instruction || "未命名任务"}</strong></div><small>最近记录 {taskRuns.length} 个 · 最近 Run {latest?.run_sequence ?? "-"}</small></header>
        <ol>{taskRuns.map((item) => {
          const isSelected = activeRunId === item.run_id;
          return <li key={item.run_id} className={isSelected ? "is-selected" : ""}>
            <button type="button" onClick={() => onSelect(item, true)} aria-current={isSelected ? "page" : undefined}>
              <span>Run {item.run_sequence}</span><b>打开记录</b><small>{statusLabel(item.status)}</small>
            </button>
          </li>;
        })}</ol>
      </article>;
    })}
  </section>;
}

function statusLabel(status: string) {
  return {
    queued: "排队中",
    indexing: "读取资料中",
    planning: "规划中",
    analyzing: "核对进行中",
    ready_to_execute: "待复核",
    running: "运行中",
    waiting_input: "等待处理",
    paused: "已暂停",
    completed: "可复核",
    stopped: "已停止",
    failed: "未通过",
  }[status] ?? "状态待确认";
}

function AdaptiveSwarmWorkbench({
  run,
  files,
  readOnly,
  starting,
  onClose,
  onExecuteWorkers,
  inline = false,
}: {
  run: HarnessRun;
  files: HarnessFile[];
  readOnly: boolean;
  starting: boolean;
  onClose: () => void;
  onExecuteWorkers: () => Promise<boolean>;
  inline?: boolean;
}) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const dialogRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (inline) return;
    const previous = document.activeElement as HTMLElement | null;
    closeButtonRef.current?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") { event.preventDefault(); onClose(); }
      if (event.key === "Tab") {
        const focusable = Array.from(dialogRef.current?.querySelectorAll<HTMLElement>("button:not(:disabled), summary, [href], input:not(:disabled), textarea:not(:disabled), select:not(:disabled), [tabindex]:not([tabindex=\"-1\"])") ?? []).filter((element) => element.getClientRects().length > 0);
        if (!focusable?.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => { document.removeEventListener("keydown", onKeyDown); previous?.focus(); };
  }, [inline, onClose]);
  const admission = run.topology_admission;
  const fileLabel = (fileRef: string) => files.find((file) => file.file_ref === fileRef)?.display_label ?? "批准来源";
  const sourceRefs = Array.from(new Set(run.branches.flatMap((branch) => branch.input_file_refs)));
  const readyBranches = new Set(run.rounds.at(-1)?.next_step?.ready_branch_ids ?? []);
  const runnableWorkerBranches = run.branches.filter((branch) => (
    branch.status === "running" && readyBranches.has(branch.branch_id)
  )).slice(0, 3);
  const canExecuteWorkerWave = run.execution_policy !== "automatic_readonly" && run.status === "waiting_input" && runnableWorkerBranches.length >= (run.worker_runs.length === 0 ? 2 : 1);
  const routeKey = admission?.mode ?? "single_controller";
  const route = routeKey === "adaptive_readonly_workers" ? "Adaptive Swarm" : routeKey === "fixed_workflow" ? "固定流程" : "单一流程";
  const statusText = (status: string) => ({ completed: "已完成", adopted: "已采用", blocked: "等待前置工作", waiting: "等待核对", waiting_input: "等待处理", ambiguous: "引用位置待核对", failed: "执行失败", rejected: "未采用", ready: "就绪，待你确认", running: "处理中", reserved: "已预留调用", returned: "已返回，待核对", pending: "待处理" }[status] ?? "状态待确认");
  const contributionText = (status: string) => ({ waiting: "待核对", rejected: "已拒绝", failed: "执行失败", adopted: "已采用" }[status] ?? "状态待确认");
  const content = <section ref={dialogRef} className={`adaptive-workbench${inline ? " adaptive-workbench-inline" : ""}`} role={inline ? "region" : "dialog"} aria-modal={inline ? undefined : true} aria-labelledby="adaptive-workbench-title" data-testid="adaptive-workbench">
      <header className="adaptive-workbench-header"><div><h2 id="adaptive-workbench-title">协作方式详情</h2><p>{route} · 第 {run.run_sequence} 次处理</p><b className="adaptive-header-boundary">{admission?.mode === "adaptive_readonly_workers" ? "只读分析 · 单进程 · 每批最多 3 个 · 不执行外部动作" : "本次未启动 Adaptive Swarm"}</b></div>{!inline && <button ref={closeButtonRef} type="button" className="icon-action" title="关闭协作方式详情" aria-label="关闭协作方式详情" onClick={onClose}><IconX aria-hidden="true" /></button>}</header>
      <div className="adaptive-workbench-body">
        <section className="adaptive-next-action" aria-label="协作下一步">
          {canExecuteWorkerWave && admission?.mode === "adaptive_readonly_workers" ? <><div><h3>下一批已就绪，等待你确认</h3><p>{runnableWorkerBranches.map((branch) => branch.title).join("、")}</p><small>准入时剩余 {admission.remaining_model_calls} 次模型调用；确认后才会派发。</small></div><button type="button" className="adaptive-confirm" onClick={() => void onExecuteWorkers()} disabled={readOnly || starting}><IconPlayerPlay aria-hidden="true" />{starting ? "正在启动" : run.worker_runs.length ? "继续下一波" : "确认并开始协作"}</button></> : <div><h3>{run.branches.some((branch) => ["waiting_input", "blocked", "failed"].includes(branch.status)) ? "部分工作尚未完成，已有成果保留" : run.branches.length && run.branches.every((branch) => branch.status === "completed") ? "本次工作已完成，结论仍需复核" : "当前没有待确认的协作批次"}</h3>{run.branches.some((branch) => branch.status === "waiting_input") && <p>等待项见下方分工与回执。{!inline && <button type="button" className="adaptive-return" onClick={onClose}>返回执行进展<IconArrowRight aria-hidden="true" /></button>}</p>}</div>}
        </section>
        {run.work_units.length > 0 ? <TaskExecutionGraph run={run}/> : <section className="adaptive-panel adaptive-work-plan"><header><h3>工作分工与依赖</h3><small>计划中的工作，尚无执行台账</small></header><ol className="adaptive-branch-grid">{run.branches.length ? run.branches.map((branch) => <li key={branch.branch_id} className={branch.status === "blocked" ? "is-blocked" : ""}><div><b>{branch.title}</b><strong>{statusText(readyBranches.has(branch.branch_id) ? "ready" : branch.status)}</strong></div><small>{branch.depends_on.length ? `依赖：${branch.depends_on.map((id) => run.branches.find((parent) => parent.branch_id === id)?.title ?? "前置工作").join("、")}` : "无前置依赖"}</small><details><summary>任务与来源</summary><p>{branch.objective}</p><p>{branch.input_file_refs.map(fileLabel).join("、")}</p></details></li>) : <li>尚未形成工作包。</li>}</ol></section>}
<details className="adaptive-disclosure"><summary>路线与来源<IconChevronDown aria-hidden="true" /></summary><section className="adaptive-summary" aria-label="服务端路线摘要"><div><strong>{route}</strong><p>{admission?.reasons.at(-1) ?? "本次没有可显示的路线说明。"}</p>{run.post_risk_assessment && <small data-testid="adaptive-post-risk">零参数不变量门控：{run.post_risk_assessment.decision_label}（违背 {run.post_risk_assessment.violation_count} / {run.post_risk_assessment.checked_count} 项）</small>}</div><div className="adaptive-summary-facts"><b>{admission?.work_unit_breadth ?? run.branches.length}<small>工作包</small></b><b>{admission?.source_span ?? sourceRefs.length}<small>准入来源</small></b><b>{admission?.independent_branch_count ?? 0}<small>独立分支</small></b></div></section><div className="adaptive-source-list"><b>本次批准的 {sourceRefs.length} 份资料</b>{sourceRefs.length ? sourceRefs.map((ref) => <span key={ref}>{fileLabel(ref)}</span>) : <span>尚未形成来源列表</span>}</div></details>
        {run.work_units.length > 0 && <details className="adaptive-disclosure adaptive-workunits" aria-label="工作包台账"><summary>尝试与采用记录<IconChevronDown aria-hidden="true" /></summary><div className="adaptive-workunit-list">{run.work_units.map((unit) => { const branch = run.branches.find((item) => item.branch_id === unit.branch_id); const contribution = run.contributions.slice().reverse().find((item) => item.work_unit_id === unit.work_unit_id); return <article key={unit.work_unit_id}><b>{branch?.title || "工作包"}</b><span>{statusText(unit.state)} · {unit.attempt} 次尝试</span><small>{unit.depends_on.length ? `依赖 ${unit.depends_on.length} 个前序工作包` : "无前置依赖"}{contribution ? ` · 成果${contributionText(contribution.gate_status)} · 耗时 ${contribution.model_receipt.elapsed_ms} ms` : " · 尚无成果回执"}</small></article>; })}</div></details>}
        <section className="adaptive-panel adaptive-receipts-panel">
          <header><h3>执行回执与采用结果</h3><small>{run.worker_runs.length ? `${run.worker_runs.length} 条执行回执` : "尚无执行回执"}</small></header>
          {(run.worker_runs.length > 0 || run.contributions.length > 0) && <div className="adaptive-receipt-list">
            {run.worker_runs.map((worker) => {
              const contributions = run.contributions.filter((item) => item.worker_run_id === worker.worker_run_id && item.branch_id === worker.branch_id);
              return <article key={worker.worker_run_id} className={worker.output_used ? "" : "is-warning"}>
                <b>{run.branches.find((branch) => branch.branch_id === worker.branch_id)?.title ?? "工作包"} · {statusText(worker.outcome)}</b>
                <span>{worker.summary}</span>
                <small>{worker.model_called ? "模型已调用" : "未调用"} · {worker.output_used ? "已采用" : "未采用"} · 耗时 {worker.elapsed_ms} ms</small>
                {worker.error && <p className="adaptive-receipt-error">{worker.error}</p>}
                {contributions.map((item) => <small key={item.contribution_id}>成果{contributionText(item.gate_status)} · {item.evidence_anchors.length ? `${item.evidence_anchors.length} 处原文定位` : "原文定位待补"}</small>)}
                <details><summary>来源与采用详情</summary><p>{worker.source_file_refs.map(fileLabel).join("、") || "批准来源未显示"}</p>{contributions.map((item) => <div key={item.contribution_id}><p>{item.summary}</p><small>{item.approved_file_refs.map(fileLabel).join("、") || "批准来源未显示"}</small></div>)}</details>
              </article>;
            })}
            {run.contributions.filter((item) => !run.worker_runs.some((worker) => worker.worker_run_id === item.worker_run_id && worker.branch_id === item.branch_id)).map((item) => <article key={item.contribution_id} className={item.gate_status === "adopted" ? "" : "is-warning"}><b>成果{contributionText(item.gate_status)}</b><span>{item.summary}</span><small>{item.approved_file_refs.map(fileLabel).join("、") || "批准来源未显示"} · {item.evidence_anchors.length} 处原文定位</small></article>)}
          </div>
          }
          {!run.worker_runs.length && !run.contributions.length && <p className="adaptive-empty">尚未有执行回执。</p>}
        </section>
        <details className="adaptive-disclosure adaptive-artifacts"><summary>成果版本 · {run.artifact_versions.length} 个<IconChevronDown aria-hidden="true" /></summary><div className="adaptive-version-list">{run.artifact_versions.length ? run.artifact_versions.map((artifact) => <article key={`${artifact.artifact_id}:${artifact.version}`}><b>v{artifact.version}</b><span>{artifact.summary}</span><small>{artifact.finding_count} 条发现 · {run.last_commit?.artifact_version === artifact.version ? "当前提交" : artifact.status === "draft" ? "已保留草稿" : "历史保留"}</small></article>) : <p className="adaptive-empty">尚未生成成果版本。</p>}</div></details>
      </div>
    </section>;
  return inline ? content : <div className="adaptive-workbench-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>{content}</div>;
}

function AgentCapabilitiesSurface({
  files,
  run,
  taskPointer,
  taskPointerError,
  sessionRuns,
  sessionsOpen,
  historyLoading,
  selectedRunCurrent,
  instruction,
  setInstruction,
  outputPreference,
  setOutputPreference,
  instructionInputRef,
  newTaskDraft,
  starting,
  controlBusy,
  connection,
  error,
  onStartTask,
  onControl,
  onContinueTask,
  onCurrentTask,
  onRetryTaskPointer,
  onExecuteWorkers,
  onRefreshSessions,
  onToggleSessions,
  onSelectSession,
  onNewTask,
  onChooseAction,
  reviewRequest,
  onReview,
  onOpenFile,
  onCloseReview,
}: {
  files: HarnessFile[];
  run: HarnessRun | null;
  taskPointer: TaskPointer | null;
  taskPointerError: string;
  sessionRuns: HarnessRun[];
  sessionsOpen: boolean;
  historyLoading: boolean;
  selectedRunCurrent: boolean | null;
  instruction: string;
  setInstruction: (value: string) => void;
  outputPreference: OutputPreference;
  setOutputPreference: (value: OutputPreference) => void;
  instructionInputRef: RefObject<HTMLTextAreaElement | null>;
  newTaskDraft: boolean;
  starting: boolean;
  controlBusy: LoopCommand | null;
  connection: ConnectionState;
  error: string;
  onStartTask: (instruction: string) => Promise<boolean>;
  onControl: (command: LoopCommand, options?: LoopControlOptions) => Promise<boolean>;
  onContinueTask: (branchId: string, instruction?: string) => Promise<boolean>;
  onCurrentTask: () => Promise<boolean>;
  onRetryTaskPointer: () => void;
  onExecuteWorkers: () => Promise<boolean>;
  onRefreshSessions: () => void;
  onToggleSessions: () => void;
  onSelectSession: (snapshot: HarnessRun) => void;
  onNewTask: () => void;
  onChooseAction: () => void;
  reviewRequest: EvidenceReviewRequest | null;
  onReview: (request: EvidenceReviewRequest) => void;
  onOpenFile: (file: HarnessFile) => void;
  onCloseReview: () => void;
}) {
  const sessionTaskCount = new Set(sessionRuns.map((item) => item.task_id)).size;
  const isReadOnly = selectedRunCurrent !== true;
  const [activeTab, setActiveTab] = useState<"progress" | "collaboration">("progress");
  const [showExecutionDetails, setShowExecutionDetails] = useState(false);
  const [showResult, setShowResult] = useState(false);
  const [showVersions, setShowVersions] = useState(false);
  const [focusCollaborationReviews, setFocusCollaborationReviews] = useState(false);
  const [showSteer, setShowSteer] = useState(false);
  const [steerDirection, setSteerDirection] = useState("");
  const surfaceRef = useRef<HTMLElement | null>(null);
  const detailRef = useRef<HTMLElement | null>(null);
  const detailReturnRef = useRef<HTMLElement | null>(null);
  const detailOpen = showResult || showVersions;
  useEffect(() => { if (activeTab === "progress") setFocusCollaborationReviews(false); }, [activeTab]);
  const closeDetail = () => { setShowResult(false); setShowVersions(false); };
  useEffect(() => {
    if (detailOpen) detailRef.current?.focus();
    else if (detailReturnRef.current?.isConnected) detailReturnRef.current.focus({ preventScroll: true });
  }, [detailOpen, showResult, showVersions]);
  useEffect(() => {
    if (!detailOpen || reviewRequest) return;
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") { event.preventDefault(); closeDetail(); } };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [detailOpen, reviewRequest]);
  useEffect(() => {
    surfaceRef.current?.scrollIntoView({ block: "start", behavior: "instant" });
  }, [activeTab, showExecutionDetails, detailOpen, run?.run_id]);
  useEffect(() => {
    setActiveTab(window.location.hash === "#adaptive-swarm" ? "collaboration" : "progress");
    setShowExecutionDetails(false);
    setShowResult(false);
    setShowVersions(false);
    setFocusCollaborationReviews(false);
    detailReturnRef.current = null;
    setShowSteer(false);
    setSteerDirection("");
  }, [run?.run_id]);
  const openCollaboration = () => {
    setFocusCollaborationReviews(false);
    setActiveTab("collaboration");
    window.history.replaceState(null, "", "#adaptive-swarm");
  };
  const openCollaborationReview = () => {
    openCollaboration();
    setFocusCollaborationReviews(true);
  };
  const openNewTask = () => {
    // Repeated drafts keep a null Run ID, so the Run-change effect cannot reset this view.
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
    setActiveTab("progress");
    setShowExecutionDetails(false);
    setShowResult(false);
    setShowVersions(false);
    setShowSteer(false);
    setSteerDirection("");
    onNewTask();
  };
  const moveTab = (direction: 1 | -1) => {
    const next = activeTab === "progress" ? "collaboration" : "progress";
    setActiveTab(next);
    window.history.replaceState(null, "", next === "collaboration" ? "#adaptive-swarm" : window.location.pathname);
    window.requestAnimationFrame(() => document.getElementById(next === "collaboration" ? "agent-collaboration-tab" : "agent-progress-tab")?.focus());
  };
  const status = connection === "offline" ? "服务离线" : connection === "reconnecting" ? "正在恢复" : connection === "live" ? "实时连接" : "资料可用";
  const pendingDecisionRequests = run ? uniqueDecisionRequests([
    ...run.rounds.flatMap((round) => round.next_step?.decision_requests ?? []),
    ...run.decision_requests,
  ]).filter((request) => ["pending", "deferred"].includes(request.state ?? "pending")) : [];
  const waitingBranches = run?.branches.filter((branch) => branch.status === "waiting_input").sort((left, right) => left.title.localeCompare(right.title)) ?? [];
  const completedBranches = run?.branches.filter((branch) => branch.status === "completed").length ?? 0;
  const uncoveredRequirements = run ? Array.from(new Map(
    run.rounds.flatMap((round) => round.uncovered_requirements).map((item) => [item.title, item]),
  ).values()) : [];
  const pendingWorkLabel = [
    waitingBranches.length ? `${waitingBranches.length} 个分支等待继续` : "",
    uncoveredRequirements.length ? `${uncoveredRequirements.length} 项缺少资料来源` : "",
  ].filter(Boolean).join(" · ");
  const decisionReviewItems = run ? pendingDecisionRequests.map((request) => {
    for (const round of [...run.rounds].reverse()) {
      const resolution = (round.next_step?.evidence_resolutions ?? []).find((item) => request.resolution_id ? item.resolution_id === request.resolution_id : item.decision_request?.request_id === request.request_id);
      if (resolution) {
        const branch = run.branches.find((item) => item.branch_id === (resolution.branch_id ?? request.branch_id));
        return resolutionReviewRequest(resolution, round.round_number, branch?.title ?? null, run.decision_records, pendingDecisionRequests);
      }
      const finding = round.result?.findings.find((item) => item.finding_id === request.finding_id || item.decision_request?.request_id === request.request_id);
      if (finding) return findingReviewRequest(finding, round.result?.findings.indexOf(finding) ?? 0, round.round_number, run.decision_records, pendingDecisionRequests);
    }
    const artifactFinding = run.artifact_versions.flatMap((artifact) => artifact.findings).find((item) => item.finding_id === request.finding_id || item.decision_request?.request_id === request.request_id);
    if (artifactFinding) return findingReviewRequest(artifactFinding, 0, run.current_round || null, run.decision_records, pendingDecisionRequests);
    return null;
  }).filter((item): item is EvidenceReviewRequest => item !== null).sort((left, right) => left.title.localeCompare(right.title)) : [];
  const primaryDecision = decisionReviewItems[0] ?? null;
  const primaryDecisionDeferred = primaryDecision?.decisionRequest?.state === "deferred";
  const needsAttention = pendingDecisionRequests.length > 0;
  const artifactChecking = Boolean(run && run.artifact_versions.length > 0 && ["queued", "indexing", "planning", "running", "analyzing"].includes(run.status) && !needsAttention && waitingBranches.length === 0);
  useEffect(() => {
    if (window.location.hash === "#adaptive-swarm") setActiveTab("collaboration");
  }, []);
  const currentArtifact = run?.artifact_versions.find((item) => item.version === run.last_commit?.artifact_version) ?? run?.artifact_versions.at(-1);
  const openVersions = () => { detailReturnRef.current = document.activeElement as HTMLElement; setShowVersions(true); setShowResult(false); };
  const openResult = () => { detailReturnRef.current = document.activeElement as HTMLElement; setShowResult(true); setShowVersions(false); };
  const reviewBranch = (branch: LoopBranch) => {
    if (!run) return;
    const decision = decisionReviewItems.find((item) => item.affectedBranchIds.includes(branch.branch_id) || item.decisionRequest?.branch_id === branch.branch_id);
    if (decision) { onReview(decision); return; }
    if (TERMINAL_STATUSES.has(run.status)) { void onContinueTask(branch.branch_id); return; }
    const round = [...run.rounds].reverse().find((item) => item.branch_ids.includes(branch.branch_id)) ?? run.rounds.at(-1);
    if (round) onReview(branchReviewRequest(branch, round.evidence_gaps, round, run));
  };
  return <section ref={surfaceRef} className={`agent-capabilities-surface${detailOpen ? " is-detail-view" : showExecutionDetails && activeTab === "progress" ? " is-record-view" : ""}${activeTab === "collaboration" && !detailOpen ? " is-collaboration-view" : ""}`} data-testid="agent-capabilities-surface">
    <header className="agent-capabilities-toolbar">
      {detailOpen ? <button type="button" className="cap-back" onClick={closeDetail}><IconArrowLeft />{showExecutionDetails ? "返回执行记录" : "返回任务进展"}</button> : showExecutionDetails && activeTab === "progress" ? <button type="button" className="cap-back" onClick={() => setShowExecutionDetails(false)}><IconArrowLeft />返回任务进展</button> : <a className="cap-back" href="/"><IconArrowLeft />返回办公资料库</a>}
      <div className="cap-task-heading">{run ? <details className="cap-task-goal" key={run.run_id}><summary aria-label="查看完整任务目标"><h1 className="agent-current-task"><span className="sr-only">当前任务：</span>{run.contract.goal}</h1><IconChevronDown aria-hidden="true" /></summary><div className="cap-goal-content"><b>任务目标</b><p>{run.contract.goal}</p></div></details> : <h1>Agent 能力工作台</h1>}</div>
      <div className="agent-capabilities-toolbar-actions">{run && <button type="button" onClick={onToggleSessions} aria-expanded={sessionsOpen} aria-label="任务会话">{selectedRunCurrent === false ? "历史" : selectedRunCurrent === true ? "当前" : "核对中"} Run {run.run_sequence}<IconChevronDown /></button>}<b className={`cap-run-state is-${run?.status ?? connection}`} title={status}><IconClock />{run ? statusLabel(run.status) : status}</b><button type="button" className="new-task-button icon-action" title="新建任务" aria-label="新建任务" onClick={openNewTask} disabled={starting}><IconPlus /></button>{!run && <button type="button" onClick={onToggleSessions} aria-label="任务会话"><IconClock />历史会话{sessionTaskCount ? ` ${sessionTaskCount}` : ""}</button>}</div>
    </header>
    {sessionsOpen && <SessionHistory runs={sessionRuns} activeRunId={run?.run_id ?? null} loading={historyLoading} onRefresh={onRefreshSessions} onSelect={(snapshot) => onSelectSession(snapshot)} />}
    {newTaskDraft && <p className="new-task-banner" role="status"><IconPlus aria-hidden="true" /><span><b>新任务草稿</b>上一任务不会停止或删除，可从历史会话返回。填写目标并启动后，才会创建新的服务端任务。</span></p>}
    {selectedRunCurrent === false && run && <p className="read-only-banner" role="status"><IconEye aria-hidden="true" />历史 Run 只读查看，不接收实时事件，也不会执行控制、决策或启动新任务。</p>}
    {taskPointerError && <p className="cap-pointer-notice" role="alert">{taskPointerError}<button type="button" onClick={onRetryTaskPointer}>重试任务状态</button></p>}
    {selectedRunCurrent === false && <p className="cap-pointer-notice">当前任务已进入其他 Run。<button type="button" disabled={starting} onClick={() => void onCurrentTask()}>打开当前记录</button></p>}
    <div className="cap-content-shell">
    {!detailOpen && <div className="cap-page-intro"><h2>{showExecutionDetails && activeTab === "progress" ? "执行记录" : "任务进展"}</h2><p>{run ? needsAttention ? `已保留现有成果，${pendingDecisionRequests.length} 项等待你确认` : pendingWorkLabel || (run.status === "completed" ? "本次执行已结束，成果仍需复核" : artifactChecking ? "成果已生成，核对进行中" : "正在推进当前任务") : "新任务"}</p></div>}
    <div className="agent-capability-tabs" role="tablist" aria-label="Agent 能力视图" hidden={detailOpen}>
      <button id="agent-progress-tab" type="button" role="tab" tabIndex={activeTab === "progress" ? 0 : -1} aria-selected={activeTab === "progress"} aria-controls="agent-progress-panel" data-testid="agent-progress-tab" onKeyDown={(event) => { if (event.key === "ArrowRight" || event.key === "ArrowLeft") { event.preventDefault(); moveTab(event.key === "ArrowRight" ? 1 : -1); } }} onClick={() => { setActiveTab("progress"); window.history.replaceState(null, "", window.location.pathname); }}><IconRoute aria-hidden="true" /><span>执行进展</span><small>Agent Control Loop</small></button>
      <button id="agent-collaboration-tab" type="button" role="tab" tabIndex={activeTab === "collaboration" ? 0 : -1} aria-selected={activeTab === "collaboration"} aria-controls="adaptive-swarm" data-testid="agent-collaboration-tab" onKeyDown={(event) => { if (event.key === "ArrowRight" || event.key === "ArrowLeft") { event.preventDefault(); moveTab(event.key === "ArrowRight" ? 1 : -1); } }} onClick={() => { setActiveTab("collaboration"); window.history.replaceState(null, "", "#adaptive-swarm"); }}><IconGitCommit aria-hidden="true" /><span>协作方式</span><small>Adaptive Swarm</small></button>
    </div>
    {activeTab === "progress" && <section id="agent-progress-panel" hidden={detailOpen} className="agent-capability-panel agent-capability-progress" role="tabpanel" data-testid="agent-control-loop-capability" aria-labelledby="agent-progress-tab">
      {taskPointerError && <p className="agent-capabilities-error" role="alert"><IconAlertTriangle aria-hidden="true" />{taskPointerError}</p>}
      {run && !showExecutionDetails && <CapabilityProgress run={run} files={files} primaryDecision={primaryDecision} decisions={decisionReviewItems} readOnly={isReadOnly} busy={starting || controlBusy !== null} onReview={onReview} onReviewBranch={reviewBranch} onCollaboration={openCollaboration} onCollaborationReview={openCollaborationReview} onResult={openResult} />}
      {!run && <div className="agent-capability-task-input"><TaskModeSwitch actionMode={false} onChange={(actionMode) => { if (actionMode) onChooseAction(); }} disabled={starting} /><label htmlFor="agent-capability-instruction">你想推进什么工作？</label><textarea ref={instructionInputRef} id="agent-capability-instruction" value={instruction} onChange={(event) => setInstruction(event.target.value)} placeholder="描述任务目标、关注的问题和预期成果" aria-label="任务指令" /><OutputAgreement value={outputPreference} onChange={setOutputPreference} disabled={starting} /><footer><div className="cap-draft-scope"><span><IconFolder aria-hidden="true" />{files.length} 份办公资料</span><span><IconShieldCheck aria-hidden="true" />原始资料只读</span></div><button type="button" aria-label="启动 Control Loop" onClick={() => void onStartTask(instruction)} disabled={starting || instruction.trim().length < 3}><IconSend aria-hidden="true" />{starting ? "正在启动" : "开始工作"}</button></footer></div>}
      {run && !showExecutionDetails && <footer className="cap-progress-links"><button type="button" className="agent-execution-details-toggle" aria-expanded={false} onClick={() => setShowExecutionDetails(true)}><IconRoute />查看完整执行记录</button><button type="button" onClick={openVersions}><IconClock />查看版本历史</button></footer>}
      {run && showExecutionDetails && <div className="agent-execution-details" data-testid="agent-execution-details"><CapabilityExecutionRecord run={run} files={files} decisions={decisionReviewItems} onReview={onReview} onReviewBranch={reviewBranch} readOnly={isReadOnly} onVersions={openVersions} /><details className="cap-protocol-record"><summary>控制与完整审计记录<IconChevronDown /></summary><LoopView run={run} taskPointer={taskPointer} taskPointerError={taskPointerError} files={files} controlBusy={controlBusy} onControl={onControl} onReview={onReview} onStartTask={onStartTask} onContinueTask={onContinueTask} onOpenCurrentTask={onCurrentTask} onRetryTaskPointer={onRetryTaskPointer} onExecuteWorkers={onExecuteWorkers} onOpenAdaptiveWorkbench={openCollaboration} adaptiveActionLabel={run.topology_admission ? "跳到 Adaptive Swarm" : "查看 Adaptive Swarm 能力"} readOnly={isReadOnly} starting={starting} /></details></div>}
    </section>}
    {activeTab === "collaboration" && <section id="adaptive-swarm" hidden={detailOpen} className="agent-capability-panel agent-capability-collaboration" role="tabpanel" data-testid="adaptive-swarm-capability" aria-labelledby="agent-collaboration-tab">
      {run ? <CollaborationOverview run={run} files={files} readOnly={isReadOnly} starting={starting} focusReviews={focusCollaborationReviews} onExecuteWorkers={onExecuteWorkers} onOpenHistory={onToggleSessions} onReviewPrimary={primaryDecision ? () => onReview(primaryDecision) : waitingBranches[0] ? () => reviewBranch(waitingBranches[0]) : undefined} onProgress={() => { setActiveTab("progress"); setFocusCollaborationReviews(false); window.history.replaceState(null, "", window.location.pathname); }} /> : <div className="agent-capability-empty"><IconRoute aria-hidden="true" /><p>等待当前服务端状态；不会填充演示拓扑或伪造协作回执。</p></div>}
    </section>}
    {run && showVersions && <section ref={detailRef} tabIndex={-1} className="cap-versions" aria-label="版本历史"><header><h3>版本历史</h3><button type="button" aria-label="关闭版本历史" onClick={closeDetail}><IconX /></button></header>{run.artifact_versions.length ? run.artifact_versions.map((artifact) => <article key={artifact.artifact_id + artifact.version}><IconFileDescription /><div><b>{artifact.title} v{artifact.version}</b><p>{artifact.summary}</p><small>第 {artifact.round_number} 轮 · {artifact.finding_count} 条发现 · {artifact.version === currentArtifact?.version ? "当前成果" : "历史保留"}</small></div><button type="button" disabled={isReadOnly || starting || controlBusy !== null || run.status !== "completed" || !run.last_commit || artifact.version === run.last_commit.artifact_version} onClick={() => void onControl("rollback", { artifactVersion: artifact.version })}><IconRefresh />恢复此版本</button></article>) : <p>尚无成果版本</p>}</section>}
    {run && showResult && <section ref={detailRef} tabIndex={-1} className="cap-result-detail" aria-label="当前成果详情"><header><h3>当前成果</h3><button type="button" aria-label="关闭成果详情" onClick={closeDetail}><IconX /></button></header><ResultView result={run.result} artifacts={run.artifact_versions} workspaceArtifacts={run.workspace_artifacts} receipts={run.effect_receipts} reconciliation={run.narrative_reconciliation} commit={run.last_commit} decisions={run.decision_records} decisionRequests={run.decision_requests} files={files} onOpenFile={onOpenFile} onReview={onReview} onStartTask={onStartTask} starting={starting} readOnly={isReadOnly} /></section>}
    {error && <p className="agent-capabilities-error" role="alert"><IconAlertTriangle aria-hidden="true" />{error}</p>}
    </div>
    {run && <footer className="cap-control-footer" aria-label="运行控制">
      <button type="button" disabled={isReadOnly || controlBusy !== null || starting || TERMINAL_STATUSES.has(run.status) || run.status === "waiting_input" || !["running", "paused", "pause_requested"].includes(run.control_state)} onClick={() => void onControl(["paused", "pause_requested"].includes(run.control_state) ? "resume" : "pause")}>
        {run.control_state === "paused" ? <IconPlayerPlay /> : <IconPlayerPause />}{run.control_state === "pause_requested" ? "撤销暂停请求" : run.control_state === "paused" ? "继续运行" : "暂停运行"}
      </button>
      <button type="button" disabled={isReadOnly || controlBusy !== null || starting || TERMINAL_STATUSES.has(run.status) || ["stop_requested", "stopped"].includes(run.control_state)} aria-expanded={showSteer} onClick={() => setShowSteer((value) => !value)}><IconAdjustments />调整下一轮</button>
      <button type="button" className="is-stop" disabled={isReadOnly || controlBusy !== null || starting || TERMINAL_STATUSES.has(run.status)} onClick={() => void onControl("stop")}><IconPlayerStop />停止并保留成果</button>
      <small>{run.budget.stop_reason ? `停止原因：${run.budget.stop_reason}` : `已用 ${Math.ceil(run.budget.elapsed_ms / 1000)} 秒 · ${run.budget.model_calls_used} 次模型调用`} · {status}</small>
      {showSteer && <form className="cap-steer-form" onSubmit={async (event) => { event.preventDefault(); if (await onControl("steer", { instruction: steerDirection.trim() })) { setSteerDirection(""); setShowSteer(false); } }}><label htmlFor="cap-steer-direction">下一轮方向</label><input id="cap-steer-direction" value={steerDirection} onChange={(event) => setSteerDirection(event.target.value)} disabled={isReadOnly || controlBusy !== null || TERMINAL_STATUSES.has(run.status)} /><button type="submit" disabled={isReadOnly || controlBusy !== null || starting || TERMINAL_STATUSES.has(run.status) || steerDirection.trim().length < 3}><IconCheck />记录调整</button></form>}
    </footer>}
    {reviewRequest && <EvidenceReviewDialog request={reviewRequest} files={files} onClose={onCloseReview} onOpenFile={onOpenFile} onStartTask={onStartTask} onContinueTask={onContinueTask} onControl={onControl} starting={starting} controlBusy={controlBusy} readOnly={isReadOnly} terminalRun={Boolean(run && TERMINAL_STATUSES.has(run.status))} />}
  </section>;
}

function TaskModeSwitch({ actionMode, onChange, disabled }: { actionMode: boolean; onChange: (actionMode: boolean) => void; disabled: boolean }) {
  return <div className="task-mode-switch" role="group" aria-label="任务方式">
    <button type="button" aria-pressed={!actionMode} disabled={disabled} onClick={() => onChange(false)}><IconSearch aria-hidden="true" />分析资料</button>
    <button type="button" aria-pressed={actionMode} disabled={disabled} onClick={() => onChange(true)}><IconShieldCheck aria-hidden="true" />办理事项</button>
  </div>;
}

function OutputAgreement({ value, onChange, disabled }: { value: OutputPreference; onChange: (value: OutputPreference) => void; disabled: boolean }) {
  return <fieldset className="output-agreement" disabled={disabled}><legend>输出方式</legend><div>
    {([["auto", "按任务要求"], ["analysis_only", "仅页面分析"], ["workspace_files_allowed", "允许生成文件"]] as const).map(([mode, label]) =>
      <label key={mode} className={value === mode ? "is-selected" : ""}><input type="radio" name="output-preference" value={mode} checked={value === mode} onChange={() => onChange(mode)} /><span>{label}</span></label>)}
  </div></fieldset>;
}

function TaskDeliveryLedger({ run, onReview, onResult, onReviewBranch, readOnly, outcomeOnly = false, showOutcome = true, pendingFirst = false }: {
  run: HarnessRun; onReview: (request: EvidenceReviewRequest) => void; onResult: () => void;
  onReviewBranch: (branch: LoopBranch) => void; readOnly: boolean;
  outcomeOnly?: boolean; showOutcome?: boolean; pendingFirst?: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const artifact = run.artifact_versions.find((item) => item.version === run.last_commit?.artifact_version) ?? run.artifact_versions.at(-1);
  const unfinished = run.branches.filter(branch => branch.status !== "completed");
  const branches = pendingFirst ? (expanded ? [...unfinished, ...run.branches.filter(branch => branch.status === "completed")] : unfinished) : expanded ? run.branches : run.branches.slice(0, 3);
  const hiddenCount = pendingFirst ? run.branches.length - unfinished.length : Math.max(0, run.branches.length - 3);
  const deferred = new Set(run.rounds.at(-1)?.deferred_requirements.map((item) => item.title) ?? []);
  const ready = new Set(run.rounds.at(-1)?.next_step?.ready_branch_ids ?? []);
  const fileCount = run.workspace_artifacts.length;
  const passedCount = run.workspace_artifacts.filter((item) => item.verifier_status === "passed").length;
  const blockedBusiness = run.workspace_artifacts.find((item) => item.business_gate_outcome && item.business_gate_outcome.status !== "passed")?.business_gate_outcome;
  const delivery = fileCount
    ? `${fileCount} 份成果文件已生成，${passedCount} 份通过文件检查`
    : artifact ? `${artifact.title} v${artifact.version} · ${artifact.status === "draft" ? "草稿已保留" : "已保留"}`
    : run.parent_run_id ? "本次尚未生成新成果，上一条记录的成果保持保留" : "尚未生成成果";
  return <section className="task-delivery-ledger" data-testid="task-delivery-ledger" aria-label="任务交付清单">
    {showOutcome ? <header><div><h3>当前成果</h3><p>{delivery} · 业务结论仍需复核</p></div><button type="button" onClick={onResult} disabled={!artifact && !fileCount}><IconFileDescription />查看成果</button></header> : <header><h3>{pendingFirst ? "待完成工作" : "工作项"}</h3><span>{pendingFirst ? unfinished.length : run.branches.length} 项</span></header>}
    {showOutcome && blockedBusiness && <p className="delivery-business-warning" role="status"><IconAlertTriangle /><span><b>{blockedBusiness.decision}</b> · 文件检查不代表业务批准</span></p>}
    {!outcomeOnly && (!branches.length ? <p>{TERMINAL_STATUSES.has(run.status) ? "本次执行已结束，未形成工作项记录。" : "正在整理本次工作项，暂无需操作。"}</p> : <div className="task-delivery-rows">{branches.map((branch) => {
      const findings = artifact?.findings.filter((item) => item.affected_branch_ids.includes(branch.branch_id)) ?? [];
      const worker = [...run.worker_runs].reverse().find((item) => item.branch_id === branch.branch_id);
      const disputed = branch.status === "waiting_input" && worker?.dependency_assessments.some((item) => item.verdict !== "supported");
      return <article key={branch.branch_id} className={pendingFirst ? "has-inline-action" : undefined}><details><summary><h4>{branch.title}</h4><span className={`delivery-state is-${branch.status}`}>{disputed ? "交叉核对待复核" : ready.has(branch.branch_id) && run.status === "waiting_input" ? "就绪，尚未派发" : deferred.has(branch.title) ? "已延后" : branchStatusLabel(branch.status)}</span><IconChevronDown aria-hidden="true" /></summary><div className="delivery-detail"><p>{findings[0]?.fact_summary || findings[0]?.title || "尚无绑定到此工作项的已保存发现"}</p><small>{findings.length} 条已保存发现 · {branch.verified_file_refs.length} 份来源已核对{worker?.repair_count ? " · 已局部重试 1 次" : ""}</small><div className="delivery-actions">{findings[0] && <button type="button" onClick={() => onReview(findingReviewRequest(findings[0], 0, branch.round_number, run.decision_records, run.decision_requests))}><IconEye />核对依据</button>}{!pendingFirst && ["waiting_input", "failed", "stopped"].includes(branch.status) && <button type="button" disabled={readOnly} onClick={() => onReviewBranch(branch)}><IconArrowRight />{disputed ? "复核分歧" : "处理此项"}</button>}</div></div></details>{pendingFirst && ["waiting_input", "failed", "stopped"].includes(branch.status) && <button className="delivery-inline-action" type="button" title={`处理：${branch.title}`} aria-label={`处理：${branch.title}`} disabled={readOnly} onClick={() => onReviewBranch(branch)}><IconArrowRight aria-hidden="true" /></button>}</article>;
    })}</div>)}
    {!outcomeOnly && hiddenCount > 0 && <button type="button" className="delivery-expand" onClick={() => setExpanded((value) => !value)} aria-expanded={expanded}>{expanded ? "收起工作项" : pendingFirst ? `查看 ${hiddenCount} 项已完成工作` : `查看其余 ${hiddenCount} 个工作项`}<IconChevronDown /></button>}
  </section>;
}

function WorkerReviewReceipts({ run, files }: { run: HarnessRun; files: HarnessFile[] }) {
  const workers = run.worker_runs.filter((item) => item.model_called && item.work_role);
  if (!workers.length) return null;
  const roles: Record<string, string> = { source_analysis: "来源分析", dependency_review: "交叉核对", synthesis_review: "核对与综合" };
  return <section className="worker-review-receipts" aria-label="工作分工与交叉核对" data-testid="worker-review-receipts"><header><h4>工作分工与交叉核对</h4><span>模型核对意见，不是独立真值验证</span></header>{workers.map((worker) => <details key={worker.worker_run_id} open={worker.dependency_assessments.some((item) => item.verdict !== "supported")}>
    <summary><b>{run.branches.find((item) => item.branch_id === worker.branch_id)?.title ?? "工作包"}</b><span>{roles[worker.work_role ?? ""]} · {worker.output_used ? "已采用" : "未采用"}{worker.repair_count ? " · 已局部重试 1 次" : ""}</span><IconChevronDown /></summary>
    {worker.error && <p className="review-receipt-warning">{worker.error}</p>}
    {!worker.dependency_assessments.length && <p>{worker.work_role === "source_analysis" ? "独立核对本工作包批准来源。" : "尚未形成合格的逐项核对回执。"}</p>}
    {worker.dependency_assessments.map((assessment) => {
      const parent = run.contributions.find((item) => item.contribution_id === assessment.contribution_id);
      return <div key={assessment.contribution_id} className={`handoff-assessment is-${assessment.verdict}`}><b>{run.branches.find((item) => item.branch_id === parent?.branch_id)?.title ?? "前序成果"} · {assessment.verdict === "supported" ? "模型认为有依据" : assessment.verdict === "conflict" ? "模型提出冲突，待复核" : "依据不足，未采用"}</b><p>{assessment.explanation}</p>{assessment.evidence_anchors.map((anchor, index) => <blockquote key={index}><small>{files.find((file) => file.file_ref === anchor.file_ref)?.display_label ?? "批准来源"} · 第 {anchor.start}–{anchor.end} 行</small>{anchor.excerpt}</blockquote>)}</div>;
    })}
  </details>)}</section>;
}

function CapabilityBoundarySummary({ run, primaryDecision, decisions, readOnly }: { run: HarnessRun; primaryDecision: EvidenceReviewRequest | null; decisions: EvidenceReviewRequest[]; readOnly: boolean }) {
  const latest = run.rounds.at(-1);
  const pending = run.decision_requests.filter((item) => ["pending", "deferred"].includes(item.state ?? "pending")).length;
  const business = run.workspace_artifacts.find((item) => item.business_gate_outcome && item.business_gate_outcome.status !== "passed")?.business_gate_outcome;
  const ready = new Set(latest?.next_step?.ready_branch_ids ?? []);
  const notices = projectCopilotBoundaries({
    readOnly, terminal: TERMINAL_STATUSES.has(run.status), status: run.status, controlState: run.control_state,
    candidateCount: primaryDecision?.resolution?.status === "ambiguous" ? primaryDecision.resolution.candidates.length : 0,
    hasDecision: Boolean(primaryDecision), unavailableDecisions: Math.max(0, pending - decisions.length),
    readyWorkers: run.status === "waiting_input" && run.topology_admission?.mode === "adaptive_readonly_workers" ? run.branches.filter((branch) => ready.has(branch.branch_id)).length : 0,
    waitingBranch: run.branches.some((branch) => branch.status === "waiting_input" || (TERMINAL_STATUSES.has(run.status) && ["failed", "stopped"].includes(branch.status))),
    businessDecision: business?.decision ?? null, businessInvalid: business?.status === "invalid",
  });
  return <section className="copilot-boundary-summary" aria-label="人机共驾边界" data-testid="copilot-boundary-summary"><header><h3><IconShieldCheck />人机共驾边界</h3><span>原资料只读 · 不执行外部动作</span></header><dl>{notices.map((notice) => <div key={notice.key} className={`is-${notice.tone}`} data-boundary={notice.key}><dt>{notice.title}</dt><dd><p><b>Agent</b>{notice.agent}</p><p><b>你</b>{notice.human}</p><small>{notice.limit}</small></dd></div>)}</dl></section>;
}

function CapabilityProgress({ run, files, primaryDecision, decisions, readOnly, busy, onReview, onReviewBranch, onCollaboration, onCollaborationReview, onResult }: {
  run: HarnessRun;
  files: HarnessFile[];
  primaryDecision: EvidenceReviewRequest | null;
  decisions: EvidenceReviewRequest[];
  readOnly: boolean;
  busy: boolean;
  onReview: (request: EvidenceReviewRequest) => void;
  onReviewBranch: (branch: LoopBranch) => void;
  onCollaboration: () => void;
  onCollaborationReview: () => void;
  onResult: () => void;
}) {
  const latest = run.rounds.at(-1);
  const terminal = TERMINAL_STATUSES.has(run.status);
  const waiting = run.branches.filter((branch) => branch.status === "waiting_input");
  const readyBranchIds = new Set(latest?.next_step?.ready_branch_ids ?? []);
  const readyBranches = run.branches.filter((branch) => readyBranchIds.has(branch.branch_id));
  const hasWave = run.topology_admission?.mode === "adaptive_readonly_workers" && run.status === "waiting_input" && readyBranches.length > 0;
  const artifact = run.artifact_versions.find((item) => item.version === run.last_commit?.artifact_version) ?? run.artifact_versions.at(-1);
  const fileLabel = (ref: string) => files.find((file) => file.file_ref === ref)?.display_label ?? "批准来源";
  const sourceChoice = primaryDecision?.resolution?.status === "ambiguous";
  const primaryBranch = waiting[0] ?? (terminal ? run.branches.find((branch) => ["stopped", "failed"].includes(branch.status)) : undefined);
  const primaryWorker = [...run.worker_runs].reverse().find((worker) => worker.branch_id === primaryBranch?.branch_id);
  const handoffReview = primaryWorker?.dependency_assessments.some((item) => item.verdict !== "supported");
  const ambiguousWorker = !terminal && primaryWorker?.outcome === "ambiguous";
  const viewWorkerReview = !primaryDecision && !hasWave && (handoffReview || ambiguousWorker);
  const attentionFileRefs = primaryDecision?.fileRefs ?? (hasWave ? Array.from(new Set(readyBranches.flatMap((branch) => branch.input_file_refs))) : primaryBranch?.input_file_refs ?? []);
  const narrativeHeld = run.narrative_reconciliation?.authority === "deterministic_outcome"
    && run.narrative_reconciliation.model_disposition !== "adopted"
    && run.effect_receipts.some((receipt) => receipt.receipt_id === run.narrative_reconciliation?.effect_receipt_id
      && receipt.status === "passed" && run.workspace_artifacts.some((item) => item.verifier_status === "passed" && receipt.artifact_ids.includes(item.artifact_id)));
  const stages = [
    { title: "读取资料", done: Boolean(latest?.input_file_refs.length), note: latest?.input_file_refs.length ? `${latest.input_file_refs.length} 份本轮资料` : "尚未读取" },
    { title: "拆解任务", done: Boolean(latest?.plan.length), note: latest?.plan.length ? `${latest.plan.length} 个本轮工作包` : "尚未形成计划" },
    { title: "形成结论", done: Boolean(latest?.analysis_receipt?.output_used || latest?.result), note: latest?.analysis_receipt?.output_used ? "已有采用内容" : run.contributions.length ? `${run.contributions.filter((item) => item.gate_status === "adopted").length} 份贡献已采用` : narrativeHeld ? "模型说明待复核" : "尚未采用" },
    { title: "核对依据", done: latest?.next_step?.decision === "completed", note: decisions.length ? `${decisions.length} 项待确认` : waiting.length ? `${waiting.length} 个分支待继续` : latest?.next_step?.decision === "completed" ? "本轮证据门通过" : "等待核对" },
    { title: "保留成果", done: Boolean(artifact || run.workspace_artifacts.length), note: run.workspace_artifacts.length ? `${run.workspace_artifacts.length} 份文件已生成` : artifact ? `已有 v${artifact.version}${artifact.status === "draft" ? " 草稿" : " 成果"}` : "尚未生成成果" },
  ];
  const pendingCount = run.decision_requests.filter((item) => ["pending", "deferred"].includes(item.state ?? "pending")).length;
  const incompleteDecision = pendingCount > decisions.length && !primaryDecision;
  const needAction = !incompleteDecision && Boolean(primaryDecision || hasWave || primaryBranch);
  const completed = run.branches.filter((branch) => branch.status === "completed").length;
  const allPassed = run.workspace_artifacts.length > 0 && run.workspace_artifacts.every((item) => item.verifier_status === "passed");
  const failedBusiness = run.workspace_artifacts.find((item) => item.business_gate_outcome && item.business_gate_outcome.status !== "passed")?.business_gate_outcome;
  return <section className="cap-overview" data-testid="agent-progress-summary" aria-label="执行进展摘要">
    <span className="sr-only">当前进展：{statusLabel(run.status)}</span>
    {run.workspace_artifacts.length > 0 && <section className={`cap-verified-outcome${allPassed && !failedBusiness ? " is-passed" : " is-failed"}`}><IconFileDescription /><div><b>{failedBusiness?.decision ?? (allPassed ? `${run.workspace_artifacts.length} 份成果文件已通过确定性检查` : "成果文件仍有未通过检查")}</b><p>{failedBusiness ? `${allPassed ? `${run.workspace_artifacts.length} 份成果文件已通过确定性检查` : "成果文件仍有未通过检查"}，不代表业务批准。` : "文件检查与业务复核分开，原文件未修改。"}</p></div><button type="button" onClick={onResult}>查看已生成成果<IconChevronRight /></button></section>}
    {narrativeHeld && <p className="cap-unavailable" role="status">文件已生成，可查看和下载。模型说明{run.narrative_reconciliation?.model_disposition === "rejected" ? "与文件事实冲突，未采用" : "仅保留为待复核草稿"}，不会覆盖文件结果；这不表示文件生成失败。</p>}
    <ol className="cap-stepper" aria-label="本轮执行阶段">{stages.map((stage, index) => <li key={stage.title} className={`${stage.done ? "is-done" : "is-pending"}${index === (hasWave ? 1 : 3) && needAction ? " is-attention" : ""}`}><span className="cap-step-number">{stage.done ? <IconCheck /> : index + 1}</span><b>{stage.title}</b><small>{stage.note}</small></li>)}</ol>
    {needAction ? <section className="cap-attention" aria-label="当前待办">
      <IconAlertTriangle className="cap-attention-icon" /><div className="cap-attention-copy">
        <h3>{primaryDecision ? "现在需要你确认" : hasWave ? "协作计划已就绪" : handoffReview ? "交叉核对存在分歧" : ambiguousWorker ? "引用位置尚未确定" : terminal ? "本次执行已结束，保留未完成分支" : "无需核对文件，建议重试"}</h3>
        <p>{sourceChoice ? `同一段内容匹配到 ${primaryDecision.resolution?.candidates.length} 个位置，需要你选择引用位置。` : primaryDecision ? primaryDecision.factSummary || primaryDecision.title : hasWave ? `${readyBranches.length} 个工作包等待你的协作确认，尚未派发本批 Worker。` : handoffReview ? "下游提出冲突或依据不足，综合结论暂未采用。请先查看核对意见；重试不等于分歧已解决。" : ambiguousWorker ? "同一引用有多个原文位置，当前尚无可提交的确认项。请先查看核对详情；重试不保证消除歧义。" : primaryBranch ? `${primaryBranch.title}：${terminal ? "继续时会创建同一任务的新 Run。" : "只继续这条分支，不需要修改文件或填写内容。"}` : "等待服务端更新。"}</p>
        <small>{primaryDecision?.branchTitle ? `受影响：${primaryDecision.branchTitle}。` : ""}{completed} 个已完成分支与已有成果保持保留。</small>
        {attentionFileRefs.length > 2 ? <details className="cap-source-disclosure"><summary>涉及 {attentionFileRefs.length} 份资料<IconChevronDown /></summary><div className="cap-attention-sources">{attentionFileRefs.map((ref) => <span key={ref}><IconFile />{fileLabel(ref)}</span>)}</div></details> : <div className="cap-attention-sources">{attentionFileRefs.map((ref) => <span key={ref}><IconFile />{fileLabel(ref)}</span>)}</div>}
      </div><div className="cap-attention-actions"><button type="button" className="cap-primary" disabled={busy || (readOnly && !primaryDecision && !viewWorkerReview)} onClick={() => primaryDecision ? onReview(primaryDecision) : hasWave ? onCollaboration() : viewWorkerReview ? onCollaborationReview() : primaryBranch && onReviewBranch(primaryBranch)}>{primaryDecision ? sourceChoice ? "确认引用位置" : "查看并处理" : hasWave ? "查看协作计划" : handoffReview ? "查看交叉核对" : ambiguousWorker ? "查看核对详情" : terminal ? "新建 Run 继续此分支" : "只重试此分支"}<IconArrowRight /></button>{primaryDecision && <small>{primaryDecision.decisionRequest?.state === "deferred" ? "已暂缓，仍可处理" : "确认前不会启动下一轮"}</small>}</div>
    </section> : !failedBusiness && !incompleteDecision ? <p className="cap-quiet-status"><IconCircleCheck />{terminal ? "本次执行已结束，当前没有待处理事项。" : artifact ? "成果已保留，核对进行中，暂无需操作。" : "当前没有需要你确认的事项。"}</p> : null}
    {pendingCount > decisions.length && <p className="cap-unavailable" role="status">另有 {pendingCount - decisions.length} 项待决尚未取得完整证据，暂不能确认。已有成果保留，不能用普通重试代替确认。</p>}
    {decisions.length > 1 && <details className="cap-disclosure"><summary>其余 {decisions.length - 1} 项待确认<IconChevronDown /></summary>{decisions.slice(1).map((item) => <button type="button" key={item.reviewKey} onClick={() => onReview(item)}>{item.title}<IconChevronRight /></button>)}</details>}
    <TaskDeliveryLedger showOutcome={!run.workspace_artifacts.length} run={run} onReview={onReview} onResult={onResult} onReviewBranch={onReviewBranch} readOnly={readOnly || busy} />
    {run.contract.output_policy === "analysis_only" && <p className="cap-output-policy" data-testid="analysis-only-policy"><IconShieldCheck aria-hidden="true" /><span><b>仅页面分析</b>本任务不生成或导出文件；分析记录与版本历史仍保留。</span></p>}
    <ModelInputCoverage round={latest} files={files} />
    <details className="cap-disclosure cap-boundary-details"><summary>执行范围与限制<span>原资料只读 · 不执行外部动作</span><IconChevronDown /></summary><CapabilityBoundarySummary run={run} primaryDecision={primaryDecision} decisions={decisions} readOnly={readOnly} /></details>
    {latest?.uncovered_requirements.length ? <section className="cap-uncovered"><h3>{latest.uncovered_requirements.length} 项缺少资料来源</h3>{latest.uncovered_requirements.map((item) => <p key={item.title}><b>{item.title}</b> · {item.reason}</p>)}</section> : null}
  </section>;
}

function ModelInputCoverage({ round, files }: { round?: LoopRound; files: HarnessFile[] }) {
  const entries = round?.model_input_coverage ?? [];
  if (!entries.length) return null;
  const bounded = entries.filter((item) => item.bounded).length;
  return <details className="model-input-coverage" data-testid="model-input-coverage">
    <summary><IconFile aria-hidden="true" /><b>模型实际收到的资料</b><span>{bounded ? `${bounded} 份仅提供部分内容，不能视为全文分析` : `${entries.length} 份内容已提供，不代表结论已验证`}</span><IconChevronDown aria-hidden="true" /></summary>
    <ul>{entries.map((item) => <li key={item.file_ref}><b>{files.find((file) => file.file_ref === item.file_ref)?.display_label ?? "批准来源"}</b><span>{item.unit === "metadata" ? "仅文件信息" : `${item.provided_count.toLocaleString()}${item.total_count !== null ? ` / ${item.total_count.toLocaleString()}` : ""} ${item.unit === "rows" ? "行" : "字符"}`} · {item.bounded ? "受限片段" : "内容已提供"}</span></li>)}</ul>
    <p>模型输入范围与确定性工具的文件计算范围分别记录；引用定位不等于内容理解正确。</p>
  </details>;
}

function CapabilityExecutionRecord({ run, files, decisions, onReview, onReviewBranch, readOnly, onVersions }: {
  run: HarnessRun;
  files: HarnessFile[];
  decisions: EvidenceReviewRequest[];
  onReview: (request: EvidenceReviewRequest) => void;
  onReviewBranch: (branch: LoopBranch) => void;
  readOnly: boolean;
  onVersions: () => void;
}) {
  const [roundNumber, setRoundNumber] = useState(run.current_round);
  useEffect(() => setRoundNumber(run.current_round), [run.run_id, run.current_round]);
  const round = run.rounds.find((item) => item.round_number === roundNumber) ?? run.rounds.at(-1);
  const currentRound = round?.round_number === run.current_round;
  const branches = run.branches.filter((branch) => round?.branch_ids.includes(branch.branch_id));
  const artifact = run.artifact_versions.find((item) => item.round_number === round?.round_number);
  return <div className="cap-record-layout"><nav className="cap-round-rail" aria-label="执行轮次"><h3>执行记录</h3>{run.rounds.map((item) => <button type="button" key={item.round_number} aria-current={round?.round_number === item.round_number ? "step" : undefined} onClick={() => setRoundNumber(item.round_number)}><span>{item.round_number === run.current_round ? <IconCircleDot /> : <IconCircleCheck />}</span><div><b>第 {item.round_number} 轮</b><small>{item.round_number === run.current_round ? "当前" : item.status === "completed" ? "已结束" : "历史记录"}</small></div></button>)}<button type="button" onClick={onVersions}><IconClock /><div><b>版本历史</b><small>{run.artifact_versions.length} 个版本</small></div></button></nav><main className="cap-record-main"><div className="cap-record-metrics"><div><IconRefresh /><strong>{run.rounds.length}</strong><span>轮执行记录</span></div><div><IconRoute /><strong>{run.branches.length}</strong><span>条任务分支</span></div><div><IconClock /><strong>{decisions.length}</strong><span>项当前待确认</span></div></div><header className="cap-record-heading"><h3>第 {round?.round_number ?? 1} 轮执行详情</h3><span>{currentRound ? "当前轮次" : "历史轮次"}</span></header><p className="cap-record-question">{round?.question ?? "正在建立本轮记录"}</p><div className="cap-record-branches">{branches.map((branch) => {
    const matchingDecision = decisions.find((item) => item.decisionRequest?.branch_id === branch.branch_id);
    const resolvedFindings = round?.result?.findings.filter((finding) => finding.affected_branch_ids.includes(branch.branch_id)) ?? [];
    return <details className={`cap-record-branch is-${branch.status}`} key={`${roundNumber}:${branch.branch_id}`} open={currentRound && branch.status === "waiting_input"}><summary><IconCircleDot /><b>{branch.title}</b><span>{currentRound ? branchStatusLabel(branch.status) : "本轮记录"}</span><small>{currentRound ? matchingDecision?.resolution?.status === "ambiguous" ? `${matchingDecision.resolution.candidates.length} 个候选原文位置` : `${branch.verified_file_refs.length} 份来源已核对` : `${resolvedFindings.length} 条本轮发现`}</small><IconChevronDown /></summary><div className="cap-record-branch-body"><section><span>本轮批准资料</span>{branch.input_file_refs.filter((ref) => round?.input_file_refs.includes(ref)).map((ref) => <p key={ref}><IconFile />{files.find((file) => file.file_ref === ref)?.display_label ?? "批准来源"}</p>)}</section><section><span>{currentRound ? "当前阶段" : "轮次阶段"}</span><p>{LOOP_PHASES.find((phase) => phase.key === round?.phase)?.label ?? "观察"}</p><small>{currentRound ? branch.status === "waiting_input" ? "仅处理当前分支，其他成果保留。" : branch.objective : "历史轮次不使用当前分支状态推断当时结果。"}</small></section>{currentRound && branch.status === "waiting_input" ? <button type="button" className="cap-primary" disabled={readOnly} onClick={() => matchingDecision ? onReview(matchingDecision) : onReviewBranch(branch)}>处理这一项<IconArrowRight /></button> : resolvedFindings[0] ? <button type="button" onClick={() => onReview(findingReviewRequest(resolvedFindings[0], 0, round?.round_number ?? null, run.decision_records, run.decision_requests))}>核对本轮发现<IconEye /></button> : null}</div></details>;
  })}</div><section className="cap-record-artifact"><IconFileDescription /><div><b>{artifact ? `${artifact.title} v${artifact.version}` : "本轮尚无成果版本"}</b><p>{artifact?.summary ?? "已有历史成果不会被覆盖。"}</p></div><button type="button" onClick={onVersions}>查看版本历史<IconChevronRight /></button></section><details className="cap-disclosure"><summary>服务端事件 <span>{run.events.length} 条</span><IconChevronDown /></summary><ol className="cap-event-list">{run.events.map((event) => <li key={event.sequence}><b>{event.label}</b><span>{event.detail}</span></li>)}</ol></details><details className="cap-disclosure"><summary>模型调用回执<IconChevronDown /></summary><Receipt receipt={round?.model_receipt ?? null} label="Planner" /><Receipt receipt={round?.analysis_receipt ?? null} label="Analyst" /></details></main></div>;
}

function DependencyHandoffs({ run }: { run: HarnessRun }) {
  const transfers = run.contributions.filter((item) => item.model_receipt.called && item.input_contribution_ids.length > 0);
  if (!transfers.length) return null;
  const title = (branchId: string) => run.branches.find((item) => item.branch_id === branchId)?.title ?? "前序工作包";
  return <section className="dependency-handoffs" data-testid="dependency-handoffs" aria-label="前序成果传递">
    <header><h4>前序成果传递</h4><span>已提供给下游模型，不代表下游已采用</span></header>
    <ul>{transfers.map((item) => <li key={item.contribution_id}>
      <div>{item.input_contribution_ids.map((id) => {
        const parent = run.contributions.find((candidate) => candidate.contribution_id === id && candidate.gate_status === "adopted" && candidate.artifact_version !== null);
        return <span key={id}>{parent ? `${title(parent.branch_id)} · v${parent.artifact_version}` : "前序成果回执待核对"}</span>;
      })}</div><IconArrowRight aria-hidden="true" /><div><b>{title(item.branch_id)}</b><small>{item.gate_status === "adopted" ? "本次贡献已采用" : "本次贡献尚未采用"}，引用仍须核对原文</small></div>
    </li>)}</ul>
  </section>;
}

function CollaborationOverview({
  run,
  files,
  readOnly,
  starting,
  focusReviews = false,
  onExecuteWorkers,
  onOpenHistory,
  onReviewPrimary,
  onProgress,
}: {
  run: HarnessRun;
  files: HarnessFile[];
  readOnly: boolean;
  starting: boolean;
  focusReviews?: boolean;
  onExecuteWorkers: () => Promise<boolean>;
  onOpenHistory: () => void;
  onReviewPrimary?: () => void;
  onProgress?: () => void;
}) {
  const admission = run.topology_admission;
  const mode = admission?.mode ?? null;
  const route = mode === "adaptive_readonly_workers" ? "Adaptive Swarm" : mode === "fixed_workflow" ? "固定流程" : mode === "single_controller" ? "单一流程" : "等待服务端形成路线";
  const fileLabel = (fileRef: string) => files.find((file) => file.file_ref === fileRef)?.display_label ?? "批准来源";
  const sourceRefs = Array.from(new Set(run.branches.flatMap((branch) => branch.input_file_refs)));
  const adopted = run.contributions.filter((item) => item.gate_status === "adopted").length;
  const waiting = run.contributions.filter((item) => item.gate_status === "waiting").length;
  const completed = run.branches.filter((branch) => branch.status === "completed").length;
  const stageClass = (condition: boolean, pending = false) => condition ? "is-complete" : pending ? "is-active" : "is-waiting";
  const packagesComplete = run.work_units.length > 0 && completed >= run.branches.length;
  const contributionsComplete = run.contributions.length > 0 && waiting === 0 && adopted >= run.contributions.length;
  const adaptiveComplete = mode === "adaptive_readonly_workers"
    && run.status === "completed"
    && run.branches.length > 0
    && run.branches.every((branch) => branch.status === "completed")
    && run.contributions.length > 0
    && run.contributions.every((contribution) => contribution.gate_status === "adopted")
    && run.artifact_versions.length > 0;
  const awaitingWorkerConfirmation = mode === "adaptive_readonly_workers" && run.work_units.length > 0 && run.worker_runs.length === 0 && run.contributions.length === 0 && run.status === "waiting_input";
  const packageStatus = !run.work_units.length
    ? run.rounds.at(-1)?.plan.length ? `${run.rounds.at(-1)?.plan.length} 个计划工作包 · 尚未派发` : "尚未形成工作包"
    : packagesComplete
      ? `${run.work_units.length} 个工作包 · 已完成`
      : awaitingWorkerConfirmation
        ? `${run.work_units.length} 个工作包 · 计划已拆解，等待确认`
      : completed === 0
        ? `${run.work_units.length} 个工作包 · 已拆解，正在处理`
        : `${run.work_units.length} 个工作包 · 正在处理 · ${completed}/${run.branches.length} 已完成`;
  const isAdaptive = mode === "adaptive_readonly_workers";
  const readyBranches = new Set(run.rounds.at(-1)?.next_step?.ready_branch_ids ?? []);
  const plannedGraph = run.work_units.length === 0;
  const plannedIds = new Set(run.rounds.at(-1)?.plan.map((unit) => unit.node_id) ?? []);
  const graphUnits = plannedGraph
    ? run.branches.filter((branch) => branch.round_number === run.current_round && plannedIds.has(branch.unit_id)).map((branch) => ({
      branch,
      unit: { work_unit_id: branch.branch_id, branch_id: branch.branch_id, unit_id: branch.unit_id,
        depends_on: branch.depends_on, approved_file_refs: branch.input_file_refs,
        state: branch.depends_on.length ? "blocked" : "pending" },
    }))
    : run.work_units.map((unit) => ({ unit, branch: run.branches.find((branch) => branch.branch_id === unit.branch_id) }));
  const unitByRef = new Map<string, typeof graphUnits[number]>();
  graphUnits.forEach((item) => {
    unitByRef.set(item.unit.work_unit_id, item);
    unitByRef.set(item.unit.branch_id, item);
    unitByRef.set(item.unit.unit_id, item);
  });
  const resolveUnit = (ref: string) => unitByRef.get(ref);
  const depthMemo = new Map<string, number>();
  const depthFor = (unitId: string, trail = new Set<string>()): number => {
    const cached = depthMemo.get(unitId);
    if (cached !== undefined) return cached;
    if (trail.has(unitId)) return 0;
    const item = unitByRef.get(unitId);
    const parents = item?.unit.depends_on.map(resolveUnit).filter((parent): parent is typeof item => Boolean(parent)) ?? [];
    const depth = parents.length ? 1 + Math.max(...parents.map((parent) => depthFor(parent.unit.work_unit_id, new Set([...trail, unitId])))) : 0;
    depthMemo.set(unitId, depth);
    return depth;
  };
  const graphLevels = Array.from({ length: graphUnits.length ? Math.max(...graphUnits.map((item) => depthFor(item.unit.work_unit_id))) + 1 : 0 }, (_, level) => graphUnits.filter((item) => depthFor(item.unit.work_unit_id) === level));
  const graphColumns = Math.max(1, ...graphLevels.map((level) => level.length));
  const graphLevelStep = 244;
  const graphNodeHalfHeight = 96;
  const graphHeight = Math.max(116, graphLevels.length * graphLevelStep);
  const graphPositions = new Map(graphUnits.map((item) => {
    const level = depthFor(item.unit.work_unit_id);
    const index = graphLevels[level]?.findIndex((candidate) => candidate.unit.work_unit_id === item.unit.work_unit_id) ?? 0;
    return [item.unit.work_unit_id, { x: ((index + (graphColumns - graphLevels[level].length) / 2 + 0.5) / graphColumns) * 100, y: level * graphLevelStep + graphNodeHalfHeight, level }] as const;
  }));
  const graphEdges = graphUnits.flatMap((item) => item.unit.depends_on.map((dependency) => {
    const parent = resolveUnit(dependency);
    const from = parent && graphPositions.get(parent.unit.work_unit_id);
    const to = graphPositions.get(item.unit.work_unit_id);
    if (!from || !to) return null;
    const fromY = from.y + graphNodeHalfHeight;
    const toY = to.y - graphNodeHalfHeight;
    return { key: `${parent.unit.work_unit_id}:${item.unit.work_unit_id}`, fromId: parent.unit.work_unit_id, toId: item.unit.work_unit_id, from: { x: from.x, y: fromY }, to: { x: to.x, y: toY }, midY: fromY + (toY - fromY) / 2 };
  }).filter((edge): edge is { key: string; fromId: string; toId: string; from: { x: number; y: number }; to: { x: number; y: number }; midY: number } => Boolean(edge)));
  const readyBranchItems = run.branches.filter((branch) => readyBranches.has(branch.branch_id));
  const workerConfirmationRequired = run.execution_policy !== "automatic_readonly" && isAdaptive && run.status === "waiting_input" && readyBranchItems.length > 0;
  const waitingWithoutReadyWave = isAdaptive
    && run.status === "waiting_input"
    && !workerConfirmationRequired
    && run.branches.some((branch) => branch.status === "waiting_input");
  const branchStatusText = (status: string) => ({ ready: workerConfirmationRequired ? "就绪，待你确认" : "等待派发", running: "处理中", reserved: "已预留调用", returned: "已返回，待核对", waiting: "等待确认", waiting_input: "等待处理", review_required: "分歧待复核", blocked: "等待前置工作", failed: "执行失败", rejected: "已拒绝", completed: "已完成", adopted: "已采用", pending: "待处理" }[status] ?? "状态待确认");
  const graphState = (unit: typeof graphUnits[number]["unit"], branch?: LoopBranch) => {
    const review = [...run.worker_runs].reverse().find((worker) => worker.branch_id === unit.branch_id);
    if (branch?.status === "waiting_input" && review?.dependency_assessments.some((item) => item.verdict !== "supported")) return "review_required";
    return readyBranches.has(unit.branch_id) ? "ready" : unit.state;
  };
  const displayBranchStatus = (branch: LoopBranch) => branchStatusText(readyBranches.has(branch.branch_id) ? "ready" : branch.status);
  const pendingRequests = run.decision_requests.filter((request) => ["pending", "deferred"].includes(request.state ?? "pending"));
  const evidenceGaps = (run.rounds.at(-1)?.evidence_gaps ?? []).filter((gap) => !gap.branch_id || run.branches.some((branch) => branch.branch_id === gap.branch_id && branch.status !== "completed"));
  const waitingUnits = graphUnits.filter(({ branch, unit }) => branch?.status === "waiting_input" || unit.state === "waiting" || unit.state === "waiting_input");
  const blockedUnits = graphUnits.filter(({ branch, unit }) => branch?.status === "blocked" || unit.state === "blocked");
  const waitingContributionBranches = new Set(waitingUnits.map(({ unit }) => unit.branch_id));
  const impacts = [
    ...(workerConfirmationRequired ? [{ key: "ready-confirmation", title: "下一波已就绪，等待你确认", detail: `将启动：${readyBranchItems.map((branch) => branch.title).join("、")}。准入时剩余 ${admission?.remaining_model_calls ?? 0} 次调用。`, tone: "decision" }] : []),
    ...waitingUnits.map(({ branch, unit }) => ({ key: unit.work_unit_id, title: branch?.title ?? "工作包等待处理", detail: graphState(unit, branch) === "review_required" ? "综合结论未采用，已有成果保留。" : waitingWithoutReadyWave ? "当前不属于可执行 Worker 波次；从任务进展处理。" : "尚未完成，已有成果保留。", tone: "waiting" })),
    ...run.contributions.filter((contribution) => contribution.gate_status === "waiting" && !waitingContributionBranches.has(contribution.branch_id)).map((contribution) => ({ key: contribution.contribution_id, title: run.branches.find((branch) => branch.branch_id === contribution.branch_id)?.title ?? "贡献等待核对", detail: "贡献尚未通过服务端证据核对，相关下游不会提前执行。", tone: "waiting" })),
    ...(blockedUnits.length ? [{ key: "blocked-work", title: `${blockedUnits.length} 项等待前置工作`, detail: `前置工作包尚未完成：${blockedUnits.map(({ branch }) => branch?.title ?? "下游工作包").join("、")}暂不执行。`, tone: "blocked" }] : []),
    ...(pendingRequests.length ? [{ key: "decision-request", title: `${pendingRequests.length} 项人工决定待处理`, detail: "需要核对原文后确认。", tone: "decision" }] : []),
    ...evidenceGaps.map((gap) => ({ key: gap.gap_id, title: gap.label || "来源定位待补", detail: gap.detail, tone: "gap" })),
  ];
  const openWorkerReceipts = () => {
    const details = document.getElementById("adaptive-worker-receipts") as HTMLDetailsElement | null;
    if (details) { details.open = true; details.querySelector("summary")?.focus(); details.scrollIntoView({ block: "start" }); }
  };
  useEffect(() => { if (focusReviews) openWorkerReceipts(); }, [focusReviews]);
  const hasReviewDisagreement = run.branches.some((branch) => branch.status === "waiting_input"
    && [...run.worker_runs].reverse().find((worker) => worker.branch_id === branch.branch_id && worker.model_called)?.dependency_assessments.some((item) => item.verdict !== "supported"));
  const routeReason = mode === "fixed_workflow" ? "本次采用固定流程，Adaptive Swarm 未启动" : mode === "single_controller" ? "本次由单一主控顺序推进，Adaptive Swarm 未启动" : admission?.reasons?.at(-1) ?? "路线尚未由服务端确认。";
  return <div className={`collaboration-overview adaptive-collaboration-shell${isAdaptive ? " is-adaptive" : " is-fixed"}`} data-testid="collaboration-overview">
    <header className="cap-collaboration-heading"><div><h3>{isAdaptive ? "本次采用协作处理" : mode === "fixed_workflow" ? "本次采用固定流程" : "本次由单一主控推进"}</h3></div><div>{isAdaptive ? <><span><IconShieldCheck />只读分析，不执行外部动作</span><span>单进程 · 每波最多 3 个</span></> : <span>Adaptive Swarm 未启动</span>}</div></header>
    <div className="adaptive-collaboration-layout">
      <aside className="adaptive-stage-sidebar" aria-label="协作阶段导航">
        <span className="adaptive-sidebar-label">工作路径</span>
        <ol className="collaboration-stage-rail" aria-label="协作处理阶段">
          <li className={stageClass(Boolean(admission), !admission)}><span>1</span><div><b>确定分工</b><small>{admission ? `已选 ${route}` : "等待服务端判断"}</small></div></li>
          <li className={stageClass(packagesComplete, run.work_units.length > 0 && !packagesComplete)}><span>2</span><div><b>工作包</b><small>{packageStatus}</small></div></li>
          <li className={stageClass(contributionsComplete, run.contributions.length > 0 && !contributionsComplete)}><span>3</span><div><b>汇合结果</b><small>{run.contributions.length ? `${adopted} 个已采用 · ${waiting} 个待核对` : "等待分析结果"}</small></div></li>
          <li className={stageClass(run.artifact_versions.length > 0)}><span>4</span><div><b>核验与成果</b><small>{run.artifact_versions.length ? `已形成 ${run.artifact_versions.length} 个成果版本` : "等待核验结果"}</small></div></li>
        </ol>
        <div className="adaptive-sidebar-current"><span>当前协作</span><strong>{isAdaptive ? "Adaptive Swarm" : route}</strong><small>{isAdaptive ? "受限只读 Worker" : "单一服务端流程"}</small></div>
      </aside>
      <main className="adaptive-collaboration-main">
        <header className="collaboration-overview-header">
          <div><h3>任务如何协作完成</h3></div>
          {isAdaptive && !readOnly && (adaptiveComplete
            ? <span className="collaboration-complete-state" role="status"><IconCircleCheck aria-hidden="true" />协作已完成</span>
            : waitingWithoutReadyWave && !hasReviewDisagreement
              ? <span className="collaboration-waiting-state" role="status"><IconClock aria-hidden="true" />请回到工作进展选择后续分支</span>
              : null)}
        </header>
        <details className="collaboration-disclosure cap-route-details"><summary>路线准入依据<IconChevronDown /></summary><section className="adaptive-route-explanation" aria-label="采用此路线的原因"><p>{routeReason}</p><p>{isAdaptive ? "单进程、顺序分波；每波最多 3 个只读 Worker。" : "本次未派发 Worker。"}外部动作：none · 不执行。</p></section><div className="collaboration-route-options" aria-label="三种协作路线">
          <article className={mode === "single_controller" ? "is-selected" : ""}><span>01</span><div><b>单一流程</b><p>一个主控按顺序推进，适合依赖清晰的工作。</p></div></article>
          <article className={mode === "fixed_workflow" ? "is-selected" : ""}><span>02</span><div><b>固定流程</b><p>本次采用固定流程，Adaptive Swarm 未启动。</p></div></article>
          <article className={mode === "adaptive_readonly_workers" ? "is-selected" : ""}><span>03</span><div><b>Adaptive Swarm</b><p>仅在确认后按批处理可独立工作的资料。</p></div></article>
        </div></details>
        {isAdaptive ? <section className="adaptive-dag-panel" aria-label="工作包依赖图">
          <header><span>{graphUnits.length} 个{plannedGraph ? "计划工作包 · 尚未派发" : "工作包"}</span><small>{graphEdges.length} 条依赖关系</small></header>
          {graphUnits.length ? <div className="adaptive-dag" data-testid="adaptive-workunit-dag" style={{ height: graphHeight }}>
            <svg className="adaptive-dag-edges" viewBox={`0 0 100 ${graphHeight}`} preserveAspectRatio="none" aria-hidden="true">
              <defs><marker id="adaptive-dag-arrow" markerUnits="userSpaceOnUse" markerWidth="1.3" markerHeight="7" refX="6" refY="3.5" viewBox="0 0 6 7" orient="auto"><path d="M0,0 L6,3.5 L0,7 Z" fill="#8290a3" /></marker></defs>
              {graphEdges.map((edge) => <path className="adaptive-dag-edge" data-from={edge.fromId} data-to={edge.toId} data-dependency="depends_on" data-edge-kind="parent-to-dependent" d={`M ${edge.from.x} ${edge.from.y} C ${edge.from.x} ${edge.midY}, ${edge.to.x} ${edge.midY}, ${edge.to.x} ${edge.to.y}`} key={edge.key} markerEnd="url(#adaptive-dag-arrow)" />)}
            </svg>
            <div className="adaptive-dag-levels">{graphLevels.map((level, levelIndex) => <div className="adaptive-dag-level" key={levelIndex}>
              {level.map(({ unit, branch }) => <article className={`adaptive-dag-node is-${graphState(unit, branch)}`} key={unit.work_unit_id} style={{ width: `calc(${100 / graphColumns}% - 18px)` }}>
                <div><span>{graphUnits.findIndex((item) => item.unit.work_unit_id === unit.work_unit_id) + 1}</span><strong>{branch?.title ?? "工作包"}</strong></div>
                <b className="cap-workunit-state">{["adopted", "completed"].includes(graphState(unit, branch)) ? <IconCircleCheck /> : ["waiting", "waiting_input", "blocked", "review_required"].includes(graphState(unit, branch)) ? <IconClock /> : <IconCircleDot />}{branchStatusText(graphState(unit, branch))}</b>
                <small>{unit.approved_file_refs.length} 份资料{!unit.depends_on.length ? " · 无前置依赖" : ""}</small>
                {unit.depends_on.length > 0 && <small className="cap-workunit-dependency" title={unit.depends_on.map((ref) => resolveUnit(ref)?.branch?.title ?? "前置工作包").join("、")}>{`依赖 ${unit.depends_on.length}：${unit.depends_on.map((ref) => { const parent = resolveUnit(ref); const index = graphUnits.findIndex((item) => item.unit.work_unit_id === parent?.unit.work_unit_id); return index >= 0 ? `工作 ${index + 1}` : "前置工作"; }).join("、")}`}</small>}
              </article>)}
            </div>)}</div>
          </div> : <p className="adaptive-empty">服务端没有返回工作包依赖图。</p>}
        </section> : <section className="adaptive-static-route" aria-label="固定流程说明"><strong>{route}</strong><p>{routeReason}</p></section>}
        <section className="adaptive-result-bar" aria-label="协作结果摘要"><div><span>当前成果</span><strong>{run.last_commit ? "已提交当前成果" : run.artifact_versions.length ? "成果已返回" : "尚无成果"}</strong></div><div><span>分析结果</span><strong>{run.contributions.length ? `${adopted}/${run.contributions.length} 已采用` : "等待回执"}</strong></div><div><span>当前状态</span><strong>{impacts.length ? "有待处理事项" : "无待处理事项"}</strong></div><div><span>成果版本</span><strong>{run.artifact_versions.length ? `v${run.artifact_versions.at(-1)?.version ?? 1}` : "尚无版本"}</strong></div><button type="button" className="adaptive-receipt-entry" onClick={openWorkerReceipts}><IconRoute aria-hidden="true" />执行回执</button></section>
        <details className="collaboration-disclosure"><summary><IconGitCommit aria-hidden="true" />查看工作包明细<span>{run.branches.length} 个工作包</span><IconChevronDown aria-hidden="true" /></summary><div className="collaboration-package-list">{run.branches.length ? run.branches.map((branch) => <article key={branch.branch_id}><div><b>{branch.title}</b><strong>{displayBranchStatus(branch)}</strong></div><p>{branch.objective}</p><small>{branch.input_file_refs.map(fileLabel).join("、") || "服务端将从资料库选择来源"}</small></article>) : <p>服务端尚未形成工作包。</p>}</div></details>
        <details className="collaboration-disclosure"><summary><IconFileDescription aria-hidden="true" />查看来源范围<span>{sourceRefs.length} 份资料</span><IconChevronDown aria-hidden="true" /></summary><div className="collaboration-source-list">{sourceRefs.length ? sourceRefs.map((ref) => <span key={ref}>{fileLabel(ref)}</span>) : <p>服务端尚未形成来源列表。</p>}</div></details>
        <details id="adaptive-worker-receipts" className="collaboration-disclosure"><summary><IconRoute aria-hidden="true" />查看执行回执<span>{run.worker_runs.length + run.contributions.length} 条记录</span><IconChevronDown aria-hidden="true" /></summary>
          <dl className="swarm-fact-strip" aria-label="协作准入与采用事实" data-testid="swarm-fact-strip">
            <div><dt>服务端准入</dt><dd>{admission ? `${admission.independent_branch_count} 个独立工作包 · ${admission.source_span} 份来源` : "尚无准入结论"}</dd></div>
            <div><dt>Worker 实际回执</dt><dd>{run.worker_runs.filter((worker) => worker.model_called).length} 条已调用 · {run.worker_runs.filter((worker) => worker.output_used).length} 条已采用</dd></div>
            <div><dt>累计贡献候选</dt><dd>{adopted} / {run.contributions.length} 份已采用</dd><p>{run.contributions.filter((item) => item.gate_status === "rejected").length} 份被拒绝 · {waiting} 份待核对</p></div>
          </dl>
          <WorkerReviewReceipts run={run} files={files} />
          <DependencyHandoffs run={run} />
          <p className="collaboration-receipt-limit">调用和采用分别记账；来源与位置核对不等于业务正确性证明。</p>
          <div className="collaboration-receipt-list">{run.worker_runs.length || run.contributions.length ? [...run.worker_runs.map((worker) => <article key={worker.worker_run_id}><b>{worker.outcome === "adopted" ? "已汇合" : ["failed", "rejected"].includes(worker.outcome) ? (worker.outcome === "failed" ? "执行失败" : "已拒绝") : "待核对"}</b><span>{worker.summary}</span><small>{worker.model_called ? "模型已调用" : "未调用"} · {worker.output_used ? "已采用" : "未采用"}</small></article>), ...run.contributions.map((contribution) => <article key={contribution.contribution_id}><b>{contribution.gate_status === "adopted" ? "已汇合" : contribution.gate_status === "waiting" ? "待核对" : contribution.gate_status === "rejected" ? "已拒绝" : "未采用"}</b><span>{contribution.summary}</span><small>{contribution.approved_file_refs.map(fileLabel).join("、") || "批准来源未显示"}</small></article>)] : <p>尚未有执行回执。</p>}</div>
        </details>
      </main>
      <aside className="adaptive-impact-panel" aria-label="当前影响"><header><div><span>当前影响</span><h4>{hasReviewDisagreement ? "交叉核对存在分歧" : impacts.length ? "有事项待处理" : "当前没有阻塞"}</h4></div>{impacts.length ? <IconAlertTriangle aria-hidden="true" /> : <IconCircleCheck className="is-complete-icon" aria-hidden="true" />}</header>
        {impacts.length ? <><ul>{impacts.map((impact) => <li className={`is-${impact.tone}`} key={impact.key}><b>{impact.title}</b>{impact.tone === "gap" ? <details><summary>查看原因</summary><p>{impact.detail}</p></details> : <p>{impact.detail}</p>}</li>)}</ul>
          {workerConfirmationRequired && <button type="button" className="adaptive-impact-action" onClick={() => void onExecuteWorkers()} disabled={readOnly || starting}><IconPlayerPlay aria-hidden="true" />{starting ? "正在启动" : run.worker_runs.length ? "继续下一批" : "确认并开始协作"}</button>}
          {!workerConfirmationRequired && (hasReviewDisagreement && !pendingRequests.length ? <button type="button" className="adaptive-impact-action" onClick={openWorkerReceipts}>查看交叉核对<IconArrowRight /></button> : onReviewPrimary && <button type="button" className="adaptive-impact-action" onClick={onReviewPrimary} disabled={readOnly || starting}>处理待确认项<IconArrowRight /></button>)}
          {waitingWithoutReadyWave && onProgress && <button type="button" className="cap-impact-progress" onClick={onProgress}>返回任务进展<IconChevronRight /></button>}
        </> : <div className="adaptive-impact-complete"><IconCircleCheck aria-hidden="true" /><strong>协作路径畅通</strong><p>没有等待中的工作包、人工决定或证据缺口。</p></div>}
      </aside>
    </div>
  </div>;
}

function ExecutionDetail({ enabled, title, children }: { enabled: boolean; title: string; children: ReactNode }) {
  if (!enabled) return <>{children}</>;
  return <details className="execution-detail"><summary>{title}<IconChevronDown aria-hidden="true" /></summary>{children}</details>;
}

function LoopView({
  run,
  taskPointer,
  taskPointerError,
  files,
  controlBusy,
  onControl,
  onReview,
  onStartTask,
  onContinueTask,
  onOpenCurrentTask,
  onRetryTaskPointer,
  onExecuteWorkers,
  onOpenAdaptiveWorkbench,
  adaptiveActionLabel,
  readOnly,
  starting,
  compact = false,
  delivery,
  onOpenResult,
}: {
  run: HarnessRun | null;
  taskPointer: TaskPointer | null;
  taskPointerError: string;
  files: HarnessFile[];
  controlBusy: LoopCommand | null;
  onControl: (command: LoopCommand, options?: LoopControlOptions) => Promise<boolean>;
  onReview: (request: EvidenceReviewRequest) => void;
  onStartTask: (instruction: string) => Promise<boolean>;
  onContinueTask: (branchId: string, instruction?: string) => Promise<boolean>;
  onOpenCurrentTask: () => Promise<boolean>;
  onRetryTaskPointer: () => void;
  onExecuteWorkers: () => Promise<boolean>;
  onOpenAdaptiveWorkbench: () => void;
  adaptiveActionLabel?: string;
  readOnly: boolean;
  starting: boolean;
  compact?: boolean;
  delivery?: ReactNode;
  onOpenResult?: () => void;
}) {
  const [selectedRoundNumber, setSelectedRoundNumber] = useState(1);
  const [steerDraft, setSteerDraft] = useState("");
  const [recoveryDraft, setRecoveryDraft] = useState("");
  useEffect(() => {
    if (run?.current_round) setSelectedRoundNumber(run.current_round);
  }, [run?.current_round, run?.rounds.length]);

  if (!run) return <div className="workspace-placeholder"><IconRoute aria-hidden="true" /><h2>Agent Control Loop 尚未启动</h2><p>提交目标后，Agent 会先搜索整个资料库，再公开每轮选了什么、为什么选、得到什么和下一步怎么走。</p></div>;

  const selectedRound = run.rounds.find((item) => item.round_number === selectedRoundNumber) ?? run.rounds.at(-1) ?? null;
  const terminal = TERMINAL_STATUSES.has(run.status);
  const canResume = !readOnly && (run.control_state === "paused" || run.control_state === "pause_requested");
  const waitingForBranch = run.status === "waiting_input";
  const canPause = !readOnly && !terminal && run.control_state === "running";
  const canSteer = !readOnly && !terminal && ![ "stop_requested", "stopped" ].includes(run.control_state);
  const fileLabel = (fileRef: string) => files.find((file) => file.file_ref === fileRef)?.display_label ?? "允许范围内的文件";
  const roundBranches = selectedRound ? run.branches.filter((branch) => selectedRound.branch_ids.includes(branch.branch_id)) : [];
  const uncoveredRequirements = selectedRound?.uncovered_requirements ?? [];
  const deferredRequirements = selectedRound?.deferred_requirements ?? [];
  const plannedUnitIds = new Set(selectedRound?.plan.map((unit) => unit.node_id) ?? []);
  const executableBranches = roundBranches.filter((branch) => plannedUnitIds.has(branch.unit_id));
  const deferredBranches = roundBranches.filter((branch) => !plannedUnitIds.has(branch.unit_id));
  const advertisedReadyBranches = new Set(selectedRound?.next_step?.ready_branch_ids ?? []);
  const runnableWorkerBranchCount = run.branches.filter((branch) => (
    branch.status === "running"
    && (advertisedReadyBranches.size === 0 || advertisedReadyBranches.has(branch.branch_id))
  )).length;
  const canExecuteWorkerWave = run.execution_policy !== "automatic_readonly" && runnableWorkerBranchCount >= (run.worker_runs.length === 0 ? 2 : 1);
  const currentArtifactVersion = run.last_commit?.artifact_version ?? null;
  const preservedArtifactVersion = run.artifact_versions.at(-1)?.version ?? currentArtifactVersion;
  const recoveryKind = selectedRound?.next_step?.recovery_kind ?? null;
  const guidedRecovery = Boolean(recoveryKind) && waitingForBranch;
  const boundedTerminalRecovery = run.status === "stopped"
    && selectedRound?.round_number === run.current_round
    && selectedRound?.next_step?.decision === "budget_exhausted"
    && Boolean(recoveryKind);
  const decisionRequests = uniqueDecisionRequests([
    ...(selectedRound?.next_step?.decision_requests ?? []),
    ...run.decision_requests,
  ]);
  const pendingResolutions = (selectedRound?.next_step?.evidence_resolutions ?? []).filter((resolution) => {
    const request = decisionRequests.find((item) => item.resolution_id === resolution.resolution_id) ?? resolution.decision_request;
    const record = [...run.decision_records].reverse().find((item) => item.resolution_id === resolution.resolution_id);
    const decisionState = request?.state ?? resolution.decision_status ?? (record?.action === "accept" ? "accepted" : record?.action === "decline" ? "declined" : record?.action === "cancel" ? "cancelled" : record?.action === "defer" ? "deferred" : null);
    return !["accepted", "declined", "cancelled", "rejected", "stale"].includes(decisionState ?? "");
  });
  const hasOpenSourceChoice = pendingResolutions.some((resolution) => resolution.status === "ambiguous" && resolution.candidates.length > 1);
  const useUserLanguageLocationRecovery = recoveryKind === "source_location" && !hasOpenSourceChoice;
  const recoveryBranches = roundBranches.filter((branch) => branch.status === "waiting_input").sort((left, right) => left.missing_file_refs.length - right.missing_file_refs.length);
  const verifiedEffectReady = run.effect_receipts.some((receipt) => receipt.status === "passed")
    && run.workspace_artifacts.length > 0
    && run.workspace_artifacts.every((artifact) => artifact.verifier_status === "passed");
  const effectConclusionArtifact = run.workspace_artifacts.find((artifact) => artifact.execution_summary) ?? null;
  const businessGateOutcome = run.workspace_artifacts.find((artifact) => artifact.business_gate_outcome)?.business_gate_outcome
    ?? run.effect_receipts.find((receipt) => receipt.business_gate_outcome)?.business_gate_outcome
    ?? null;
  const candidateReviewOutcome = run.workspace_artifacts.find((artifact) => artifact.candidate_review_outcome)?.candidate_review_outcome
    ?? run.effect_receipts.find((receipt) => receipt.candidate_review_outcome)?.candidate_review_outcome
    ?? null;
  const financeReviewOutcome = run.workspace_artifacts.find((artifact) => artifact.finance_review_outcome)?.finance_review_outcome
    ?? run.effect_receipts.find((receipt) => receipt.finance_review_outcome)?.finance_review_outcome
    ?? null;
  const outboundFlowOutcome = run.workspace_artifacts.find((artifact) => artifact.outbound_flow_outcome)?.outbound_flow_outcome
    ?? run.effect_receipts.find((receipt) => receipt.outbound_flow_outcome)?.outbound_flow_outcome
    ?? null;
  const customerSegmentationOutcome = run.workspace_artifacts.find((artifact) => artifact.customer_segmentation_outcome)?.customer_segmentation_outcome
    ?? run.effect_receipts.find((receipt) => receipt.customer_segmentation_outcome)?.customer_segmentation_outcome
    ?? null;
  const artifactCheckSummary = summarizeArtifactChecks(run.workspace_artifacts);
  const passedArtifactChecks = artifactCheckSummary.passed;
  const totalArtifactChecks = artifactCheckSummary.total;
  const verifiedOutcomeWithAuditPending = verifiedEffectReady
    && recoveryKind === "source_location"
    && selectedRound?.next_step?.decision === "waiting_input"
    && Boolean(selectedRound.evidence_gaps.length);
  const evidenceGapGroups = verifiedOutcomeWithAuditPending && useUserLanguageLocationRecovery
    ? groupEvidenceGaps(selectedRound?.evidence_gaps ?? [])
    : (selectedRound?.evidence_gaps ?? []).map((gap) => ({
        groupKey: gap.gap_id,
        candidateFileRefs: uniqueFileRefs(gap.candidate_file_refs),
        gaps: [gap],
      }));
  const sourceLocationPresentation = !useUserLanguageLocationRecovery || evidenceGapGroups.length === 0
    ? null
    : verifiedOutcomeWithAuditPending
      ? "verified"
      : boundedTerminalRecovery
        ? "terminal"
        : "unverified";
  const selectedRoundGateLabel = sourceLocationPresentation === "verified"
    ? "成果已生成，说明位置待查找"
    : sourceLocationPresentation === "unverified"
      ? "成果尚未通过，说明位置待查找"
      : sourceLocationPresentation === "terminal"
        ? "本段已结束，可在原任务内续办"
        : gateLabel(selectedRound?.next_step?.decision);
  const terminalCandidateBranches = new Set(selectedRound?.next_step?.candidate_branch_ids ?? []);
  const terminalRecoveryBranches = roundBranches
    .filter((branch) => terminalCandidateBranches.size > 0
      ? terminalCandidateBranches.has(branch.branch_id)
      : ["waiting_input", "stopped", "failed"].includes(branch.status))
    .sort((left, right) => left.missing_file_refs.length - right.missing_file_refs.length || left.input_file_refs.length - right.input_file_refs.length);
  const failedAtSourceLocation = run.status === "failed" && run.events.some((event) => event.eventName === "analysis_validation_rejected");
  const retryBranch = [...roundBranches].sort((left, right) => left.input_file_refs.length - right.input_file_refs.length)[0] ?? null;
  const retryInstruction = `${run.instruction}\n恢复策略：先只核对${retryBranch ? `“${retryBranch.title}”` : "一个最小证据分支"}，逐条使用可唯一定位的原文；若资料不足，明确列出缺少的版本、字段或记录，不要输出无法核对的结论。`;
  const startBranchRecoveryRun = async (branch: LoopBranch) => {
    const sourceLabels = branch.input_file_refs.map(fileLabel);
    const userDirection = recoveryDraft.trim();
    const branchInstruction = [
      run.instruction,
      `续办分支：${branch.title}`,
      `本次只继续“${branch.objective}”这一未完成分支。服务端会冻结并核对该分支已批准的来源，逐条提供可唯一定位的原文位置。`,
      sourceLabels.length > 0 ? `本分支批准来源：${sourceLabels.join("、")}。来源版本如有变化，只重新核对这些来源，不携带旧的采用事实。` : "本分支没有可携带的来源引用，将先停下等待服务端重新建立批准范围。",
      "若仍无法核对，请明确列出缺少的文件、版本、字段或记录，不要生成无法回到原文的结论。",
      userDirection ? `用户补充：${userDirection}` : "",
      "边界：只读分析，不修改原文件，不执行外部动作。",
    ].filter(Boolean).join("\n");
    await onContinueTask(branch.branch_id, branchInstruction);
  };
  const showGeneratedArtifacts = () => {
    document.getElementById("workspace-artifacts-title")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const canFoldRecord = compact && terminal && run.status === "completed"
    && run.branches.every(branch => branch.status === "completed")
    && !decisionRequests.some(request => ["pending", "deferred"].includes(request.state ?? "pending"))
    && pendingResolutions.length === 0
    && selectedRound !== null && !selectedRound.evidence_gaps.length && !selectedRound.uncovered_requirements.length
    && !selectedRound.deferred_requirements.length && !selectedRound.model_input_coverage.some(item => item.bounded);

  return <section className={`loop-view${compact ? " is-compact" : ""}`} aria-labelledby="loop-view-title">
    <header className="loop-contract">
      <div><span>{compact ? `${run.current_round > 0 ? `第 ${run.current_round} 轮` : "本次执行"} · ${statusLabel(run.status)}` : "完整执行记录"}</span><h2 id="loop-view-title">{compact ? "执行进展" : run.contract.goal}</h2></div>
      <div className="loop-budget">
        <span><b>{run.budget.rounds_used}{!compact && `/${run.budget.max_rounds}`}</b>轮</span>
        <span><b>{run.budget.files_verified}</b>文件已核对</span>
        <span><b>{run.budget.model_calls_used}{!compact && `/${run.budget.max_model_calls}`}</b>调用</span>
        <span><b>{Math.ceil(run.budget.elapsed_ms / 1000)}</b>秒</span>
      </div>
    </header>
    {compact && (run.workspace_artifacts.length > 0 || run.effect_receipts.length > 0) && <WorkspaceArtifactSection artifacts={run.workspace_artifacts} receipts={run.effect_receipts} compact onOpenResult={onOpenResult} />}
    {delivery}
    <ExecutionDetail enabled={compact && !taskPointerError && !readOnly && !run.parent_run_id && !run.source_revision_changed} title={`处理历史 · 第 ${run.run_sequence} 次`}>
    <section className="loop-lineage-strip" aria-label="工作时间线" data-testid="task-lineage">
      <div><span>工作时间线</span><strong>持续处理链 · 第 {run.run_sequence} 次</strong></div>
      {taskPointerError && <div className="task-ledger-error"><small>{taskPointerError}</small><button type="button" onClick={onRetryTaskPointer} disabled={starting}><IconRefresh aria-hidden="true" />重试</button></div>}
      {taskPointer && taskPointer.task_id === run.task_id && (taskPointer.current_run_id === run.run_id
        ? <small data-testid="task-ledger-pointer">当前任务 · 版本 v{taskPointer.task_version}</small>
        : <div className="task-ledger-history" data-testid="task-ledger-history"><small>历史记录 · 当前任务已进入第 {taskPointer.run_sequence} 次处理</small><button type="button" onClick={() => void onOpenCurrentTask()} disabled={starting}><IconRoute aria-hidden="true" />打开当前记录</button></div>)}
      <p>{run.parent_run_id ? run.carried_branch_id ? `本次是第 ${run.run_sequence} 次处理，只续办选中的未完成分支。旧成果保留，本次只核对该分支的批准来源。` : `本次是第 ${run.run_sequence} 次处理，根据后续要求重新选择资料。原目标与旧成果保留，历史结论不直接当作本次证据。` : "这是该任务的首次处理；后续未完成分支可以单独继续。"}</p>
      {run.source_revision_changed && <p><b>来源版本已变化</b>：本段只重新核对批准分支材料，不携带旧的采用事实。</p>}
      {run.parent_run_id && <small>新处理记录 · 保留成果{run.base_artifact_version ? ` v${run.base_artifact_version}` : ""} · 不修改原文件 · 外部动作：未发生</small>}
    </section>
    </ExecutionDetail>
    {run.topology_admission && <ExecutionDetail enabled={compact && !readOnly && run.topology_admission.mode !== "adaptive_readonly_workers"} title={`执行方式 · ${run.topology_admission.mode === "fixed_workflow" ? "固定流程" : "单一流程"}`}><section className="loop-topology-admission" aria-label="服务端路线" data-testid="topology-admission">
      <header><div><span>协作安排</span><h3>{run.topology_admission.mode === "adaptive_readonly_workers" ? "由多个 Agent 分工处理" : run.topology_admission.mode === "fixed_workflow" ? "本次采用固定流程" : "由一个 Agent 处理"}</h3></div></header>
      <p>{compact ? assignmentSummary(run) : run.topology_admission.reasons[run.topology_admission.reasons.length - 1] || "依据已校验计划选择执行方式。"}</p>
      {!compact && <div className="loop-topology-facts"><span><b>{run.topology_admission.work_unit_breadth}</b> 工作包</span><span><b>{run.topology_admission.source_span}</b> 份来源</span><span><b>{run.topology_admission.remaining_model_calls}</b> 次剩余调用</span><span><b>{run.topology_admission.remaining_time_seconds}</b> 秒剩余时间</span><span>外部动作：<b>未发生</b></span></div>}
      {!compact && run.post_risk_assessment && <details className="loop-worker-details" data-testid="post-risk-gate"><summary>零参数不变量门控 · {run.post_risk_assessment.decision_label}（违背 {run.post_risk_assessment.violation_count} / {run.post_risk_assessment.checked_count} 项）</summary><div className="loop-worker-receipts"><p>{run.post_risk_assessment.summary}</p>{run.post_risk_assessment.checks.map((chk) => <div key={chk.code}><b>{chk.passed ? "通过" : "违背"} · {chk.label}</b><span>{chk.detail}</span></div>)}<small>依据：服务端零 LLM 布尔不变量 · 标定：{run.post_risk_assessment.calibration_ref}</small></div></details>}
      {run.topology_admission.mode === "adaptive_readonly_workers" && run.status === "waiting_input" && canExecuteWorkerWave && <div className="loop-worker-confirmation">
        <small>{run.worker_runs.length === 0 ? "执行与准入分开；只有你明确确认后才会调用最多 3 个只读执行器。当前不会自动调用分析模型。" : "上一批结果已保留；仅对依赖已完成的下一批可执行分支继续调用。"}</small>
        <div>
          <button type="button" onClick={() => void onExecuteWorkers()} disabled={readOnly || starting || controlBusy !== null}><IconPlayerPlay aria-hidden="true" />{starting ? "正在启动" : run.worker_runs.length === 0 ? "确认并启动只读执行器" : "继续下一批只读执行器"}</button>
          {run.worker_runs.length === 0 && <button type="button" className="is-secondary" onClick={() => void onControl("topology_override", { topologyMode: "single_controller" })} disabled={readOnly || starting || controlBusy !== null}><IconRoute aria-hidden="true" />改回单 Controller</button>}
        </div>
      </div>}
      <button type="button" className="adaptive-workbench-launch" onClick={onOpenAdaptiveWorkbench}><IconRoute aria-hidden="true" />{adaptiveActionLabel ?? "打开 Adaptive Swarm 工作台"}</button>
      {run.worker_runs.length > 0 && <details className="loop-worker-details"><summary>查看执行回执</summary><div className="loop-worker-receipts"><span>实际执行回执</span>{run.worker_runs.map((worker) => <div key={worker.worker_run_id}><b>{worker.outcome === "adopted" ? "已合入" : worker.outcome === "failed" ? "执行失败" : "待处理"}</b><span>{worker.summary}<small>来源：{worker.source_file_refs.map(fileLabel).join("、") || "批准来源未显示"}</small></span><small>{worker.model_called ? "模型已调用" : "未调用"} · {worker.output_used ? "已采用" : "未采用"} · {worker.elapsed_ms} ms</small></div>)}</div></details>}
      {run.work_units.length > 0 && <details className="loop-worker-details"><summary>查看工作包与成果采用记录</summary><div className="loop-worker-ledger" data-testid="worker-ledger">
        <span>工作包与成果采用记录</span>
        {run.work_units.slice().sort((left, right) => left.branch_id.localeCompare(right.branch_id)).map((unit) => {
          const branch = run.branches.find((item) => item.branch_id === unit.branch_id);
          const dependencyLabels = unit.depends_on.map((dependency) => run.branches.find((item) => item.branch_id === dependency || item.unit_id === dependency)?.title).filter((title): title is string => Boolean(title));
          const sourceLabels = unit.approved_file_refs.map(fileLabel);
          const records = run.contributions.filter((item) => item.branch_id === unit.branch_id);
          const latest = records[records.length - 1];
          return <article key={unit.branch_id}>
            <div><b>{branch?.title || "办公工作包"}</b><strong>{unit.state === "adopted" ? "已采用" : unit.state === "waiting" ? "已返回，待核对" : unit.state === "failed" ? "执行失败" : unit.state === "ready" ? "可执行" : unit.state === "running" ? "执行中" : unit.state === "blocked" ? "被依赖阻塞" : "待处理"}</strong></div>
            <small>来源：{sourceLabels.join("、") || "批准来源未显示"}</small>
            <small>{dependencyLabels.length ? `依赖：${dependencyLabels.join("、")}` : "依赖：无前序工作包"} · 第 {unit.attempt} 次尝试</small>
            {latest && <p><span>候选成果已返回</span> · {latest.gate_status === "adopted" ? "已采用" : "未采用"} · {latest.gate_reason}{latest.artifact_version ? ` · 成果版本 v${latest.artifact_version}` : ""}</p>}
            {!latest && unit.state === "failed" && unit.status_reason === "checkpoint_recovered_in_flight_worker" && <p>上次调用未确认返回，系统未自动重放；请确认后重新启动。</p>}
            {latest && <small>{latest.approved_file_refs.map(fileLabel).join(" · ")} · 原文定位 {latest.evidence_anchors.length > 0 ? `${latest.evidence_anchors.length} 处` : "未形成"}</small>}
          </article>;
        })}
        {run.contributions.some((item) => item.gate_status !== "adopted") && <small>部分结果可用：已采用成果与待核对/失败分支分别保留。</small>}
      </div></details>}
      {readOnly && <p className="read-only-banner" role="status"><IconEye aria-hidden="true" />历史记录只读查看，不接收实时事件，也不会执行控制或启动协作。</p>}
    </section></ExecutionDetail>}
    {!run.topology_admission && <button type="button" className="adaptive-workbench-launch" onClick={onOpenAdaptiveWorkbench}><IconRoute aria-hidden="true" />{adaptiveActionLabel ?? "查看协作路线"}</button>}
    {run.status === "failed" && <section className="loop-failure-recovery" role="alert">
      <header><IconAlertTriangle aria-hidden="true" /><div><span>这次运行已停下，但不是死路</span><h3>{failedAtSourceLocation ? "候选结论无法唯一定位到原文" : "本轮结果没有通过服务端校验"}</h3></div></header>
      <ol>
        <li><b>1</b><span><strong>已经保留</strong>任务目标、服务端计划、{run.budget.model_calls_used} 次模型调用记录和已选文件范围都还在。</span></li>
        <li><b>2</b><span><strong>没有发生</strong>候选结果未被采用，也没有修改文件或执行外部动作。</span></li>
        <li><b>3</b><span><strong>建议这样继续</strong>{failedAtSourceLocation ? "缩小到一个分支，用更长且唯一的原文重新核对。" : "编辑上方任务目标，或按推荐的最小范围重新运行。"}</span></li>
      </ol>
      <footer><span>{run.validation_errors[0] || "服务端已安全停止本轮任务。"}</span><button type="button" disabled={readOnly || starting} onClick={() => void onStartTask(retryInstruction)}><IconRefresh aria-hidden="true" />{starting ? "正在重建任务" : "缩小范围重新核对"}</button></footer>
    </section>}
    {boundedTerminalRecovery && sourceLocationPresentation !== "terminal" && <section className="loop-terminal-recovery" aria-labelledby="terminal-recovery-title">
      <header><IconAlertTriangle aria-hidden="true" /><div><span>预算停止后的下一步</span><h3 id="terminal-recovery-title">当前 Run 已到预算边界，不能继续原地运行</h3><p><b>停止原因：{run.budget.stop_reason || "剩余预算不足以完成下一步"}。</b> 这不是整项工作丢失。旧 Run、调用回执和成果版本保持不变；请选择一个未完成分支，以它为目标创建新的独立 Run。</p></div></header>
      <div className="source-recovery-facts"><span><b>只影响</b>{terminalRecoveryBranches.length} 条尚未完成的分支</span><span><b>已保留</b>Plan、调用回执、分支状态与{preservedArtifactVersion ? `成果 v${preservedArtifactVersion}` : "阶段成果"}</span><span><b>未发生</b>原文件修改或外部动作</span></div>
      <label><span>补充给后续分支的方向（可选）</span><textarea value={recoveryDraft} onChange={(event) => setRecoveryDraft(event.target.value)} placeholder="例如：先核对上线配置清单与功能测试报告中的版本和日期字段" /></label>
      <div className="source-recovery-branches">{terminalRecoveryBranches.map((branch, index) => <article key={branch.branch_id}><div><b>{index === 0 ? "最小续办分支" : "可单独续办"}</b><h4>{branch.title}</h4><p>{branch.objective}</p><small>{branch.input_file_refs.length > 0 ? branch.input_file_refs.map(fileLabel).join(" · ") : "由 Agent 在整个资料库中重新选证"}</small></div><button type="button" disabled={readOnly || starting} onClick={() => void onContinueTask(branch.branch_id, recoveryDraft.trim() || branch.objective)}><IconRefresh aria-hidden="true" />{starting ? "正在创建" : "继续未完成任务"}</button></article>)}</div>
      <footer><IconShieldCheck aria-hidden="true" /><span>这是同一任务的新 Run，不会覆盖或假装续跑旧 Run；只核对该未完成分支的批准来源，旧成果和回执保持不变。</span></footer>
    </section>}
    {!boundedTerminalRecovery && !(compact && terminal) && <section className="loop-controls" aria-label="人工控制">
      <div className="loop-control-actions">
          {!(compact && waitingForBranch) && <button type="button" onClick={() => void onControl(canResume ? "resume" : "pause")} disabled={readOnly || controlBusy !== null || terminal || waitingForBranch || (!canResume && !canPause)}>
          {canResume ? <IconPlayerPlay aria-hidden="true" /> : <IconPlayerPause aria-hidden="true" />}
          {waitingForBranch ? "请选择待处理分支" : controlBusy === "pause" || controlBusy === "resume" ? "正在提交" : canResume ? "继续" : "暂停"}
        </button>}
        <button type="button" className="is-stop" onClick={() => void onControl("stop")} disabled={readOnly || controlBusy !== null || terminal}><IconPlayerStop aria-hidden="true" />结束并保留现有结果</button>
      </div>
      <ExecutionDetail enabled={compact && waitingForBranch} title="调整下一轮方向（可选）">
      <form onSubmit={async (event) => {
        event.preventDefault();
        if (!steerDraft.trim()) return;
        if (await onControl("steer", { instruction: steerDraft })) setSteerDraft("");
      }}>
        <label htmlFor="loop-steer">调整下一轮方向</label>
        <div><input id="loop-steer" value={steerDraft} onChange={(event) => setSteerDraft(event.target.value)} placeholder="例如：下一轮优先核对付款条件" disabled={!canSteer || controlBusy !== null} /><button type="submit" disabled={!canSteer || controlBusy !== null || steerDraft.trim().length < 3}><IconArrowRight aria-hidden="true" /><span>记录</span></button></div>
      </form>
      </ExecutionDetail>
      {run.control_state === "pause_requested" && <p>暂停请求已记录，当前模型调用结束后会在安全点暂停。</p>}
      {run.control_state === "paused" && <p>Loop 已暂停，现有轮次、引用和预算都已保留。</p>}
      {run.control_state === "stop_requested" && <p>正在到达停止安全点，不会启动新的模型调用。</p>}
    </section>}
    {!compact && (run.workspace_artifacts.length > 0 || run.effect_receipts.length > 0) && <WorkspaceArtifactSection artifacts={run.workspace_artifacts} receipts={run.effect_receipts} />}
    {run.narrative_reconciliation && <NarrativeReconciliationPanel reconciliation={run.narrative_reconciliation} />}
    <ExecutionDetail enabled={canFoldRecord} title={`执行记录 · ${run.rounds.length} 轮`}>
    {(!compact || run.rounds.length !== 1) && <nav className="loop-round-tabs" aria-label="处理阶段">
      {run.rounds.length ? run.rounds.map((round) => <button type="button" key={round.round_number} className={round.round_number === selectedRound?.round_number ? "is-active" : ""} onClick={() => setSelectedRoundNumber(round.round_number)}>
        <span>{round.status === "completed" ? <IconCheck aria-hidden="true" /> : round.round_number}</span>
        <b>阶段 {round.round_number}</b>
        <small>{round.round_number === selectedRound?.round_number && sourceLocationPresentation ? selectedRoundGateLabel : round.next_step ? gateLabel(round.next_step.decision) : LOOP_PHASES.find((phase) => phase.key === round.phase)?.label}</small>
      </button>) : <span>服务端正在建立第一轮。</span>}
    </nav>}
    {selectedRound && <article className="loop-round-detail">
      <header><div><span>{selectedRound.round_number === run.current_round ? "本轮处理目标" : `历史记录 · 第 ${selectedRound.round_number} 轮`}</span><h3>{run.parent_run_id && run.continuation_reason === "执行后续建议" ? run.instruction : selectedRound.question}</h3>{selectedRound.steer_instruction && <p>本轮补充：{selectedRound.steer_instruction}</p>}</div><b>{selectedRoundGateLabel}</b></header>
      <ExecutionDetail key={selectedRound.round_number} enabled={compact} title={`本轮过程与材料 · ${selectedRound.input_file_refs.length} 份来源`}>
      <ol className="loop-phase-rail">
        {LOOP_PHASES.slice(0, 5).map((phase, index) => {
          const activeIndex = LOOP_PHASES.findIndex((item) => item.key === selectedRound.phase);
          const complete = index < activeIndex || selectedRound.status === "completed";
          return <li key={phase.key} className={complete ? "is-complete" : index === activeIndex ? "is-active" : ""}><span>{complete ? <IconCheck aria-hidden="true" /> : index + 1}</span><b>{phase.label}</b></li>;
        })}
      </ol>
      {selectedRound.input_file_refs.length > 0 && <section className="loop-round-files"><span>Agent 本次自动选择</span>{selectedRound.selection_reason && <p>{selectedRound.selection_reason}</p>}<div>{selectedRound.input_file_refs.map((ref) => <b key={ref}>{fileLabel(ref)}</b>)}</div></section>}
      </ExecutionDetail>
      <ModelInputCoverage round={selectedRound} files={files} />
      {uncoveredRequirements.length > 0 && <section className="loop-uncovered-requirements" aria-label="本轮资料缺口"><header><IconAlertTriangle aria-hidden="true" /><div><span>本轮未形成可执行分支</span><h3>{uncoveredRequirements.length} 项明确要求缺少对应来源</h3><p>这里只表示冻结的公开资料库中没有足够来源；系统没有搜索互联网，也不会用相近文件代替。</p></div></header><ol>{uncoveredRequirements.map((item) => <li key={item.title}><b>{item.title}</b><p>{item.objective}</p><small>{item.reason}</small></li>)}</ol></section>}
      {deferredRequirements.length > 0 && <section className="loop-uncovered-requirements is-deferred" aria-label="后续轮次核对项"><header><IconRoute aria-hidden="true" /><div><span>已知来源，尚未进入本轮</span><h3>{deferredRequirements.length} 项排入后续轮次</h3><p>这些项目在完整资料库中有候选来源，只是受本轮文件预算或依赖顺序限制；不能算作资料缺失，也不能算已完成。</p></div></header><ol>{deferredRequirements.map((item, index) => { const branch = deferredBranches[index]; return <li key={item.title}><b>{item.title}</b><p>{item.objective}</p><small>{item.reason}</small>{branch?.status === "waiting_input" && waitingForBranch && <button type="button" onClick={() => void onControl("resume", { branchId: branch.branch_id })} disabled={!canResume || controlBusy !== null}><IconPlayerPlay aria-hidden="true" />{controlBusy === "resume" ? "正在启动" : "继续此项"}</button>}</li>; })}</ol></section>}
      {guidedRecovery && !compact && <section className="loop-source-recovery" aria-labelledby="source-recovery-title">
        <header><IconAlertTriangle aria-hidden="true" /><div><span>{sourceLocationPresentation === "verified" ? "成果文件和 Agent 说明分开处理" : sourceLocationPresentation === "unverified" ? "还需要找到说明对应的原表格位置" : "这轮需要分支级处理"}</span><h3 id="source-recovery-title">{sourceLocationPresentation === "verified" ? `成果已生成，还有 ${evidenceGapGroups.length} 条说明缺少原表格位置` : sourceLocationPresentation === "unverified" ? `成果尚未通过，还有 ${evidenceGapGroups.length} 条说明缺少原表格位置` : `共有 ${evidenceGapGroups.length} 个待处理，每次处理 1 个`}</h3><p>{sourceLocationPresentation === "verified" ? "成果文件已经通过检查；现在只需要为 Agent 说明找到可跳转、高亮的具体行或单元格。" : sourceLocationPresentation === "unverified" ? "系统已经找到相关文件，但还不能确认成果；需要先找到说明对应的具体行或单元格。" : pendingResolutions.some((item) => item.status === "ambiguous") ? "需要选择原文的分支与可以直接重试的分支已经分开标注。" : "这些分支都不需要你修改文件；选择一条后才会继续。"}</p></div></header>
        <div className="source-recovery-facts"><span><b>{sourceLocationPresentation === "verified" ? `${passedArtifactChecks}/${totalArtifactChecks} 通过` : "已保留"}</b>{sourceLocationPresentation === "verified" ? "成果文件检查" : "任务计划、文件范围和调用记录"}</span><span><b>{sourceLocationPresentation === "verified" ? "需要复核" : sourceLocationPresentation === "unverified" ? "需要查找" : "未采用"}</b>{sourceLocationPresentation === "verified" ? "这条 Agent 说明" : sourceLocationPresentation === "unverified" ? "说明对应的原表格位置" : "无法定位的候选结论"}</span><span><b>未发生</b>原文件修改或外部动作</span></div>
      </section>}
      {executableBranches.length > 0 && sourceLocationPresentation === null && <ExecutionDetail key={`branches-${selectedRound.round_number}`} enabled={compact && (Boolean(delivery) || executableBranches.every(branch => branch.status === "completed"))} title={`${executableBranches.every(branch => branch.status === "completed") ? "已核对分支" : "本轮分工详情"} · ${executableBranches.length} 项`}><section className="loop-branches" aria-label={`第 ${selectedRound.round_number} 轮任务分支`}>
        <header><div><span>任务分支现场</span><h3>{executableBranches.length} 条可执行分支{deferredRequirements.length ? `，${deferredRequirements.length} 项后续处理` : ""}{uncoveredRequirements.length ? `，${uncoveredRequirements.length} 项资料缺口` : ""}</h3></div><b>{executableBranches.filter((branch) => branch.status === "completed").length}/{executableBranches.length} 已核对</b></header>
        <ol>{executableBranches.map((branch, index) => <li key={branch.branch_id} className={`is-${branch.status}${run.active_branch_id === branch.branch_id ? " is-selected" : ""}`}>
          <span>{branch.status === "completed" ? <IconCheck aria-hidden="true" /> : index + 1}</span>
          <div><header><b>{branch.title}</b><small>{verifiedOutcomeWithAuditPending && branch.status === "waiting_input" ? "审计待补充" : branchStatusLabel(branch.status)}</small></header><p>{branch.objective}</p><footer><span>{branch.input_file_refs.length} 份资料</span>{branch.depends_on.length > 0 && <span>{branch.depends_on.length} 条前序依赖</span>}{branch.parent_branch_id && <span>续自上一轮</span>}{branch.missing_file_refs.length > 0 && <strong>{verifiedOutcomeWithAuditPending ? `${branch.missing_file_refs.length} 处来源待定位` : `缺 ${branch.missing_file_refs.length} 份引用`}</strong>}</footer></div>
          {branch.status === "waiting_input" && waitingForBranch && !guidedRecovery && <div className="loop-branch-actions"><button type="button" className="is-review" onClick={() => onReview(branchReviewRequest(branch, selectedRound.evidence_gaps, selectedRound, run))}><IconEye aria-hidden="true" />查看问题</button><button type="button" onClick={() => void onControl("resume", { branchId: branch.branch_id })} disabled={!canResume || controlBusy !== null}><IconPlayerPlay aria-hidden="true" />{controlBusy === "resume" ? "正在启动" : "继续此分支"}</button></div>}
        </li>)}</ol>
      </section></ExecutionDetail>}
      {selectedRound.result && <section className="loop-round-result"><span>本轮核对结果</span><h3>{selectedRound.result.summary}</h3><p>{selectedRound.result.findings.length} 条发现，引用 {selectedRound.verified_file_refs.length} 份文件。</p>{selectedRound.result.findings.length > 0 && <div className="loop-review-links">{selectedRound.result.findings.map((finding, index) => <button type="button" key={`${finding.title}:${index}`} onClick={() => onReview(findingReviewRequest(finding, index, selectedRound.round_number, run.decision_records, decisionRequests))}><IconEye aria-hidden="true" />核对：{finding.title}</button>)}</div>}</section>}
      {evidenceGapGroups.length > 0 && <section className={`loop-gap is-concise${compact && guidedRecovery ? " loop-source-recovery" : ""}`} aria-labelledby={`loop-gap-title-${selectedRound.round_number}`}>
        <header><IconRoute aria-hidden="true" /><div><h3 id={`loop-gap-title-${selectedRound.round_number}`}>{sourceLocationPresentation === "verified" ? `成果已生成，还有 ${evidenceGapGroups.length} 条说明缺少原表格位置` : sourceLocationPresentation === "unverified" ? `成果尚未通过，还有 ${evidenceGapGroups.length} 条说明缺少原表格位置` : sourceLocationPresentation === "terminal" ? `这次任务已结束，还有 ${evidenceGapGroups.length} 条说明未定位` : `共有 ${evidenceGapGroups.length} 个待处理，每次处理 1 个`}</h3><p>{sourceLocationPresentation === "verified" ? "成果文件不变，只补充说明的原文位置。" : sourceLocationPresentation === "unverified" ? "需要定位原文，成果仍需检查。" : sourceLocationPresentation === "terminal" ? "本段执行已结束；在原任务内续办，旧记录保留。" : boundedTerminalRecovery ? "本段执行已结束；在原任务内续办一项，其他结果保留。" : "只继续你选择的工作，其他分支和已有成果保留。"}</p></div></header>
        <ol className="loop-gap-branches">{evidenceGapGroups.map((group, index) => {
          const gap = group.gaps[0];
          const affectedBranches = group.gaps.flatMap((item) => {
            const branch = run.branches.find((candidate) => candidate.branch_id === item.branch_id);
            return branch ? [branch] : [];
          });
          const branch = affectedBranches.sort((left, right) => left.input_file_refs.length - right.input_file_refs.length)[0] ?? null;
          const affectedBranchIds = new Set(affectedBranches.map((item) => item.branch_id));
          const branchRequests = decisionRequests.filter((item) => affectedBranchIds.has(item.branch_id ?? "") && ["pending", "deferred"].includes(item.state ?? "pending"));
          const openRequest = branchRequests.find((item) => Boolean(item.resolution_id)) ?? branchRequests[0] ?? null;
          const unresolvedResolutions = run.rounds.flatMap((round) => round.next_step?.evidence_resolutions ?? []);
          const resolution = unresolvedResolutions.find((item) => item.resolution_id === openRequest?.resolution_id)
            ?? unresolvedResolutions.find((item) => affectedBranchIds.has(item.branch_id ?? "") && ["ambiguous", "unavailable", "stale"].includes(item.status))
            ?? null;
          const sourceRefs = group.candidateFileRefs.length > 0 ? group.candidateFileRefs : uniqueFileRefs([...(branch?.input_file_refs ?? []), ...gap.candidate_file_refs]);
          const primarySource = sourceRefs[0] ? fileLabel(sourceRefs[0]) : null;
          const requiresSourceChoice = resolution?.status === "ambiguous";
          const evidenceGateLabel = requiresSourceChoice
            ? `需要从 ${resolution.candidates.length} 个原文位置中选 1 个`
            : verifiedOutcomeWithAuditPending
              ? "Agent 未完成原文定位"
              : "无需选择文件，可让 Agent 重新查找依据";
          const reviewRequest = resolution
            ? resolutionReviewRequest(resolution, selectedRound.round_number, branch?.title ?? null, run.decision_records, decisionRequests)
            : gapReviewRequest(gap, index, selectedRound, branch, run);
          const sourceName = primarySource ?? "相关文件";
          if (sourceLocationPresentation) {
            const sourceExplanation = sourceLocationPresentation === "verified"
              ? `系统知道这条说明来自《${sourceName}》，但还没定位到具体行或单元格。`
              : sourceLocationPresentation === "unverified"
                ? `系统知道相关说明来自《${sourceName}》，但还没定位到具体行或单元格；成果仍需继续检查。`
                : `旧任务记录了《${sourceName}》，但没有完成具体行或单元格定位。`;
            const impactTitle = sourceLocationPresentation === "verified"
              ? "成果文件保持不变"
              : sourceLocationPresentation === "unverified"
                ? "成果尚未通过检查"
                : "旧任务已经结束";
            const impactDetail = sourceLocationPresentation === "verified"
              ? "不影响已经生成的成果文件；这条 Agent 说明仍需人工复核。"
              : sourceLocationPresentation === "unverified"
                ? "当前还不能确认成果；这不是文件缺失、日期错误或金额验算失败。"
                : "已有结果保留；在同一任务内开启后续分支。";
            const nextAction = sourceLocationPresentation === "verified"
              ? "只重新查找这条说明的位置"
              : sourceLocationPresentation === "unverified"
                ? "找到位置后继续检查成果"
                : "后续分支只处理这条说明位置";
            const primaryAction = requiresSourceChoice
              ? "选择原表格位置"
              : sourceLocationPresentation === "terminal"
                ? "在原任务内查找位置"
                : "查找原表格位置";
            const handleLocationAction = () => {
              if (sourceLocationPresentation === "terminal" || requiresSourceChoice || !branch) {
                onReview(reviewRequest);
                return;
              }
              void onControl("resume", { branchId: branch.branch_id });
            };
            return <li key={group.groupKey} className={`is-${branch?.status ?? "waiting_input"} is-source-location`} aria-label={`待复核说明 ${index + 1}：缺少原表格位置`}>
              <section className="loop-gap-branch-identity"><span>说明 {index + 1}</span><h4>《{sourceName}》</h4><p>{requiresSourceChoice ? evidenceGateLabel : "尚未找到具体行或单元格"}</p><small>{impactDetail}</small></section>
              <section className="loop-gap-branch-next"><span>{nextAction}</span><div className="loop-gap-user-actions"><button type="button" className="is-primary" onClick={handleLocationAction} disabled={controlBusy !== null}>{requiresSourceChoice ? <IconEye aria-hidden="true" /> : <IconRefresh aria-hidden="true" />}{controlBusy === "resume" ? "正在查找" : primaryAction}</button>{sourceLocationPresentation === "verified" && run.workspace_artifacts.length > 0 && <button type="button" onClick={showGeneratedArtifacts}><IconFileDescription aria-hidden="true" />查看已生成成果</button>}</div></section>
              <details className="loop-gap-technical-details"><summary>技术详情</summary><p>{sourceExplanation}</p><dl><div><dt>影响</dt><dd>{impactTitle}</dd></div><div><dt>内部影响</dt><dd>{affectedBranches.length} 个 Branch / {group.gaps.length} 个 Gap</dd></div><div><dt>原始问题</dt><dd>{gap.detail}</dd></div><div><dt>Resolution</dt><dd>{resolution?.status ?? "unavailable"}</dd></div><div><dt>恢复边界</dt><dd>只恢复受影响 Branch，不重新生成或覆盖 Artifact，不修改原文件，不执行外部动作。</dd></div></dl></details>
            </li>;
          }
          const nextLabel = requiresSourceChoice
            ? "需要你选 1 个位置"
            : boundedTerminalRecovery
              ? "查看后续办此分支"
              : "只继续处理这一项";
          const groupTitle = branch?.title ?? gap.label;
          return <li key={group.groupKey} className={`is-${branch?.status ?? "waiting_input"}`} aria-label={`分支：${groupTitle}`}>
            <section className="loop-gap-branch-identity"><span>{branch ? branchStatusLabel(branch.status) : "等待处理"}</span><h4>{groupTitle}</h4><p>{evidenceGateLabel}</p></section>
            <section className="loop-gap-branch-next"><span>下一步 · {nextLabel}</span><button type="button" onClick={() => onReview(reviewRequest)}>{requiresSourceChoice ? <IconEye aria-hidden="true" /> : <IconPlayerPlay aria-hidden="true" />}{requiresSourceChoice ? "选择原文位置" : boundedTerminalRecovery ? "查看如何续办" : "继续此分支"}</button></section>
            <details className="loop-gap-technical-details"><summary>原因与相关资料</summary><dl><div><dt>证据门</dt><dd>{gap.detail}</dd></div><div><dt>当前材料</dt><dd>{sourceRefs.length ? sourceRefs.map(fileLabel).join("、") : "等待 Agent 重新检索"}</dd></div><div><dt>已形成引用</dt><dd>{branch?.verified_file_refs.length ?? 0}/{sourceRefs.length} 份</dd></div></dl></details>
          </li>;
        })}</ol>
        {compact && guidedRecovery && <details className="recovery-record-details"><summary>已保留内容与执行边界</summary><div className="source-recovery-facts"><span><b>已保留</b>任务计划、来源范围、调用记录与已有成果</span><span><b>{sourceLocationPresentation === "verified" ? `${passedArtifactChecks}/${totalArtifactChecks} 通过` : "未采用"}</b>{sourceLocationPresentation === "verified" ? "成果文件检查；说明仍需复核" : "无法定位的候选结论"}</span></div></details>}
        <footer><IconShieldCheck aria-hidden="true" /><span>未发生原文件修改或外部动作；查看详情不调用模型。</span></footer>
      </section>}
      <ExecutionDetail enabled={compact && guidedRecovery && selectedRound.next_step?.decision === "waiting_input"} title="暂停原因与状态">
      {selectedRound.next_step && <footer className={selectedRound.next_step.decision === "completed" ? "is-complete" : "is-next"}><div><span>{sourceLocationPresentation ? "当前状态" : "服务端决定"}</span><strong>{selectedRoundGateLabel}</strong><p>{sourceLocationPresentation === "verified" ? "成果文件已经通过检查；这条 Agent 说明仍需找到原表格位置并由人复核。" : sourceLocationPresentation === "unverified" ? "成果还不能确认；系统需要先找到说明对应的原表格位置。" : sourceLocationPresentation === "terminal" ? "本段执行已结束；在同一任务内续办并查找说明位置。" : selectedRound.next_step.reason}</p></div>{selectedRound.next_step.decision === "waiting_input" ? <b>{sourceLocationPresentation === "verified" ? "只处理说明位置" : guidedRecovery ? "选择上方动作继续" : "选择上方分支继续"}</b> : boundedTerminalRecovery ? <b>{sourceLocationPresentation === "terminal" ? "在原任务内继续" : "选择上方分支继续处理"}</b> : selectedRound.next_step.decision === "next_round" ? <IconArrowRight aria-hidden="true" /> : null}</footer>}
      </ExecutionDetail>
    </article>}
    </ExecutionDetail>
    {run.artifact_versions.length > 0 && <ExecutionDetail enabled={compact} title={`成果版本 · ${currentArtifactVersion ? `当前 v${currentArtifactVersion}` : `已保留 ${run.artifact_versions.length} 版草稿`}`}><section className="artifact-evolution" aria-label="成果版本">
      <header><div><span>不可变成果历史</span><h3>每轮形成一个可追溯版本</h3></div><b>{currentArtifactVersion ? `当前 v${currentArtifactVersion}` : "尚未提交"}</b></header>
      <ol>{run.artifact_versions.map((artifact) => <li key={`${artifact.artifact_id}:${artifact.version}`} className={currentArtifactVersion === artifact.version ? "is-current" : ""}><span>v{artifact.version}</span><div><b>{currentArtifactVersion === artifact.version ? "当前版本" : artifact.status === "verified" ? "已核对" : "阶段草稿"}</b><p>第 {artifact.round_number} 轮 · {artifact.finding_count} 条发现 · {artifact.source_file_refs.length} 份引用</p></div>{terminal && currentArtifactVersion !== artifact.version && <button type="button" title={`恢复为成果版本 v${artifact.version}`} onClick={() => void onControl("rollback", { artifactVersion: artifact.version })} disabled={controlBusy !== null}><IconRefresh aria-hidden="true" />{controlBusy === "rollback" ? "恢复中" : "恢复"}</button>}</li>)}</ol>
      {run.workspace_artifacts.length === 0 && <p className="artifact-logical-note">当前为逻辑成果版本，可审查和恢复；尚未生成 DOCX/CSV 下载文件。</p>}
      {run.last_commit && <footer><IconCircleCheck aria-hidden="true" /><span>{run.last_commit.summary}</span><b>{run.commits.length} 次提交记录</b></footer>}
    </section></ExecutionDetail>}
    <ExecutionDetail enabled={compact && run.workspace_artifacts.length > 0} title="任务简报与结语">
    {run.brief && <section className={`loop-brief is-${run.brief.outcome}`}><IconCircleCheck aria-hidden="true" /><div><span>任务简报</span><h3>{run.brief.summary}</h3><p>外部动作：未发生 · 结果仍需人工复核</p></div></section>}
    {verifiedEffectReady && effectConclusionArtifact && <section className={`loop-effect-conclusion${businessGateOutcome && businessGateOutcome.status !== "passed" ? " is-business-blocked" : candidateReviewOutcome || financeReviewOutcome || outboundFlowOutcome || customerSegmentationOutcome ? " is-human-review" : ""}`} aria-label="本次任务结语">{businessGateOutcome && businessGateOutcome.status !== "passed" || candidateReviewOutcome || financeReviewOutcome || outboundFlowOutcome || customerSegmentationOutcome ? <IconAlertTriangle aria-hidden="true" /> : <IconShieldCheck aria-hidden="true" />}<div><span>{businessGateOutcome && businessGateOutcome.status !== "passed" ? "业务结论" : candidateReviewOutcome ? "招聘辅助结论" : financeReviewOutcome ? "财务复核结论" : outboundFlowOutcome ? "流程设计结论" : customerSegmentationOutcome ? "画像清洗与策略草案" : "本次任务结语"}</span><h3>{businessGateOutcome && businessGateOutcome.status !== "passed" ? businessGateOutcome.decision : candidateReviewOutcome ? candidateReviewOutcome.decision : financeReviewOutcome ? financeReviewOutcome.decision : outboundFlowOutcome ? outboundFlowOutcome.decision : customerSegmentationOutcome ? customerSegmentationOutcome.decision : effectConclusionArtifact.execution_summary}</h3><p>{businessGateOutcome && businessGateOutcome.status !== "passed" ? businessGateOutcome.summary : candidateReviewOutcome ? candidateReviewOutcome.summary : financeReviewOutcome ? financeReviewOutcome.summary : outboundFlowOutcome ? "这是一份流程设计，不是拨号、CRM/短信执行，也不是法律意见。" : customerSegmentationOutcome ? "这是公开样本的清洗和画像事实；重复口径、策略内容与真实客户适用性仍待销售负责人复核。" : effectConclusionArtifact.review_guidance}</p></div><b>{businessGateOutcome && businessGateOutcome.status !== "passed" ? `业务 Gate ${businessGateOutcome.failed_gate_count}/${businessGateOutcome.total_gate_count} 未通过` : candidateReviewOutcome ? "最终 HR 决定尚未发生" : financeReviewOutcome ? "最终财务处置尚未发生" : outboundFlowOutcome ? "最终合规审批与真实动作均未发生" : customerSegmentationOutcome ? "策略审批与客户动作均未发生" : artifactCheckSummary.sameChecklist ? `${run.workspace_artifacts.length} 份成果共享 ${totalArtifactChecks} 项规则检查，${passedArtifactChecks}/${totalArtifactChecks} 通过` : artifactCheckSummary.shared ? `${run.workspace_artifacts.length} 份成果共 ${totalArtifactChecks} 项唯一规则检查，${passedArtifactChecks}/${totalArtifactChecks} 通过` : `${passedArtifactChecks}/${totalArtifactChecks} 项规则检查通过`}</b></section>}
    </ExecutionDetail>
  </section>;
}

function formatBusinessValue(value: number, unit: BusinessGate["unit"] | BusinessMetric["unit"]): string {
  return unit === "percent" ? `${value.toFixed(1)}%` : `${value} 项`;
}

function BusinessGateOutcomePanel({ outcome, compact = false }: { outcome: BusinessGateOutcome; compact?: boolean }) {
  const riskLabels: Record<BusinessRecord["final_risk_level"], string> = { none: "无风险项", minor: "次要", major: "主要", severe: "严重" };
  const riskCounts = outcome.records.reduce((counts, record) => ({ ...counts, [record.final_risk_level]: counts[record.final_risk_level] + 1 }), { none: 0, minor: 0, major: 0, severe: 0 });
  const invalid = outcome.status === "invalid";
  const blocked = outcome.status === "failed";
  const legalReview = outcome.outcome_kind === "legal_delegation_review";
  return <section className={`business-gate-outcome is-${outcome.status}${compact ? " is-concise" : ""}`} aria-label="业务 Gate 结论" role="status">
    <header>
      {outcome.status === "passed" ? <IconCircleCheck aria-hidden="true" /> : <IconAlertTriangle aria-hidden="true" />}
      <div><span>{invalid ? "来源数据未通过校验" : "业务 Gate 结论"}</span><h3>{outcome.decision}</h3><p>{outcome.summary}</p></div>
      <b>{invalid ? "不能形成结论" : blocked ? `${outcome.failed_gate_count}/${outcome.total_gate_count} 条未通过` : `${outcome.total_gate_count}/${outcome.total_gate_count} 条通过`}</b>
    </header>
    {outcome.gates.length > 0 && <ol className="business-gate-list">{outcome.gates.map((gate, index) => <li key={gate.gate_id} className={gate.passed ? "is-passed" : "is-failed"}>
      <div className="business-gate-number"><span>{index + 1}</span>{gate.passed ? <IconCheck aria-hidden="true" /> : <IconAlertTriangle aria-hidden="true" />}</div>
      <div><span>{legalReview ? "法务判断条件" : "正式上线条件"}</span><h4>{gate.label}</h4><strong>{formatBusinessValue(gate.actual, gate.unit)} <small>{gate.operator === ">=" ? "至少" : gate.operator === "==" ? "必须等于" : "至多"} {formatBusinessValue(gate.threshold, gate.unit)}</small></strong>{compact ? <details className="gate-calculation"><summary>计算依据<IconChevronDown /></summary><p>{gate.result}</p><small>{gate.formula}</small></details> : <><p>{gate.result}</p><small>{gate.formula}</small></>}</div>
    </li>)}</ol>}
    {outcome.auxiliary_metrics.length > 0 && <details className="business-metrics"><summary><IconEye aria-hidden="true" />查看辅助质量指标<span>不作为{legalReview ? "法务判断" : "正式上线"} Gate</span></summary><ul>{outcome.auxiliary_metrics.map((metric) => <li key={metric.metric_id}><div><b>{metric.label}</b><small>{metric.formula}</small></div><strong>{formatBusinessValue(metric.value, metric.unit)}</strong><p>{metric.numerator}/{metric.denominator}</p></li>)}</ul></details>}
    {outcome.records.length > 0 && <details className="business-ledger"><summary><IconEye aria-hidden="true" />查看 18 项逐功能台账<span>严重 {riskCounts.severe} · 主要 {riskCounts.major} · 次要 {riskCounts.minor} · 无风险项 {riskCounts.none}</span></summary><ol>{outcome.records.map((record) => <li key={record.record_id} className={`is-${record.final_risk_level}`}>
      <header><b>{record.record_id}</b><div><h4>{record.title}</h4><p>{record.module} · {record.priority} · 负责人 {record.owner}</p></div><strong>{riskLabels[record.final_risk_level]}</strong></header>
      <dl><div><dt>测试与兼容</dt><dd>{record.test_status} · {record.passed_cases}/{record.total_cases} 用例通过 · {record.compatibility_issue_count} 个异常环境</dd></div><div><dt>为什么这样判</dt><dd>{record.rules_hit.length > 0 ? record.rules_hit.join("；") : "当前来源未命中风险规则。"}</dd></div><div><dt>整改与退出</dt><dd>{record.remediation_action} {record.exit_condition}</dd></div><div><dt>来源位置</dt><dd>{record.source_locations.join("；")}</dd></div></dl>
    </li>)}</ol></details>}
    <footer><IconShieldCheck aria-hidden="true" /><span>{legalReview ? "确定性检查只复核来源、规则计算和成果结构；不是正式法律意见，也没有签署或使授权生效。" : "确定性检查只复核公式、来源归属和成果结构；本次没有执行上线、没有修改配置。"}</span></footer>
  </section>;
}

function legalDocumentRiskLabel(level: LegalDocumentReview["highest_triggered_level"]): string {
  return { none: "无已触发风险", low: "低风险文件", medium: "中风险文件", high: "高风险文件" }[level];
}

function legalRuleLevelLabel(level: LegalRuleAssessment["rule_level"]): string {
  return { low: "低", medium: "中", high: "高" }[level];
}

function legalAssessmentStatusLabel(status: LegalRuleAssessment["status"]): string {
  return { triggered: "已触发", not_triggered: "当前未触发", unverifiable: "资料不足" }[status];
}

function legalSigningEvidenceLabel(outcome: LegalReviewOutcome): string {
  if (outcome.signing_evidence_count === 0) return "没有可核对签署证据";
  if (outcome.signing_evidence_count === outcome.document_count) return "全部文件发现可核对签署证据";
  return "部分文件发现可核对签署证据";
}

function LegalReviewOutcomePanel({ outcome, deterministicPassed }: { outcome: LegalReviewOutcome; deterministicPassed: boolean }) {
  return <section className={`legal-review-outcome is-${outcome.status}`} aria-label="授权委托书核查结论">
    <header>
      <IconAlertTriangle aria-hidden="true" />
      <div><span>法务核查结论</span><h3>{outcome.decision}</h3><p>{outcome.summary}</p></div>
      <b>{outcome.high_risk_document_count} 份高风险 · {outcome.critical_unverifiable_count} 项关键资料不足</b>
    </header>
    <ol className="legal-review-statuses" aria-label="文件核验、法务判断与签署状态">
      <li className={deterministicPassed ? "is-passed" : "is-failed"}><span>1</span><div><b>文件与计算</b><strong>{deterministicPassed ? "确定性检查通过" : "确定性检查未通过"}</strong><p>{deterministicPassed ? `${outcome.document_count} 份文件、${outcome.rule_count} 条规则、${outcome.assessment_count} 项核查已完成结构复核。` : "成果文件或核查台账未通过服务端验证，不能采用。"}</p></div></li>
      <li className={outcome.status === "cleared" ? "is-passed" : "is-failed"}><span>2</span><div><b>法务风险</b><strong>{outcome.status === "cleared" ? "法务 Gate 已通过" : "法务 Gate 未通过"}</strong><p>{outcome.high_risk_document_count} 份高风险，{outcome.medium_risk_document_count} 份中风险，{outcome.low_risk_document_count} 份低风险。</p></div></li>
      <li className={outcome.signing_status === "evidence_present" && !outcome.human_review_required ? "is-passed" : "is-pending"}><span>3</span><div><b>签署与人工复核</b><strong>{legalSigningEvidenceLabel(outcome)}</strong><p>{outcome.signing_evidence_count}/{outcome.document_count} 份发现签署对象；仍需法务人员逐项复核，当前没有签署、授权生效或外部动作。</p></div></li>
    </ol>
    <section className="legal-review-summary" aria-label="六份文件核查摘要">
      <div><span>逐项覆盖</span><strong>{outcome.assessment_count}/{outcome.document_count * outcome.rule_count}</strong><p>每份文件都按 21 条来源规则核查</p></div>
      <div><span>签署证据</span><strong>{outcome.signing_evidence_count}/{outcome.document_count}</strong><p>空签署栏不算签字或盖章</p></div>
      <div><span>人工复核</span><strong>{outcome.human_review_required ? "必须" : "无需"}</strong><p>资料不足不会被 Agent 猜测为通过</p></div>
    </section>
    <div className="legal-review-documents">{outcome.documents.map((document) => {
      const attentionItems = document.assessments.filter((assessment) => assessment.status !== "not_triggered");
      return <details key={document.document_id} className={`is-${document.highest_triggered_level}`}>
        <summary>
          <span><b>{document.document_id}</b><strong>{document.document_name}</strong></span>
          <span><em>{legalDocumentRiskLabel(document.highest_triggered_level)}</em><small>{document.triggered_count} 条已触发 · {document.unverifiable_count} 条资料不足</small></span>
          <IconChevronDown aria-hidden="true" />
        </summary>
        <p>{document.summary}</p>
        <ol aria-label={`${document.document_name} 的 21 条规则核查`}>{document.assessments.map((assessment) => <li key={assessment.assessment_id} className={`is-${assessment.status}`}>
          <header><span><b>{assessment.rule_id}</b><strong>{assessment.rule_name}</strong></span><span><em>规则等级：{legalRuleLevelLabel(assessment.rule_level)}</em><mark>{legalAssessmentStatusLabel(assessment.status)}</mark></span></header>
          <dl><div><dt>原文位置</dt><dd>{assessment.source_locator}</dd></div><div><dt>原文摘录</dt><dd>{assessment.excerpt}</dd></div><div><dt>来源事实</dt><dd>{assessment.fact}</dd></div><div><dt>规则判断</dt><dd>{assessment.judgment}</dd></div><div><dt>为什么</dt><dd>{assessment.reason}</dd></div><div><dt>处理与退出</dt><dd>{assessment.owner}：{assessment.remediation_action}；{assessment.exit_condition}</dd></div></dl>
        </li>)}</ol>
        <footer><span>共 21 项：{attentionItems.length} 项需要关注，{21 - attentionItems.length} 项在当前来源下未触发。</span></footer>
      </details>;
    })}</div>
    <footer><IconShieldCheck aria-hidden="true" /><span>这是固定 Legal-020 资料的辅助核查。它不构成正式法律意见，不证明签署有效，不代表授权已生效。</span></footer>
  </section>;
}

function candidateAssessmentStatusLabel(status: CandidateConditionAssessment["status"]): string {
  return {
    met: "有来源支持",
    not_met: "明确不满足",
    unverifiable: "资料不足",
    human_exception_required: "需人工例外判断",
  }[status];
}

function candidateRecommendationLabel(recommendation: CandidateRoleReview["recommendation"]): string {
  return {
    recommended_for_human_review: "建议进入人工复核",
    explicit_hard_gap: "存在明确硬条件缺口",
    insufficient_evidence: "资料不足，需补证",
    exception_review_required: "需决定是否适用例外",
  }[recommendation];
}

function candidateConditionTypeLabel(type: CandidateConditionAssessment["condition_type"]): string {
  return {
    responsibility: "岗位职责",
    default_threshold: "默认门槛",
    required: "必要项",
    preferred: "优先项",
    bonus: "加分项",
  }[type];
}

function CandidateReviewOutcomePanel({ outcome, deterministicPassed }: { outcome: CandidateReviewOutcome; deterministicPassed: boolean }) {
  const roles = Array.from(new Set(outcome.reviews.map((review) => review.role_id)));
  return <section className={`candidate-review-outcome is-${outcome.status}`} aria-label="双岗位候选人辅助筛选结论">
    <header>
      <IconAlertTriangle aria-hidden="true" />
      <div><span>招聘辅助筛选</span><h3>{outcome.decision}</h3><p>{outcome.summary}</p></div>
      <b>{outcome.review_count} 组岗位匹配 · 全部待 HR 决定</b>
    </header>
    <ol className="candidate-review-statuses" aria-label="确定性验证、岗位建议与最终招聘决定">
      <li className={deterministicPassed ? "is-passed" : "is-failed"}><span>1</span><div><b>来源与成果</b><strong>{deterministicPassed ? "确定性检查通过" : "确定性检查未通过"}</strong><p>{deterministicPassed ? `${outcome.role_count} 份 JD、${outcome.candidate_count} 份简历与 ${outcome.assessment_count} 条条件已由服务端重算。` : "来源、解析或成果结构未通过验证，当前建议不能采用。"}</p></div></li>
      <li className="is-review"><span>2</span><div><b>岗位匹配建议</b><strong>有依据，也有缺口</strong><p>有来源支持 {outcome.met_count} 条 · 明确不满足 {outcome.not_met_count} 条 · 资料不足 {outcome.unverifiable_count} 条 · 需例外判断 {outcome.human_exception_count} 条</p></div></li>
      <li className="is-pending"><span>3</span><div><b>最终 HR 决定</b><strong>尚未发生</strong><p>本轮没有录用、淘汰、通知候选人或写入 ATS；所有建议都要由招聘人员复核。</p></div></li>
    </ol>
    <section className="candidate-review-summary" aria-label="岗位匹配建议汇总">
      <div><span>建议人工复核</span><strong>{outcome.recommended_for_human_review_count}</strong><p>只表示必要项已有来源支持</p></div>
      <div><span>明确硬条件缺口</span><strong>{outcome.explicit_hard_gap_count}</strong><p>仍不是自动淘汰决定</p></div>
      <div><span>资料不足</span><strong>{outcome.insufficient_evidence_count}</strong><p>缺失不会被推断为否定</p></div>
      <div><span>人工例外</span><strong>{outcome.exception_review_required_count}</strong><p>服务端不会替 HR 适用例外</p></div>
    </section>
    <div className="candidate-review-roles">{roles.map((roleId) => {
      const reviews = outcome.reviews.filter((review) => review.role_id === roleId);
      const roleName = reviews[0]?.role_name ?? roleId;
      return <section key={roleId} aria-label={`${roleName}岗位候选人建议`}>
        <header><div><span>岗位</span><h4>{roleName}</h4></div><b>{reviews.length} 名候选人</b></header>
        <div className="candidate-review-candidates">{reviews.map((review) => <details key={review.review_id} className={`is-${review.recommendation}`}>
          <summary>
            <span><b>{review.candidate_id}</b><strong>{review.candidate_name}</strong></span>
            <span><em>{candidateRecommendationLabel(review.recommendation)}</em><small>支持 {review.met_count} · 缺口 {review.not_met_count} · 资料不足 {review.unverifiable_count} · 例外 {review.human_exception_count}</small></span>
            <IconChevronDown aria-hidden="true" />
          </summary>
          <p>{review.summary}</p>
          <ol aria-label={`${review.candidate_name}在${roleName}岗位的逐条件核对`}>{review.assessments.map((assessment) => <li key={assessment.assessment_id} className={`is-${assessment.status}`}>
            <header><span><b>{assessment.condition_id}</b><strong>{assessment.condition_label}</strong></span><span><em>{candidateConditionTypeLabel(assessment.condition_type)}</em><mark>{candidateAssessmentStatusLabel(assessment.status)}</mark></span></header>
            <dl>
              <div><dt>JD 原文</dt><dd><b>{assessment.jd_locator}</b>{assessment.jd_excerpt}</dd></div>
              <div><dt>简历原文</dt><dd><b>{assessment.resume_locator}</b>{assessment.resume_excerpt}</dd></div>
              <div><dt>来源事实</dt><dd>{assessment.fact}</dd></div>
              <div><dt>服务端判断</dt><dd>{assessment.judgment} {assessment.reason}</dd></div>
              <div><dt>面试或补证</dt><dd>{assessment.review_action}</dd></div>
              <div><dt>责任与退出</dt><dd>{assessment.owner}：{assessment.exit_condition}</dd></div>
            </dl>
          </li>)}</ol>
        </details>)}</div>
      </section>;
    })}</div>
    <footer><IconShieldCheck aria-hidden="true" /><span>固定 hr-001 辅助筛选只核对公开 JD 与简历事实。它不是正式录用决定、背景调查或公平性证明。</span></footer>
  </section>;
}

function formatFinanceAmount(value: string): string {
  const parsed = Number(value);
  return Number.isFinite(parsed)
    ? new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 }).format(parsed)
    : value;
}

function FinanceReviewOutcomePanel({ outcome, deterministicPassed }: { outcome: FinanceReviewOutcome; deterministicPassed: boolean }) {
  const hasCandidates = outcome.candidate_count > 0;
  return <section className={`finance-review-outcome is-${hasCandidates ? "candidates" : "clear"}`} aria-label="跨期往来风险候选复核结论">
    <header>
      <IconAlertTriangle aria-hidden="true" />
      <div><span>财务复核结论</span><h3>这是跨期风险候选，不是付款、核销、记账或坏账确认</h3><p>{outcome.decision}</p></div>
      <b>{hasCandidates ? `发现 ${outcome.candidate_count} 条候选` : "当前 0 条候选"}</b>
    </header>
    <ol className="finance-review-statuses" aria-label="确定性验证、风险候选与最终财务处置">
      <li className={deterministicPassed ? "is-passed" : "is-failed"}><span>1</span><div><b>来源、计算与成果</b><strong>{deterministicPassed ? "确定性检查通过" : "确定性检查未通过"}</strong><p>{deterministicPassed ? "三个固定期间、两张 2026 明细和跨期说明均由服务端重新解析复算。" : "来源或成果没有通过服务端复算，当前文件不得采用。"}</p></div></li>
      <li className={hasCandidates ? "is-review" : "is-clear"}><span>2</span><div><b>跨期风险候选</b><strong>{hasCandidates ? `发现 ${outcome.candidate_count} 条，需财务复核` : "当前启发式未发现候选"}</strong><p>{hasCandidates ? "候选不是业务定论；展开可查看三期金额和原表位置。" : "没有发现候选也不等于账务无风险，仍需财务人员复核。"}</p></div></li>
      <li className="is-pending"><span>3</span><div><b>最终财务处置</b><strong>尚未发生</strong><p>本轮没有付款、核销、记账或坏账确认，也没有修改 FORTE 原始工作簿。</p></div></li>
    </ol>
    <section className="finance-review-summary" aria-label="2026 期末与跨期候选摘要">
      <div><span>2026 期末未付</span><strong>{outcome.unpaid_count} 条</strong><p>正数贷方期末余额 · 合计 {formatFinanceAmount(outcome.unpaid_total)}</p></div>
      <div><span>2026 期末未收</span><strong>{outcome.unreceived_count} 条</strong><p>正数借方期末余额 · 合计 {formatFinanceAmount(outcome.unreceived_total)}</p></div>
      <div className={hasCandidates ? "is-candidate" : ""}><span>三期风险候选</span><strong>{outcome.candidate_count} 条</strong><p>{hasCandidates ? "需逐项财务复核" : "当前启发式未发现"}</p></div>
    </section>
    {hasCandidates ? <div className="finance-review-candidates" aria-label="僵尸账款候选明细">{outcome.candidates.map((candidate) => <details key={candidate.candidate_id}>
      <summary><span><b>{candidate.subject}</b><strong>{candidate.customer}</strong></span><span><em>需财务复核</em><small>三期金额完全相同</small></span><IconChevronDown aria-hidden="true" /></summary>
      <ol>{candidate.sources.map((source) => <li key={`${candidate.candidate_id}:${source.period_id}`}><span>{source.period_label}</span><strong>{formatFinanceAmount(source.ending_balance)}</strong><p>{source.file_name}</p><code>{source.locator}</code></li>)}</ol>
      <dl><div><dt>复核动作</dt><dd>{candidate.review_action}</dd></div><div><dt>退出条件</dt><dd>{candidate.exit_condition}</dd></div></dl>
    </details>)}</div> : <section className="finance-review-empty"><IconShieldCheck aria-hidden="true" /><div><strong>当前启发式未发现候选，仍需财务复核</strong><p>0 条候选只表示三期“正数借方期末余额完全相同”的固定条件没有命中。</p></div></section>}
    <details className="finance-review-method"><summary><IconEye aria-hidden="true" />查看方法、局限与处置边界</summary><div><p><b>方法</b>{outcome.method}</p><ul>{outcome.limitations.map((item) => <li key={item}>{item}</li>)}</ul></div></details>
    <footer><IconShieldCheck aria-hidden="true" /><span>固定 Finance-018 启发式适配器只生成可复核候选。最终判断和会计处理必须由财务人员完成。</span></footer>
  </section>;
}

const OUTBOUND_GROUP_LABELS: Record<OutboundRule["group"], string> = {
  TIME: "允许外呼时段", FREQ: "拨打频次", RECORD: "录音与保存", IDENTITY: "身份确认顺序",
  THIRD_PARTY: "第三方边界", PROHIBIT: "禁用话术", CONNECT: "接通与未接通", PTP: "承诺还款",
  SOFT: "软拒绝", HARD: "硬拒绝", DISPUTE: "投诉与异议", INVALID: "无效通话",
  TERMINAL: "流程终态", PAYMENT: "还款引导", REDIAL: "重拨间隔",
};

const OUTBOUND_PARAMETER_LABELS: Record<string, string> = {
  prohibited_start: "禁呼开始", prohibited_end: "允许开始", daily_call_max: "每日上限", hourly_window: "频次窗口",
  hourly_call_max: "窗口上限", recording_retention: "录音保存", emotion_transfer_threshold: "情绪阈值",
  redial_min_interval: "重拨间隔", source_terminal_count: "来源终态", identity_recording_order: "身份与录音顺序",
};

function OutboundFlowOutcomePanel({ outcome, deterministicPassed }: { outcome: OutboundFlowOutcome; deterministicPassed: boolean }) {
  const integrityPassed = Object.values(outcome.graph_integrity).every(Boolean);
  const completeCoverage = outcome.unsupported_count === 0 && outcome.conflict_count === 0;
  const groups = Object.entries(outcome.rules.reduce<Record<string, OutboundRule[]>>((result, rule) => {
    (result[rule.group] ??= []).push(rule);
    return result;
  }, {}));
  return <section className={`outbound-flow-outcome is-${outcome.status}`} aria-label="合规外呼流程设计复核结论">
    <header>
      <IconRoute aria-hidden="true" />
      <div><span>流程设计结论</span><h3>这是流程设计，不是拨号、CRM/短信执行，也不是法律意见</h3><p>{outcome.decision}</p></div>
      <b>{outcome.status === "approval_required" ? "等待业务与合规审批" : "规则或图结构未通过"}</b>
    </header>
    <ol className="outbound-flow-statuses" aria-label="来源验证、规则覆盖、审批与执行状态">
      <li className={deterministicPassed ? "is-passed" : "is-failed"}><span>1</span><div><b>来源与 DOCX</b><strong>{deterministicPassed ? "确定性检查通过" : "确定性检查未通过"}</strong><p>服务端从批准 Markdown 重新推导规则，并解析生成后的 DOCX 逐表核对。</p></div></li>
      <li className={completeCoverage && integrityPassed ? "is-passed" : "is-failed"}><span>2</span><div><b>规则覆盖与状态图</b><strong>{outcome.covered_count}/{outcome.atomic_requirement_count} 条覆盖 · {outcome.reachable_terminal_count}/{outcome.terminal_count} 个终态可达</strong><p>{completeCoverage && integrityPassed ? "当前未发现静默忽略、冲突或不可达路径。" : `不支持 ${outcome.unsupported_count} 条，冲突 ${outcome.conflict_count} 条，需要修复设计。`}</p></div></li>
      <li className="is-review"><span>3</span><div><b>最终合规审批</b><strong>尚未发生</strong><p>来源未提供制度版本或批准主体，业务与合规负责人仍需核对当前有效口径。</p></div></li>
      <li className="is-pending"><span>4</span><div><b>真实系统动作</b><strong>全部未发生</strong><p>未拨号、未写 CRM、未发短信、未写禁呼名单，也未实际转人工。</p></div></li>
    </ol>
    <section className="outbound-flow-summary" aria-label="规则和状态图摘要">
      <div><span>来源规则</span><strong>{outcome.source_rule_group_count} 组 · {outcome.atomic_requirement_count} 条</strong><p>逐条保留原文行号与映射位置</p></div>
      <div><span>状态图</span><strong>{outcome.node_count} 节点 · {outcome.edge_count} 边</strong><p>{outcome.guard_count} 个守卫条件</p></div>
      <div><span>终态可达</span><strong>{outcome.reachable_terminal_count}/{outcome.terminal_count}</strong><p>均从唯一 START 可遍历到达</p></div>
    </section>
    <section className="outbound-flow-parameters" aria-label="来源动态参数">
      {outcome.parameters.map((parameter) => <div key={parameter.name}><span>{OUTBOUND_PARAMETER_LABELS[parameter.name] ?? parameter.name}</span><strong>{parameter.value}{parameter.unit ? ` ${parameter.unit}` : ""}</strong></div>)}
    </section>
    <details className="outbound-flow-rules"><summary><IconEye aria-hidden="true" /><span><b>逐条查看来源规则与流程映射</b><small>{groups.length} 组规则，默认折叠</small></span><IconChevronDown aria-hidden="true" /></summary><div className="outbound-flow-rule-groups">{groups.map(([group, rules]) => <details key={group}>
      <summary><span><b>{OUTBOUND_GROUP_LABELS[group as OutboundRule["group"]] ?? group}</b><small>{rules.length} 条</small></span><IconChevronDown aria-hidden="true" /></summary>
      <ol>{rules.map((rule) => <li key={rule.rule_id} className={`is-${rule.coverage_state}`}>
        <header><code>{rule.rule_id}</code><b>{rule.coverage_state === "covered" ? "已覆盖" : rule.coverage_state === "unsupported" ? "暂不支持" : "存在冲突"}</b></header>
        <blockquote>{rule.excerpt}</blockquote>
        <dl><div><dt>原文位置</dt><dd>{rule.locator}</dd></div><div><dt>流程要求</dt><dd>{rule.expected_action}</dd></div><div><dt>映射位置</dt><dd>{[...rule.mapped_node_ids, ...rule.mapped_edge_ids, ...rule.mapped_guard_ids, ...rule.mapped_terminal_ids].join("、") || "尚未映射"}</dd></div></dl>
      </li>)}</ol>
    </details>)}</div></details>
    <details className="outbound-flow-terminals"><summary><IconRoute aria-hidden="true" />查看可达终态与图完整性</summary><div><ul>{outcome.terminals.map((terminal) => <li key={terminal.terminal_id}><b>{terminal.label}</b><small>{terminal.source_listed ? "来源列出" : "安全补充终态"}</small></li>)}</ul><p>{outcome.summary}</p></div></details>
    <footer><IconShieldCheck aria-hidden="true" /><span>固定 Operations-008 流程设计适配器，不是外呼系统、最新监管验证或生产审批工具。</span></footer>
  </section>;
}

function customerSampleStatus(sample: CustomerSampleDecision): string {
  if (sample.duplicate_of) return `精确重复，保留样本 ${sample.duplicate_of}`;
  if (sample.exclusion_reason === "unclassified") return "未命中画像，已排除";
  return sample.final_label ?? "待复核";
}

function CustomerSegmentationOutcomePanel({ outcome, deterministicPassed }: { outcome: CustomerSegmentationOutcome; deterministicPassed: boolean }) {
  const profileEntries = Object.entries(outcome.profile_counts);
  return <section className={`customer-segmentation-outcome is-${outcome.status}`} aria-label="客户画像清洗与销售策略草案复核">
    <header>
      <IconAdjustments aria-hidden="true" />
      <div><span>公开样本清洗与画像</span><h3>这是画像清洗与策略草案，不是真实客户研究、销售效果证明或 CRM 执行</h3><p>{outcome.decision}</p></div>
      <b>{outcome.source_row_count} 个原始行 · {outcome.classified_count} 条分类</b>
    </header>
    <ol className="customer-segmentation-statuses" aria-label="来源验证、清洗事实、策略复核与外部动作">
      <li className={deterministicPassed ? "is-passed" : "is-failed"}><span>1</span><div><b>来源与两份成果</b><strong>{deterministicPassed ? "确定性检查通过" : "确定性检查未通过"}</strong><p>{deterministicPassed ? "服务端重新读取问卷和规则，再解析最终 Markdown 与 CSV 逐字段核对。" : "来源、清洗或成果结构未通过验证，当前分类不得采用。"}</p></div></li>
      <li className="is-review"><span>2</span><div><b>画像清洗事实</b><strong>{outcome.classified_count} 条分类 · {outcome.excluded_count} 条排除</strong><p>重复口径是公开假设，canonical 中多标签优先级 witness 为 {outcome.priority_witness_count} 个。</p></div></li>
      <li className="is-pending"><span>3</span><div><b>销售策略草案</b><strong>待销售负责人补充和批准</strong><p>规则只批准报告栏目，没有批准话术、主推功能、行业结论或销售优先级。</p></div></li>
      <li className="is-pending"><span>4</span><div><b>客户与 CRM 动作</b><strong>全部未发生</strong><p>未联系客户、未写 CRM、未创建商机，也未触发任何营销动作。</p></div></li>
    </ol>
    <section className="customer-segmentation-summary" aria-label="画像清洗动态摘要">
      <div><span>原始行</span><strong>{outcome.source_row_count}</strong><p>{outcome.unique_payload_count} 条唯一业务载荷</p></div>
      <div><span>精确重复</span><strong>{outcome.duplicate_count}</strong><p>按 exact_non_id_payload 保留第一条</p></div>
      <div><span>完成分类</span><strong>{outcome.classified_count}</strong><p>{profileEntries.map(([label, count]) => `${label} ${count}`).join(" · ")}</p></div>
      <div><span>无法归类</span><strong>{outcome.unclassified_count}</strong><p>连同重复共排除 {outcome.excluded_count} 条</p></div>
    </section>
    <article className="customer-segmentation-assumption"><IconAlertTriangle aria-hidden="true" /><div><b>重复口径仍需业务确认</b><p>来源只说“重复保留第一条”，没有定义重复键。当前固定适配器仅把除样本 ID 外所有原始字段完全相同视为重复。</p></div></article>
    <div className="customer-segmentation-samples" aria-label="逐样本清洗与画像裁决">{outcome.samples.map((sample) => <details key={`${sample.sample_id}:${sample.source_row}`} className={sample.duplicate_of ? "is-duplicate" : sample.exclusion_reason ? "is-excluded" : "is-classified"}>
      <summary><span><b>样本 {sample.sample_id}</b><strong>{customerSampleStatus(sample)}</strong></span><span><small>{sample.industry} · {sample.company_size}</small><em>{sample.source_locator}</em></span><IconChevronDown aria-hidden="true" /></summary>
      <dl>
        <div><dt>原始评分</dt><dd>{Object.entries(sample.raw_scores).map(([field, value]) => `${field}=${value || "空"}`).join(" · ")}</dd></div>
        <div><dt>清洗评分</dt><dd>{Object.entries(sample.cleaned_scores).map(([field, value]) => `${field}=${value}`).join(" · ")}</dd></div>
        <div><dt>清洗转换</dt><dd>{sample.transformations.length > 0 ? sample.transformations.join("；") : "无需转换"}</dd></div>
        <div><dt>画像命中</dt><dd>{sample.matched_profiles.length > 0 ? sample.matched_profiles.join("、") : "未命中"}{sample.priority_applied ? `；按 ${outcome.parameters.profile_priority.join(" > ")} 选出唯一标签` : "；未触发多标签优先级"}</dd></div>
        <div><dt>最终处理</dt><dd>{customerSampleStatus(sample)}</dd></div>
        <div><dt>来源规则</dt><dd>{sample.rule_refs.join("、")}</dd></div>
      </dl>
    </details>)}</div>
    <details className="customer-segmentation-rules"><summary><IconEye aria-hidden="true" /><span><b>查看来源规则与动态参数</b><small>{outcome.rules.length} 条规则 · 缺失值={outcome.parameters.missing_score_default} · 优先级 {outcome.parameters.profile_priority.join(" > ")}</small></span><IconChevronDown aria-hidden="true" /></summary><ol>{outcome.rules.map((rule) => <li key={rule.rule_id}><header><code>{rule.rule_id}</code><b>{rule.locator}</b></header><blockquote>{rule.excerpt}</blockquote><p>{rule.parameters.join(" · ") || "无额外参数"}</p></li>)}</ol></details>
    <footer><IconShieldCheck aria-hidden="true" /><span>固定 Sales-020 公开样本适配器。重复口径和策略内容仍需业务负责人批准，不是 CRM、自动营销、真实客户研究或通用分群引擎。</span></footer>
  </section>;
}

function sreFact(value: unknown): string {
  if (Array.isArray(value)) return value.join("、");
  if (value && typeof value === "object") {
    const range = value as Record<string, unknown>;
    if (typeof range.min === "number" && typeof range.max === "number") return `${range.min}-${range.max}`;
    return JSON.stringify(value);
  }
  return String(value ?? "-");
}

function SREDiagnosisOutcomePanel({ outcome, deterministicPassed }: { outcome: SREDiagnosisOutcome; deterministicPassed: boolean }) {
  const proposalCount = outcome.proposal_count + outcome.business_mitigation_count;
  const metricCards = [
    ["查询 QPS", `${sreFact(outcome.metric_facts.query_qps_baseline)} → ${sreFact(outcome.metric_facts.query_qps)}/s`, `${sreFact(outcome.metric_facts.query_qps_multiplier)} 倍`],
    ["写入 QPS", `${sreFact(outcome.metric_facts.write_qps_baseline)} → ${sreFact(outcome.metric_facts.write_qps)}/s`, `${sreFact(outcome.metric_facts.write_qps_multiplier)} 倍`],
    ["节点口径", `${sreFact(outcome.node_facts.declared_count)} 声明 / ${sreFact(outcome.node_facts.listed_count)} 列表`, `${sreFact(outcome.node_facts.listed_master_count)} master · ${sreFact(outcome.node_facts.listed_data_count)} data`],
    ["分片口径", `${sreFact(outcome.cluster_facts.health_unassigned)} health / ${sreFact(outcome.cluster_facts.detail_unassigned)} 明细`, "来源存在冲突"],
  ];
  return <section className={`sre-diagnosis-outcome is-${outcome.status}`} aria-label="SRE 离线事故复盘与止损提案">
    <header>
      <IconDatabase aria-hidden="true" />
      <div><span>SRE 离线复盘</span><h3>这是固定公开日志的离线复盘与止损提案，不是在线监控、根因定论或命令执行回执</h3><p>{outcome.decision}</p></div>
      <b>{outcome.conflict_count} 组冲突待核实</b>
    </header>
    <ol className="sre-diagnosis-statuses" aria-label="成果验证、来源冲突、SRE 复核与实际动作状态">
      <li className={deterministicPassed ? "is-passed" : "is-failed"}><span>1</span><div><b>来源与两份成果</b><strong>{deterministicPassed ? "确定性检查通过" : "确定性检查未通过"}</strong><p>服务端重读批准日志，并独立解析最终 Markdown 和 CSV 逐字段核对。</p></div></li>
      <li className={outcome.conflict_count > 0 ? "is-review" : "is-passed"}><span>2</span><div><b>观察与来源冲突</b><strong>{outcome.observation_count} 条观察 · {outcome.conflict_count} 组冲突</strong><p>确定性通过表示冲突被识别和保留，不表示日志内部数据一致。</p></div></li>
      <li className="is-review"><span>3</span><div><b>假设与动作提案</b><strong>{outcome.hypothesis_count} 个假设 · {proposalCount} 个提案待 SRE 复核</strong><p>生产 endpoint 仍未解析，参数、风险、前置、回滚和验证都需审批。</p></div></li>
      <li className="is-pending"><span>4</span><div><b>真实集群与业务动作</b><strong>全部未发生</strong><p>未连接 Elasticsearch，未执行 HTTP/ES 命令，也未实施限流或查询降级。</p></div></li>
    </ol>
    <section className="sre-diagnosis-summary" aria-label="动态日志事实摘要">{metricCards.map(([label, value, note]) => <div key={label}><span>{label}</span><strong>{value}</strong><p>{note}</p></div>)}</section>
    <article className="sre-diagnosis-target"><IconAlertTriangle aria-hidden="true" /><div><b>命令目标尚未确定</b><p>日志中的 10.1.1.1 是 dedicated master，不能直接拿来发送客户端请求。所有提案都等待 SRE 提供非 dedicated-master 的批准协调入口。</p></div></article>
    <details className="sre-diagnosis-details sre-conflicts" open><summary><IconAlertTriangle aria-hidden="true" /><span><b>查看 {outcome.conflict_count} 组来源冲突</b><small>冲突被识别，不等于已解决</small></span><IconChevronDown aria-hidden="true" /></summary><ol>{outcome.source_conflicts.map((conflict) => <li key={conflict.conflict_id}>
      <header><code>{conflict.conflict_id}</code><b>{conflict.status === "open" ? "待核实" : "已解决"}</b></header><h4>{conflict.title}</h4><p>{conflict.statement}</p><dl><div><dt>来源位置</dt><dd>{conflict.locators.join(" · ")}</dd></div><div><dt>为什么重要</dt><dd>{conflict.impact}</dd></div></dl>
    </li>)}</ol></details>
    <details className="sre-diagnosis-details sre-hypotheses"><summary><IconEye aria-hidden="true" /><span><b>查看假设、支持与反证</b><small>{outcome.hypothesis_count} 个有边界假设</small></span><IconChevronDown aria-hidden="true" /></summary><ol>{outcome.hypotheses.map((hypothesis) => <li key={hypothesis.hypothesis_id}>
      <header><code>{hypothesis.hypothesis_id}</code><b>置信度 {hypothesis.confidence}</b></header><p>{hypothesis.statement}</p><dl><div><dt>支持位置</dt><dd>{hypothesis.supporting_locators.join(" · ")}</dd></div><div><dt>反证/待核实</dt><dd>{hypothesis.counter_evidence_locators.join(" · ") || "无"}</dd></div><div><dt>当前局限</dt><dd>{hypothesis.limitations.join("；")}</dd></div></dl>
    </li>)}</ol></details>
    <details className="sre-diagnosis-details sre-proposals"><summary><IconRoute aria-hidden="true" /><span><b>查看 {proposalCount} 个未执行提案</b><small>{outcome.proposal_count} 个 ES 提案 · {outcome.business_mitigation_count} 个业务止损提案</small></span><IconChevronDown aria-hidden="true" /></summary><ol>{[...outcome.action_proposals, ...outcome.business_mitigations].map((proposal) => <li key={proposal.proposal_id} className={`is-${proposal.risk_level}`}>
      <header><span><code>{proposal.proposal_id}</code><h4>{proposal.title}</h4></span><b>{proposal.risk_level === "high" ? "高风险" : proposal.risk_level === "medium" ? "中风险" : "低风险"} · 未执行</b></header>
      {proposal.command_template ? <pre><code>{proposal.command_template}</code></pre> : <p>{proposal.action_text}</p>}
      <dl><div><dt>目标</dt><dd>{proposal.target_status === "unresolved" ? "未解析，等待批准入口" : "不使用 ES endpoint"}</dd></div><div><dt>前置条件</dt><dd>{proposal.preconditions.join("；")}</dd></div><div><dt>回滚/停止</dt><dd>{proposal.rollback}</dd></div><div><dt>执行后验证</dt><dd>{proposal.verify_after.join("；")}</dd></div>{proposal.official_reference && <div><dt>官方 API 语义参考</dt><dd>{proposal.official_reference}</dd></div>}</dl>
    </li>)}</ol></details>
    <details className="sre-diagnosis-details sre-observations"><summary><IconFileDescription aria-hidden="true" /><span><b>逐条查看日志观察</b><small>{outcome.observation_count} 条 · {outcome.unclassified_count} 条待人工分类</small></span><IconChevronDown aria-hidden="true" /></summary><ol>{outcome.observations.map((observation) => <li key={observation.observation_id} className={observation.status === "unclassified" ? "is-unclassified" : ""}><header><code>{observation.observation_id}</code><b>{observation.category}</b></header><p>{observation.statement}</p><blockquote>{observation.excerpt}</blockquote><small>{observation.locator}</small></li>)}</ol></details>
    <footer><IconShieldCheck aria-hidden="true" /><span>固定 SRE-010 离线复盘适配器。它不是在线监控、根因确定器、Elasticsearch Connector、命令执行器或生产变更审批。</span></footer>
  </section>;
}

function uxRowStatusLabel(status: UXRowDecision["status"]): string {
  return { included: "进入聚合", excluded: "无痛点，计入分母", manual_review: "待人工核对" }[status];
}

function UXPrioritizationOutcomePanel({ outcome, deterministicPassed }: { outcome: UXPrioritizationOutcome; deterministicPassed: boolean }) {
  const [priorityFilter, setPriorityFilter] = useState("ALL");
  const [pageFilter, setPageFilter] = useState("ALL");
  const pages = Array.from(new Set(outcome.groups.map((group) => group.page_name)));
  const visibleGroups = outcome.groups.filter((group) => (priorityFilter === "ALL" || group.priority === priorityFilter) && (pageFilter === "ALL" || group.page_name === pageFilter));
  const visibleRows = outcome.row_decisions.filter((row) => pageFilter === "ALL" || row.page_name === pageFilter);
  const prioritySummary = ["P0", "P1", "P2", "P3", "P4"].map((label) => `${label} ${outcome.priority_counts[label] ?? 0}`).join(" · ");
  return <section className={`ux-prioritization-outcome is-${outcome.status}`} aria-label="交互痛点全量优先级复核">
    <header>
      <IconAdjustments aria-hidden="true" />
      <div><span>UX 离线优先级排序</span><h3>这是固定公开日志的离线排序，不是用户研究、线上遥测、设计效果证明或自动修复</h3><p>{outcome.decision}</p></div>
      <b>{outcome.analyzed_row_count}/{outcome.source_row_count} 行完整覆盖</b>
    </header>
    <ol className="ux-prioritization-statuses" aria-label="来源验证、全量日志、优先级复核与生产动作">
      <li className={deterministicPassed ? "is-passed" : "is-failed"}><span>1</span><div><b>三份来源与两份成果</b><strong>{deterministicPassed ? "确定性检查通过" : "确定性检查未通过"}</strong><p>服务端读取完整 XLSX，并重新解析规则、页面规范和最终两份 CSV 逐字段核对。</p></div></li>
      <li className="is-review"><span>2</span><div><b>完整日志覆盖与数据质量</b><strong>{outcome.included_pain_row_count} 行有痛点 · {outcome.excluded_no_pain_count} 行无痛点</strong><p>{outcome.success_with_pain_count} 行“成功但有痛点”；{outcome.duplicate_group_count} 个重复组未去重，额外重复事件 {outcome.duplicate_extra_count} 条。</p></div></li>
      <li className="is-review"><span>3</span><div><b>优先级与来源边界</b><strong>{outcome.group_count} 组 · {prioritySummary}</strong><p>{outcome.mappings.length} 个映射是受控适配器假设；{outcome.rule_conflicts.length} 组 3% 来源冲突、{outcome.uncovered_spec_count} 个规范元素未覆盖。</p></div></li>
      <li className="is-pending"><span>4</span><div><b>方案批准与生产动作</b><strong>全部尚未发生</strong><p>没有批准的具体优化方案，也没有修改生产界面、发布版本或创建 A/B 实验。</p></div></li>
    </ol>
    <section className="ux-prioritization-summary" aria-label="全量日志动态摘要">
      <div><span>全量分母</span><strong>{outcome.source_row_count}</strong><p>无痛点和成功记录都保留在分母</p></div>
      <div><span>痛点聚合</span><strong>{outcome.group_count}</strong><p>page × operation × pain</p></div>
      <div><span>成功但有痛点</span><strong>{outcome.success_with_pain_count}</strong><p>不能统称为失败记录</p></div>
      <div><span>待复核映射</span><strong>{outcome.mappings.length}</strong><p>{outcome.unmapped_count} 个操作当前未映射</p></div>
    </section>
    {outcome.rule_conflicts.map((conflict) => <article key={conflict.conflict_id} className="ux-prioritization-conflict"><IconAlertTriangle aria-hidden="true" /><div><b>{conflict.title}</b><p>{conflict.statement}</p><small>{conflict.impact} · {conflict.locators.join("、")}</small></div></article>)}
    <nav className="ux-prioritization-filters" aria-label="优先级和页面筛选">
      <div><span>优先级</span>{["ALL", "P0", "P1", "P2", "P3", "P4"].map((label) => <button key={label} type="button" className={priorityFilter === label ? "is-active" : ""} onClick={() => setPriorityFilter(label)}>{label === "ALL" ? "全部" : `${label} ${outcome.priority_counts[label] ?? 0}`}</button>)}</div>
      <div><span>页面</span><select value={pageFilter} onChange={(event) => setPageFilter(event.target.value)} aria-label="按页面筛选"><option value="ALL">全部页面</option>{pages.map((page) => <option key={page} value={page}>{page}</option>)}</select></div>
    </nav>
    <section className="ux-prioritization-groups" aria-label="优先级组合列表">
      <header><div><span>当前视图</span><h4>{visibleGroups.length} 个聚合组合</h4></div><small>P0 是来源矩阵优先级，不代表已经立项。</small></header>
      <div>{visibleGroups.map((group) => <details key={group.group_id} className={`is-${group.priority?.toLowerCase() ?? "ambiguous"}`}>
        <summary><span><b>{group.priority ?? "待确认"}</b><strong>{group.page_name} · {group.operation}</strong><small>{group.pain_type} · {group.scenario_count}/{group.denominator} · {group.frequency}</small></span><span><em>{group.element_name}</em><IconChevronDown aria-hidden="true" /></span></summary>
        <dl>
          <div><dt>规范要求</dt><dd>{group.spec_requirement}</dd></div>
          <div><dt>来源处置</dt><dd>{group.disposition}</dd></div>
          <div><dt>精确占比</dt><dd>{group.ratio}，分母为全部 {group.denominator} 条操作</dd></div>
          <div className="ux-prioritization-rule-refs"><dt>为何这样分级</dt><dd><ol>{group.rule_refs.map((ref) => <li key={`${ref.role}:${ref.rule_id}`}><span>{ref.role === "severity" ? "严重度" : ref.role === "frequency" ? "频率" : "优先级"}{ref.application === "conflict_side" ? "冲突侧" : "已采用"}</span><code>{ref.rule_id}</code><small>{ref.locator}</small></li>)}</ol>{group.priority === null && <p>当前边界存在两种频率解释，因此未应用优先级矩阵规则。</p>}</dd></div>
          <div><dt>映射依据</dt><dd>{group.mapping_basis}</dd></div>
          <div><dt>具体方案</dt><dd>{group.suggestion_template}</dd></div>
          <div><dt>数据质量</dt><dd>{group.data_quality_flags.length > 0 ? group.data_quality_flags.join("、") : "当前贡献行未标记额外问题"}</dd></div>
        </dl>
        <details className="ux-prioritization-locators"><summary>查看 {group.contributing_row_locators.length} 条贡献来源位置</summary><ol>{group.contributing_row_locators.map((locator) => <li key={locator}><code>{locator}</code></li>)}</ol></details>
      </details>)}</div>
    </section>
    <details className="ux-prioritization-rows"><summary><IconFileDescription aria-hidden="true" /><span><b>逐行查看原始日志裁决</b><small>{visibleRows.length} 行 · included / excluded / manual_review 全部保留</small></span><IconChevronDown aria-hidden="true" /></summary><div>{visibleRows.map((row) => <details key={row.row_number} className={`is-${row.status}`}>
      <summary><span><b>第 {row.row_number} 行</b><strong>{row.page_name} · {row.operation}</strong><small>{row.pain_type} · {uxRowStatusLabel(row.status)}</small></span><IconChevronDown aria-hidden="true" /></summary>
      <dl><div><dt>来源位置</dt><dd><code>{row.locator}</code></dd></div><div><dt>结果与原因</dt><dd>{row.operation_result} · {row.failure_reason || "来源未填写失败原因"}</dd></div><div><dt>误触 / 退出 / 重试</dt><dd>{row.misclick_count} / {row.exit_node || "空"} / {row.retry_count}</dd></div><div><dt>服务端处理</dt><dd>{row.reason}</dd></div><div><dt>数据质量</dt><dd>{row.data_quality_flags.join("、") || "无额外标记"}</dd></div>{row.duplicate_group_id && <div><dt>重复事件</dt><dd>{row.duplicate_group_id} · 第 {row.duplicate_ordinal} 条，仍计入分母</dd></div>}</dl>
    </details>)}</div></details>
    <details className="ux-prioritization-rules"><summary><IconEye aria-hidden="true" /><span><b>查看来源规则、页面规范与映射假设</b><small>{outcome.rules.length} 条规则 · {outcome.specs.length} 个规范元素 · {outcome.mappings.length} 个映射</small></span><IconChevronDown aria-hidden="true" /></summary><div><section><h4>来源规则</h4>{outcome.rules.map((rule) => <article key={rule.rule_id}><code>{rule.rule_id}</code><b>{rule.name}</b><p>{rule.excerpt}</p><small>{rule.locator}</small></article>)}</section><section><h4>映射假设</h4>{outcome.mappings.map((mapping) => <article key={mapping.mapping_id}><code>{mapping.mapping_id}</code><b>{mapping.page_name} · {mapping.operation}</b><p>{mapping.element_name ?? "未映射"} · {mapping.mapping_basis}</p></article>)}</section></div></details>
    <footer><IconShieldCheck aria-hidden="true" /><span>固定 uiux-021 离线优先级适配器。它不是用户研究、线上遥测、通用产品分析、设计效果验证、自动改 UI、A/B 实验或生产发布。</span></footer>
  </section>;
}

function narrativeConflictLabel(kind: NarrativeConflict["kind"]) {
  const labels: Record<NarrativeConflict["kind"], string> = {
    incomplete_coverage: "覆盖范围不完整",
    outcome_count_mismatch: "数量与服务端复算不一致",
    priority_mismatch: "优先级与规则台账不一致",
    unsupported_solution_claim: "把未批准方案写成当前结论",
    redundant_completed_work: "重复要求已经完成的计算",
    outcome_revision_mismatch: "引用了过期成果版本",
  };
  return labels[kind];
}

function NarrativeReconciliationPanel({ reconciliation }: { reconciliation: NarrativeReconciliation }) {
  const isRejected = reconciliation.model_disposition === "rejected";
  const isSupplemental = reconciliation.model_disposition === "supplemental";
  const modelOnly = reconciliation.authority === "model_only";
  const title = isRejected
    ? "成果已完成，模型说明未采用"
    : isSupplemental
      ? "当前结论来自服务端复算，模型说明仅作补充"
      : modelOnly
        ? "模型草稿，待人工复核"
        : "模型说明已与服务端事实对账";
  const detail = isRejected
    ? "模型说明与复算结果冲突。当前展示复算结果。"
    : isSupplemental
      ? "数值以已核验文件为准；补充说明待复核。"
      : modelOnly
        ? "核对原文后确认结论。"
        : "模型说明中的可比数字和优先级已与当前服务端复算结果对齐；服务端成果仍是事实权威。";
  return <section className={`narrative-reconciliation is-${reconciliation.model_disposition}`} aria-label="模型说明与服务端事实对账">
    <header>
      {isRejected || isSupplemental || modelOnly ? <IconAlertTriangle aria-hidden="true" /> : <IconShieldCheck aria-hidden="true" />}
      <div><span>说明采用回执</span><h3>{title}</h3><p>{detail}</p></div>
      <b>{isRejected ? "未采用" : isSupplemental ? "仅补充" : "已采用"}</b>
    </header>
    {reconciliation.conflicts.length > 0 && <details>
      <summary><IconRoute aria-hidden="true" />查看未采用原因（{reconciliation.conflicts.length} 项）<IconChevronDown aria-hidden="true" /></summary>
      <ol>{reconciliation.conflicts.map((conflict) => <li key={conflict.conflict_id} className={`is-${conflict.severity}`}>
        <div><b>{narrativeConflictLabel(conflict.kind)}</b><p>{conflict.narrative_excerpt}</p></div>
        <dl><div><dt>服务端事实</dt><dd>{conflict.expected}</dd></div><div><dt>模型说法</dt><dd>{conflict.observed}</dd></div></dl>
      </li>)}</ol>
    </details>}
  </section>;
}

function WorkspaceArtifactSection({ artifacts, receipts, compact = false, onOpenResult }: { artifacts: WorkspaceArtifact[]; receipts: EffectReceipt[]; compact?: boolean; onOpenResult?: () => void }) {
  const [downloading, setDownloading] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState("");
  const checkSummary = summarizeArtifactChecks(artifacts);
  const checklistUsage = new Map<string, number>();
  for (const artifact of artifacts) {
    const key = artifactChecklistKey(artifact);
    checklistUsage.set(key, (checklistUsage.get(key) ?? 0) + 1);
  }
  const latestReceipt = receipts.at(-1) ?? null;
  const boundary = latestReceipt && latestReceipt.status !== "passed" ? latestReceipt : null;
  const executionArtifact = artifacts.find((artifact) => artifact.execution_summary) ?? null;
  const businessGateOutcome = artifacts.find((artifact) => artifact.business_gate_outcome)?.business_gate_outcome
    ?? latestReceipt?.business_gate_outcome
    ?? null;
  const legalReviewOutcome = artifacts.find((artifact) => artifact.legal_review_outcome)?.legal_review_outcome
    ?? latestReceipt?.legal_review_outcome
    ?? null;
  const candidateReviewOutcome = artifacts.find((artifact) => artifact.candidate_review_outcome)?.candidate_review_outcome
    ?? latestReceipt?.candidate_review_outcome
    ?? null;
  const financeReviewOutcome = artifacts.find((artifact) => artifact.finance_review_outcome)?.finance_review_outcome
    ?? latestReceipt?.finance_review_outcome
    ?? null;
  const outboundFlowOutcome = artifacts.find((artifact) => artifact.outbound_flow_outcome)?.outbound_flow_outcome
    ?? latestReceipt?.outbound_flow_outcome
    ?? null;
  const customerSegmentationOutcome = artifacts.find((artifact) => artifact.customer_segmentation_outcome)?.customer_segmentation_outcome
    ?? latestReceipt?.customer_segmentation_outcome
    ?? null;
  const sreDiagnosisOutcome = artifacts.find((artifact) => artifact.sre_diagnosis_outcome)?.sre_diagnosis_outcome
    ?? latestReceipt?.sre_diagnosis_outcome
    ?? null;
  const uxPrioritizationOutcome = artifacts.find((artifact) => artifact.ux_prioritization_outcome)?.ux_prioritization_outcome
    ?? latestReceipt?.ux_prioritization_outcome
    ?? null;
  const businessBlocked = Boolean(businessGateOutcome && businessGateOutcome.status !== "passed");
  const deterministicPassed = artifacts.length > 0 && artifacts.every((artifact) => artifact.verifier_status === "passed");
  const downloadArtifact = async (artifact: WorkspaceArtifact) => {
    if (!artifact.download_path.startsWith("/v1/harness/runs/")) {
      setDownloadError("成果下载地址未通过客户端边界检查。");
      return;
    }
    setDownloading(artifact.artifact_id);
    setDownloadError("");
    try {
      const response = await fetch(`${API_BASE}${artifact.download_path}`, { headers: { "X-User-Id": "demo_user" } });
      if (!response.ok) throw new Error("成果文件完整性校验或下载失败。");
      const blobUrl = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = artifact.file_name;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(blobUrl);
    } catch (error) {
      setDownloadError(error instanceof Error ? error.message : "成果文件下载失败。");
    } finally {
      setDownloading(null);
    }
  };
  return <section className={`workspace-artifacts${boundary ? " is-bounded" : ""}${businessBlocked || outboundFlowOutcome?.status === "invalid" ? " has-business-block" : ""}${compact ? " is-delivery-overview" : ""}`} aria-labelledby="workspace-artifacts-title">
    <header>
      <IconFileDescription aria-hidden="true" />
      <div><span>运行工作区</span><h3 id="workspace-artifacts-title">{artifacts.length > 0 ? `Agent 已生成 ${artifacts.length} 份真实成果文件` : "这项任务尚不能生成可信成果"}</h3><p>{artifacts.length > 0 ? "文件已写入本次 Run 的隔离目录，原始 FORTE 文件没有被修改。" : boundary?.result}</p></div>
      <b>{businessGateOutcome?.status === "failed" ? `业务 Gate ${businessGateOutcome.failed_gate_count}/${businessGateOutcome.total_gate_count} 未通过` : businessGateOutcome?.status === "invalid" ? "来源校验失败" : candidateReviewOutcome ? "最终 HR 决定待人工处理" : financeReviewOutcome ? "最终财务处置待人工处理" : outboundFlowOutcome?.status === "invalid" ? "规则或图结构未通过" : outboundFlowOutcome ? "最终合规审批待人工处理" : customerSegmentationOutcome ? "策略草案待销售负责人复核" : sreDiagnosisOutcome ? `${sreDiagnosisOutcome.conflict_count} 组来源冲突待 SRE 核实` : uxPrioritizationOutcome ? `${uxPrioritizationOutcome.group_count} 组排序待 UX 负责人复核` : artifacts.length > 0 ? checkSummary.sameChecklist ? `${artifacts.length} 份成果共享 ${checkSummary.total} 项确定性检查，${checkSummary.passed}/${checkSummary.total} 通过` : checkSummary.shared ? `${artifacts.length} 份成果共 ${checkSummary.total} 项唯一确定性检查，${checkSummary.passed}/${checkSummary.total} 通过` : `${checkSummary.passed}/${checkSummary.total} 项检查通过` : "未伪造结果"}</b>
    </header>
    {uxPrioritizationOutcome && <UXPrioritizationOutcomePanel outcome={uxPrioritizationOutcome} deterministicPassed={deterministicPassed} />}
    {sreDiagnosisOutcome && <SREDiagnosisOutcomePanel outcome={sreDiagnosisOutcome} deterministicPassed={deterministicPassed} />}
    {customerSegmentationOutcome && <CustomerSegmentationOutcomePanel outcome={customerSegmentationOutcome} deterministicPassed={deterministicPassed} />}
    {outboundFlowOutcome && <OutboundFlowOutcomePanel outcome={outboundFlowOutcome} deterministicPassed={deterministicPassed} />}
    {financeReviewOutcome && <FinanceReviewOutcomePanel outcome={financeReviewOutcome} deterministicPassed={deterministicPassed} />}
    {candidateReviewOutcome && <CandidateReviewOutcomePanel outcome={candidateReviewOutcome} deterministicPassed={deterministicPassed} />}
    {legalReviewOutcome && <LegalReviewOutcomePanel outcome={legalReviewOutcome} deterministicPassed={deterministicPassed} />}
    {businessGateOutcome && <BusinessGateOutcomePanel outcome={businessGateOutcome} compact={compact} />}
    {executionArtifact && <ExecutionDetail enabled={compact && executionArtifact.verifier_status === "passed"} title="实际执行范围"><article className={`workspace-action-result${executionArtifact.verifier_status === "failed" ? " is-failed" : ""}`} aria-label="实际执行边界"><IconShieldCheck aria-hidden="true" /><div><span>这次实际发生了什么</span><h4>{executionArtifact.execution_summary}</h4><p>{executionArtifact.purpose}</p>{latestReceipt && <ul>{latestReceipt.prohibited_side_effects.map((item) => <li key={item}>{item}</li>)}</ul>}</div></article></ExecutionDetail>}
    {artifacts.length > 0 && <ol>{artifacts.map((artifact) => {
      const compactFinance = Boolean(artifact.finance_review_outcome && artifact.verifier_status === "passed");
      const supportingDetails = <>
      {(artifact.deliverable_type || artifact.covered_period || artifact.statistic_basis || artifact.purpose) && <dl className={`workspace-artifact-semantics${artifact.deliverable_type ? " has-deliverable-type" : ""}`}>
        {artifact.deliverable_type && <div><dt>成果类型</dt><dd>{artifact.deliverable_type}</dd></div>}
        {artifact.covered_period && <div><dt>{artifact.finance_review_outcome ? "涵盖期间" : artifact.deliverable_type ? "适用范围" : "涵盖期间"}</dt><dd>{artifact.covered_period}</dd></div>}
        {artifact.statistic_basis && <div><dt>{artifact.finance_review_outcome ? "统计口径" : artifact.deliverable_type ? "采用依据" : "统计口径"}</dt><dd>{artifact.statistic_basis}</dd></div>}
        {artifact.purpose && <div><dt>{artifact.finance_review_outcome ? "用途" : artifact.deliverable_type ? "使用边界" : "用途"}</dt><dd>{artifact.purpose}</dd></div>}
      </dl>}
      {artifact.key_outputs.length > 0 && <section className="workspace-artifact-key-outputs" aria-label={artifact.key_outputs_label ?? "关键输出"}><span>{artifact.key_outputs_label ?? `${artifact.key_outputs.length} 项关键输出`}</span><ul>{artifact.key_outputs.map((item) => <li key={item}>{item}</li>)}</ul></section>}
      {artifact.self_test && <section className="workspace-artifact-self-test" aria-label={`${artifact.scenario_id} 自测卡`}>
        <header><IconRoute aria-hidden="true" /><div><span>下载后可以自己验证</span><h5>{artifact.scenario_id} 自测卡</h5></div></header>
        <dl>
          <div><dt>输入</dt><dd>{artifact.self_test.instruction}</dd></div>
          <div><dt>预期文件</dt><dd>{artifact.self_test.expected_files.join("、")}</dd></div>
        </dl>
        <div className="workspace-artifact-self-test-commands"><b>依次运行</b>{artifact.self_test.commands.map((command) => <code key={command}>{command}</code>)}</div>
        {artifact.self_test.test_suites.length > 0 && <section className="workspace-artifact-test-suites" aria-label="真实测试清单">
          <header><div><span>真实测试清单</span><h6>{artifact.self_test.test_suites.reduce((total, suite) => total + suite.test_count, 0)} 项</h6></div><p>{artifact.self_test.test_manifest_matches_collected ? `页面测试 ID、${artifact.self_test.test_manifest_file ?? "test-manifest.json"} 与实际 collected IDs 是同一集合。` : "测试清单仍需核对。"}</p></header>
          <div>{artifact.self_test.test_suites.map((suite) => <details key={suite.suite_id}>
            <summary><span><b>{suite.label}</b><small>{suite.test_files.join(" · ")}</small></span><strong>{suite.test_count} 项</strong></summary>
            <ol aria-label={`${suite.label} 测试 ID`}>{suite.test_ids.map((testId) => <li key={testId}><code>{testId}</code></li>)}</ol>
          </details>)}</div>
        </section>}
        <details><summary><IconEye aria-hidden="true" />查看应通过的测试与失败信号</summary><div className="workspace-artifact-self-test-detail"><section><b>应通过</b><ul>{artifact.self_test.expected_checks.map((item) => <li key={item}>{item}</li>)}</ul></section><section><b>不要合并</b><ul>{artifact.self_test.failure_signals.map((item) => <li key={item}>{item}</li>)}</ul></section></div></details>
      </section>}
      {artifact.review_guidance && <aside className={`workspace-artifact-review${artifact.verifier_status === "failed" ? " is-failed" : ""}`}><IconAlertTriangle aria-hidden="true" /><div><b>{artifact.verifier_status === "failed" ? "下一步怎么处理" : "为什么仍需人工复核"}</b><p>{artifact.review_guidance}</p></div></aside>}
      </>;
      return <li key={artifact.artifact_id} className={artifact.verifier_status === "passed" ? "is-passed" : "is-failed"}>
      <div className="workspace-artifact-file"><span><IconFile aria-hidden="true" /></span><div><h4>{artifact.title}</h4><p>{artifact.summary}</p><small>文件：{artifact.file_name} · 第 {artifact.round_number} 轮 · {formatSize(artifact.size)} · {artifact.source_file_refs.length} 份内容来源</small></div></div>
      <div className="workspace-artifact-status"><b>{artifact.verifier_status === "passed" ? <><IconCheck aria-hidden="true" />确定性检查通过</> : <><IconAlertTriangle aria-hidden="true" />检查未通过</>}</b><span>{artifact.record_count !== null ? `${artifact.record_count} 条记录 · ` : ""}{artifact.checks.filter((check) => check.passed).length}/{artifact.checks.length} 项检查{(checklistUsage.get(artifactChecklistKey(artifact)) ?? 0) > 1 ? " · 使用同一验证清单" : ""}</span>{artifact.business_gate_outcome && <small>只代表公式、来源和文件结构已复核，不代表业务 Gate 通过。</small>}{artifact.candidate_review_outcome && <small>只代表来源、条件计算和成果结构已复核，不代表录用或淘汰。</small>}{artifact.finance_review_outcome && <small>只代表来源、金额、候选枚举和成果结构已复核，不代表已经付款、核销、记账或确认坏账。</small>}{artifact.outbound_flow_outcome && <small>只代表来源规则、DOCX 和图结构已复核，不代表合规审批或外呼动作发生。</small>}{artifact.customer_segmentation_outcome && <small>只代表来源、清洗、画像裁决与成果结构已复核，不代表策略获批、销售有效或客户动作发生。</small>}{artifact.sre_diagnosis_outcome && <small>只代表日志、观察台账和成果结构已复核，不代表根因已确定、提案获批或任何命令已经执行。</small>}{artifact.ux_prioritization_outcome && <small>只代表完整日志、规则、排序和两份 CSV 结构已复核，不代表方案获批、体验改善或生产 UI 已修改。</small>}</div>
      <button type="button" onClick={() => void downloadArtifact(artifact)} disabled={downloading !== null}><IconDownload aria-hidden="true" />{downloading === artifact.artifact_id ? "正在下载" : "下载成果"}</button>
      {compactFinance ? <>
        <p className="finance-file-purpose"><b>{artifact.covered_period}</b><span>{artifact.purpose}</span></p>
        <details className="finance-file-details"><summary><IconChevronDown aria-hidden="true" />查看计算口径与复核说明</summary><div>{supportingDetails}</div></details>
      </> : compact && artifact.verifier_status === "passed" && !artifact.self_test ? <details className="workspace-file-explanation"><summary><IconChevronDown aria-hidden="true" />用途、口径与复核说明</summary>{supportingDetails}</details> : supportingDetails}
      <details><summary><IconEye aria-hidden="true" />查看逐项检查</summary><ul>{artifact.checks.map((check) => <li key={check.check_id} className={check.passed ? "is-passed" : "is-failed"}><span>{check.passed ? <IconCheck aria-hidden="true" /> : <IconAlertTriangle aria-hidden="true" />}</span><div><b>{check.label}</b><p>{check.detail}</p></div></li>)}</ul></details>
    </li>;
    })}</ol>}
    {boundary && <article className="workspace-effect-boundary"><IconAlertTriangle aria-hidden="true" /><div><b>{boundary.status === "blocked_external_boundary" ? "缺少已授权的外部连接" : boundary.status === "unsupported_local_capability" ? "本地能力仍未实现" : "确定性效果门未通过"}</b><p>{boundary.observation}</p><strong>{boundary.result}</strong></div></article>}
    {latestReceipt && <details className="workspace-effect-receipt"><summary><IconRoute aria-hidden="true" />查看效果回执</summary><ol><li><b>状态</b><span>{latestReceipt.state}</span></li><li><b>动作</b><span>{latestReceipt.action}</span></li><li><b>观察</b><span>{latestReceipt.observation}</span></li><li><b>成本</b><span>{latestReceipt.cost}</span></li><li><b>结果</b><span>{latestReceipt.result}</span></li></ol></details>}
    <footer><IconShieldCheck aria-hidden="true" /><span>原始输入未修改 · 外部动作未发生 · 成果仍需人工复核</span>{compact && onOpenResult && <button type="button" className="delivery-result-link" onClick={onOpenResult}>查看完整成果<IconArrowRight /></button>}</footer>
    {downloadError && <p className="workspace-artifact-error" role="alert">{downloadError}</p>}
  </section>;
}

function ResultView({
  result: currentResult,
  artifacts,
  workspaceArtifacts,
  receipts,
  reconciliation,
  commit,
  decisions,
  decisionRequests,
  files,
  onOpenFile,
  onReview,
  onStartTask,
  starting,
  readOnly,
}: {
  result: HarnessResult | null;
  artifacts: ArtifactVersion[];
  workspaceArtifacts: WorkspaceArtifact[];
  receipts: EffectReceipt[];
  reconciliation: NarrativeReconciliation | null;
  commit: LoopCommit | null;
  decisions: DecisionRecord[];
  decisionRequests: DecisionRequest[];
  files: HarnessFile[];
  onOpenFile: (file: HarnessFile) => void;
  onReview: (request: EvidenceReviewRequest) => void;
  onStartTask: (instruction: string) => Promise<boolean>;
  starting: boolean;
  readOnly: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const savedArtifact = artifacts.find((artifact) => artifact.version === commit?.artifact_version) ?? artifacts.at(-1);
  // Rejected or supplemental model text must not re-enter the current conclusion.
  const canShowSavedDraft = workspaceArtifacts.length === 0 && receipts.length === 0
    && (!reconciliation || reconciliation.model_disposition === "adopted");
  const result = currentResult ?? (savedArtifact && canShowSavedDraft ? {
    summary: savedArtifact.summary, findings: savedArtifact.findings,
    follow_ups: savedArtifact.follow_ups, review_required: true,
  } : null);
  const hasWorkspaceEvidence = workspaceArtifacts.length > 0 || receipts.length > 0;
  const hasPassedDeterministicEvidence = workspaceArtifacts.some((artifact) => artifact.verifier_status === "passed")
    || receipts.some((receipt) => receipt.status === "passed");
  const hasDeterministicAuthority = reconciliation?.authority === "deterministic_outcome"
    && hasPassedDeterministicEvidence;
  if (!result && !hasWorkspaceEvidence) return <div className="workspace-placeholder"><IconClock aria-hidden="true" /><h2>暂无可展示的分析成果</h2><p>当前没有可采用的结论，请返回执行进展查看处理状态。</p></div>;
  const findings = (result?.findings ?? []).map((finding, index) => {
    const findingArtifact = artifacts.find((artifact) => artifact.findings.some((candidate) => candidate.title === finding.title && candidate.detail === finding.detail));
    const review = findingReviewRequest(finding, index, findingArtifact?.round_number ?? null, decisions, decisionRequests);
    const needsDecision = review.decisionRequest
      ? review.decisionRequest.state === "pending" || review.decisionRequest.state === "deferred"
      : Boolean(finding.review?.requires_human_decision && (!review.decisionRecord || review.decisionRecord.action === "defer"));
    return { finding, index, review, needsDecision };
  });
  // Keep actionable decisions visible even when ordinary findings are collapsed.
  const visibleFindings = findings.filter((item) => expanded || item.index < 3 || item.needsDecision);
  const hiddenFindingCount = findings.filter((item) => item.index >= 3 && !item.needsDecision).length;
  const latestRoundNumber = artifacts.at(-1)?.round_number ?? null;
  return <div className="result-view-stack">
    {hasWorkspaceEvidence && <WorkspaceArtifactSection artifacts={workspaceArtifacts} receipts={receipts} />}
    {reconciliation && <NarrativeReconciliationPanel reconciliation={reconciliation} />}
    {result ? <article className="result-view">
    <header className="result-analysis-heading"><IconFileDescription aria-hidden="true" /><div><span>{commit ? `分析记录 v${commit.artifact_version} · ${commit.operation === "rollback" ? "已恢复" : "已保存"}` : artifacts.length ? `分析草稿 v${artifacts.at(-1)?.version} · 已保留` : "分析草稿"}{result.review_required ? " · 结论待复核" : ""}</span><h2>{!currentResult && savedArtifact ? savedArtifact.title : result.summary}</h2>{!currentResult && <p className="result-draft-summary">{result.summary}</p>}</div></header>
    <div className="result-findings">{visibleFindings.map(({ finding, index, review, needsDecision }) => {
      const sourceRefs = uniqueFileRefs(finding.file_refs);
      return <section key={`${finding.title}:${index}`}>
        <b>{index + 1}</b>
        <div><h3>{finding.title}</h3><p>{finding.fact_summary || finding.detail}</p>{finding.impact && <small className="finding-impact">影响：{finding.impact}</small>}{needsDecision && <div className="result-decision-action"><b className="finding-decision-badge">{readOnly ? "历史待决记录" : "需要你决定"}</b><button type="button" onClick={() => onReview(review)}><IconEye aria-hidden="true" />{readOnly ? "查看记录" : "查看并处理"}</button></div>}<details className="result-sources">
          <summary><IconChevronDown aria-hidden="true" /><span>查看依据{sourceRefs.length > 0 ? ` · ${sourceRefs.length} 份资料` : " · 文件信息缺失"}</span></summary>
          <footer><button type="button" className="is-review" onClick={() => onReview(review)}><IconEye aria-hidden="true" />打开审查页</button>
          {sourceRefs.map((ref) => {
            const file = files.find((item) => item.file_ref === ref);
            return file ? <button type="button" key={ref} onClick={() => onOpenFile(file)}><IconFile aria-hidden="true" />{file.display_label}</button> : <span key={ref} className="result-source-unavailable">资料信息暂不可用</span>;
          })}
        </footer></details></div>
      </section>;
    })}</div>
    {hiddenFindingCount > 0 && <button type="button" className="result-expand" aria-expanded={expanded} onClick={() => setExpanded((current) => !current)}><IconChevronDown className={expanded ? "is-open" : ""} aria-hidden="true" />{expanded ? "收起详细发现" : `查看其余 ${hiddenFindingCount} 条发现`}</button>}
    {result.follow_ups.length > 0 && <section className="result-proposals" aria-labelledby="result-proposals-title">
      <header><h3 id="result-proposals-title">可选的后续建议</h3><p>不是本次任务的欠项。需要进一步扩展时再开启。</p></header>
      {result.follow_ups.map((item, index) => <article key={`${item}:${index}`}><div><b>建议 {index + 1}</b><p>{item}</p></div><div className="result-proposal-actions"><button type="button" className="is-review" onClick={() => onReview(proposalReviewRequest(item, index, result, latestRoundNumber))}><IconEye aria-hidden="true" />查看建议说明</button>{!readOnly && <button type="button" disabled={starting} onClick={() => void onStartTask(item)}><IconPlayerPlay aria-hidden="true" />{starting ? "正在启动" : "确认并启动"}</button>}</div></article>)}
    </section>}
    <footer><IconShieldCheck aria-hidden="true" />{result.follow_ups.length ? "建议尚未逐项验证；确认后在同一任务内开启后续分支，保留原结果。" : "分析结论仍需复核。"}未修改原文件或执行外部动作。</footer>
  </article> : hasDeterministicAuthority ? <article className="result-authority-placeholder" aria-label="当前结论来源">
    <IconShieldCheck aria-hidden="true" />
    <div><span>当前结论</span><h2>以服务端确定性成果为准</h2><p>本轮模型说明没有进入发现、建议或成果版本；请直接查看上方经过来源重算和文件校验的结果。</p></div>
  </article> : hasPassedDeterministicEvidence ? <article className="result-authority-placeholder" aria-label="检查结果与分析结论">
    <IconClock aria-hidden="true" />
    <div><span>当前结论</span><h2>检查结果已保留，分析结论尚未形成</h2><p>已有文件或回执通过检查，请逐项查看上方结果；这不代表所有检查通过、任务完成或业务获批。</p></div>
  </article> : <article className="result-authority-placeholder is-failed" aria-label="当前没有可采用结论">
    <IconAlertTriangle aria-hidden="true" />
    <div><span>当前结论</span><h2>尚未形成可采用的确定性成果</h2><p>当前只保留了失败或受限回执。请先查看上方失败原因和恢复动作，不要把它当作服务端确认的业务结论。</p></div>
  </article>}
  </div>;
}
