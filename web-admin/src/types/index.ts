export type Account = {
  id: string;
  label: string;
  phone_number: string;
  environment: string;
  status: string;
  is_canary: boolean;
  last_seen_at: string | null;
  telegram_api_id: number | null;
  health_checked_at: string | null;
  tags: string[] | null;
  activity_timezone: string | null;
  sleep_window_start: string | null;
  sleep_window_end: string | null;
  spam_restricted_until: string | null;
};

export type AccountSession = {
  account_id: string;
  auth_step: string;
  auth_requested_at: string | null;
  auth_expires_at: string | null;
  last_error: string | null;
  listener_running: boolean;
  listener_started_at: string | null;
  updated_at: string;
};

export type ClientProfile = {
  account_id: string;
  app_version: string;
  system_version: string;
  device_label: string;
  lang_code: string;
  lang_pack: string | null;
  locked_at: string | null;
};

export type ApprovalTask = {
  id: string;
  draft_id: string;
  status: string;
};

export type Draft = {
  id: string;
  account_id: string;
  content: string | null;
  status: string;
};

export type PublishJob = {
  id: string;
  draft_id: string;
  status: string;
  not_before: string;
  last_error: string | null;
  attempt_count: number;
};

export type ProxyItem = {
  id: string;
  type: string;
  host: string;
  port: number;
  enabled: boolean;
  username: string | null;
};

export type Scenario = {
  id: string;
  name: string;
  prompt_template: string;
  reaction_count: number;
  publish_delay_seconds: number;
  allow_reassignment_on_block: boolean;
  approval_required: boolean;
  is_active: boolean;
  channel_ids: string[];
  account_ids: string[];
  account_tags: string[];
};

export type Target = {
  id: string;
  title: string;
  telegram_channel_id: string;
  username: string | null;
  target_type?: string;
  validation_status: string;
  last_validation_error: string | null;
};

export type Cooldown = {
  id: string;
  account_id: string;
  scope: string;
  wait_seconds: number;
  cooldown_until: string;
};

export type EventItem = {
  id: string;
  event_type: string;
  level: string;
  message: string;
  created_at: string;
};

export type WorkerHealth = {
  connected_accounts: number;
  running_listeners: number;
  tracked_channels: number;
  queued_publish_jobs: number;
  pending_approval_tasks: number;
  revoked_accounts?: number;
  accounts_in_cooldown?: number;
};

export type Post = {
  id: string;
  target_id: string;
  telegram_post_id: string;
  content: string | null;
  author_name: string | null;
  created_at: string;
};
