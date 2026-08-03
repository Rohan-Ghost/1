CREATE TABLE users (
  user_id VARCHAR(64) PRIMARY KEY,
  email VARCHAR(255) UNIQUE NOT NULL,
  full_name VARCHAR(255) NOT NULL,
  provider VARCHAR(32) NOT NULL,
  email_verified BOOLEAN NOT NULL DEFAULT FALSE,
  role VARCHAR(32) NOT NULL DEFAULT 'owner',
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE organizations (
  organization_id VARCHAR(64) PRIMARY KEY,
  company_name VARCHAR(255) NOT NULL,
  gst_number VARCHAR(64),
  phone VARCHAR(32) NOT NULL,
  address TEXT NOT NULL,
  website VARCHAR(255),
  country VARCHAR(128) NOT NULL,
  currency VARCHAR(16) NOT NULL,
  language VARCHAR(64) NOT NULL,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE workspaces (
  workspace_id VARCHAR(64) PRIMARY KEY,
  tenant_id VARCHAR(64) UNIQUE NOT NULL,
  organization_id VARCHAR(64) NOT NULL,
  owner_user_id VARCHAR(64) NOT NULL,
  workspace_name VARCHAR(255) NOT NULL,
  business_name VARCHAR(255) NOT NULL,
  business_category VARCHAR(128) NOT NULL,
  timezone VARCHAR(128) NOT NULL,
  preview_url TEXT NOT NULL,
  selected_template VARCHAR(128),
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE subscriptions (
  subscription_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  plan_id VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL,
  trial_ends_at TIMESTAMP,
  next_billing_at TIMESTAMP,
  payment_method VARCHAR(64) NOT NULL,
  coupon_code VARCHAR(64),
  promo_code VARCHAR(64),
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE plans (
  plan_id VARCHAR(64) PRIMARY KEY,
  plan_name VARCHAR(128) NOT NULL,
  currency VARCHAR(16) NOT NULL,
  amount INTEGER,
  billing_period VARCHAR(32) NOT NULL,
  metadata JSON NOT NULL
);

CREATE TABLE payments (
  payment_id VARCHAR(64) PRIMARY KEY,
  subscription_id VARCHAR(64) NOT NULL,
  provider VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL,
  amount INTEGER NOT NULL,
  currency VARCHAR(16) NOT NULL,
  paid_at TIMESTAMP,
  metadata JSON NOT NULL
);

CREATE TABLE invoices (
  invoice_id VARCHAR(64) PRIMARY KEY,
  subscription_id VARCHAR(64) NOT NULL,
  organization_id VARCHAR(64) NOT NULL,
  gst_number VARCHAR(64),
  invoice_url TEXT,
  status VARCHAR(32) NOT NULL,
  total_amount INTEGER NOT NULL,
  created_at TIMESTAMP NOT NULL
);

CREATE TABLE apps (
  app_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  app_name VARCHAR(255) NOT NULL,
  prompt TEXT NOT NULL,
  generated_code JSON NOT NULL,
  business_configuration JSON NOT NULL,
  assets JSON NOT NULL,
  preview_url TEXT NOT NULL,
  deployment_settings JSON NOT NULL,
  is_primary BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE deployments (
  deployment_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  app_id VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL,
  percent_complete INTEGER NOT NULL DEFAULT 0,
  live_domain VARCHAR(255),
  api_url VARCHAR(255),
  stages JSON NOT NULL,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE domains (
  domain_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  domain_name VARCHAR(255) NOT NULL,
  mode VARCHAR(32) NOT NULL,
  ssl_status VARCHAR(32) NOT NULL,
  dns_status VARCHAR(32) NOT NULL,
  availability_status VARCHAR(32) NOT NULL,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE developer_accounts (
  developer_account_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  provider VARCHAR(32) NOT NULL,
  account_email VARCHAR(255),
  connected BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);

CREATE TABLE usage (
  usage_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  metric_name VARCHAR(64) NOT NULL,
  metric_value INTEGER NOT NULL,
  recorded_at TIMESTAMP NOT NULL
);

CREATE TABLE audit_logs (
  audit_log_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64),
  actor_user_id VARCHAR(64),
  action VARCHAR(128) NOT NULL,
  resource_type VARCHAR(64) NOT NULL,
  resource_id VARCHAR(64) NOT NULL,
  metadata JSON NOT NULL,
  created_at TIMESTAMP NOT NULL
);

CREATE TABLE notifications (
  notification_id VARCHAR(64) PRIMARY KEY,
  user_id VARCHAR(64) NOT NULL,
  channel VARCHAR(32) NOT NULL,
  title VARCHAR(255) NOT NULL,
  body TEXT NOT NULL,
  status VARCHAR(32) NOT NULL,
  created_at TIMESTAMP NOT NULL
);

CREATE TABLE invitations (
  invitation_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  email VARCHAR(255) NOT NULL,
  role VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL,
  invited_by_user_id VARCHAR(64) NOT NULL,
  created_at TIMESTAMP NOT NULL
);

CREATE TABLE staff_users (
  staff_user_id VARCHAR(64) PRIMARY KEY,
  workspace_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  role VARCHAR(32) NOT NULL,
  permissions JSON NOT NULL,
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL
);
