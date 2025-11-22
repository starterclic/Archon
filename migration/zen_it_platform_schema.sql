-- Zen-IT Platform Database Schema
-- Run this in Supabase SQL Editor to create all required tables

-- Tenants table (TPE clients)
CREATE TABLE IF NOT EXISTS zen_it_tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_name TEXT NOT NULL,
    contact_email TEXT NOT NULL,
    cloud_provider TEXT NOT NULL CHECK (cloud_provider IN ('microsoft365', 'google_workspace')),
    status TEXT NOT NULL DEFAULT 'trial' CHECK (status IN ('active', 'suspended', 'trial', 'cancelled')),
    user_count INTEGER DEFAULT 0,
    subscription_expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Devices table (monitored endpoints)
CREATE TABLE IF NOT EXISTS zen_it_devices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES zen_it_tenants(id) ON DELETE CASCADE,
    hostname TEXT NOT NULL,
    os_version TEXT NOT NULL,
    device_token TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'offline' CHECK (status IN ('online', 'offline', 'warning', 'critical')),
    last_seen TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Security checks table
CREATE TABLE IF NOT EXISTS zen_it_security_checks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES zen_it_tenants(id) ON DELETE CASCADE,
    device_id UUID REFERENCES zen_it_devices(id) ON DELETE SET NULL,
    check_type TEXT NOT NULL CHECK (check_type IN (
        'mfa_enabled',
        'bitlocker_enabled',
        'antivirus_active',
        'firewall_enabled',
        'windows_update',
        'external_sharing',
        'password_policy',
        'backup_status'
    )),
    status BOOLEAN NOT NULL,
    details JSONB DEFAULT '{}'::jsonb,
    checked_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Security scores table
CREATE TABLE IF NOT EXISTS zen_it_security_scores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES zen_it_tenants(id) ON DELETE CASCADE,
    overall_score INTEGER NOT NULL CHECK (overall_score >= 0 AND overall_score <= 100),
    mfa_score INTEGER NOT NULL CHECK (mfa_score >= 0 AND mfa_score <= 100),
    device_security_score INTEGER NOT NULL CHECK (device_security_score >= 0 AND device_security_score <= 100),
    data_protection_score INTEGER NOT NULL CHECK (data_protection_score >= 0 AND data_protection_score <= 100),
    backup_score INTEGER NOT NULL CHECK (backup_score >= 0 AND backup_score <= 100),
    compliance_score INTEGER NOT NULL CHECK (compliance_score >= 0 AND compliance_score <= 100),
    calculated_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Remediation actions table
CREATE TABLE IF NOT EXISTS zen_it_remediations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES zen_it_tenants(id) ON DELETE CASCADE,
    device_id UUID REFERENCES zen_it_devices(id) ON DELETE SET NULL,
    check_id UUID REFERENCES zen_it_security_checks(id) ON DELETE SET NULL,
    action_type TEXT NOT NULL CHECK (action_type IN (
        'enable_mfa',
        'enable_bitlocker',
        'update_windows',
        'restrict_sharing',
        'backup_verification'
    )),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN (
        'pending',
        'in_progress',
        'completed',
        'failed',
        'user_action_required'
    )),
    description TEXT NOT NULL,
    user_friendly_message TEXT NOT NULL,
    automated BOOLEAN DEFAULT FALSE,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- GDPR scan results table
CREATE TABLE IF NOT EXISTS zen_it_gdpr_scans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES zen_it_tenants(id) ON DELETE CASCADE,
    file_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    risk_level TEXT NOT NULL CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    is_public BOOLEAN NOT NULL,
    detected_data_types TEXT[] NOT NULL,
    recommendation TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'ignored')),
    scanned_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- OAuth tokens table (IMPORTANT: Encrypt these in production!)
CREATE TABLE IF NOT EXISTS zen_it_oauth_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES zen_it_tenants(id) ON DELETE CASCADE,
    provider TEXT NOT NULL CHECK (provider IN ('microsoft365', 'google_workspace')),
    access_token TEXT NOT NULL,
    refresh_token TEXT,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, provider)
);

-- OAuth states table (for CSRF protection)
CREATE TABLE IF NOT EXISTS zen_it_oauth_states (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    state TEXT NOT NULL UNIQUE,
    tenant_id UUID NOT NULL REFERENCES zen_it_tenants(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_devices_tenant ON zen_it_devices(tenant_id);
CREATE INDEX IF NOT EXISTS idx_devices_status ON zen_it_devices(status);
CREATE INDEX IF NOT EXISTS idx_security_checks_tenant ON zen_it_security_checks(tenant_id);
CREATE INDEX IF NOT EXISTS idx_security_checks_device ON zen_it_security_checks(device_id);
CREATE INDEX IF NOT EXISTS idx_security_checks_type ON zen_it_security_checks(check_type);
CREATE INDEX IF NOT EXISTS idx_security_scores_tenant ON zen_it_security_scores(tenant_id);
CREATE INDEX IF NOT EXISTS idx_remediations_tenant ON zen_it_remediations(tenant_id);
CREATE INDEX IF NOT EXISTS idx_remediations_status ON zen_it_remediations(status);
CREATE INDEX IF NOT EXISTS idx_gdpr_scans_tenant ON zen_it_gdpr_scans(tenant_id);
CREATE INDEX IF NOT EXISTS idx_gdpr_scans_status ON zen_it_gdpr_scans(status);
CREATE INDEX IF NOT EXISTS idx_oauth_tokens_tenant ON zen_it_oauth_tokens(tenant_id);

-- Create updated_at triggers
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_zen_it_tenants_updated_at
    BEFORE UPDATE ON zen_it_tenants
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_zen_it_devices_updated_at
    BEFORE UPDATE ON zen_it_devices
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_zen_it_remediations_updated_at
    BEFORE UPDATE ON zen_it_remediations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_zen_it_oauth_tokens_updated_at
    BEFORE UPDATE ON zen_it_oauth_tokens
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Enable Row Level Security (RLS) - Important for multi-tenancy
ALTER TABLE zen_it_tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE zen_it_devices ENABLE ROW LEVEL SECURITY;
ALTER TABLE zen_it_security_checks ENABLE ROW LEVEL SECURITY;
ALTER TABLE zen_it_security_scores ENABLE ROW LEVEL SECURITY;
ALTER TABLE zen_it_remediations ENABLE ROW LEVEL SECURITY;
ALTER TABLE zen_it_gdpr_scans ENABLE ROW LEVEL SECURITY;
ALTER TABLE zen_it_oauth_tokens ENABLE ROW LEVEL SECURITY;

-- Create RLS policies (allow service key to do everything)
CREATE POLICY "Service key has full access to tenants" ON zen_it_tenants
    FOR ALL USING (true) WITH CHECK (true);

CREATE POLICY "Service key has full access to devices" ON zen_it_devices
    FOR ALL USING (true) WITH CHECK (true);

CREATE POLICY "Service key has full access to security_checks" ON zen_it_security_checks
    FOR ALL USING (true) WITH CHECK (true);

CREATE POLICY "Service key has full access to security_scores" ON zen_it_security_scores
    FOR ALL USING (true) WITH CHECK (true);

CREATE POLICY "Service key has full access to remediations" ON zen_it_remediations
    FOR ALL USING (true) WITH CHECK (true);

CREATE POLICY "Service key has full access to gdpr_scans" ON zen_it_gdpr_scans
    FOR ALL USING (true) WITH CHECK (true);

CREATE POLICY "Service key has full access to oauth_tokens" ON zen_it_oauth_tokens
    FOR ALL USING (true) WITH CHECK (true);

-- Insert a demo tenant for testing
INSERT INTO zen_it_tenants (company_name, contact_email, cloud_provider, status)
VALUES ('Demo TPE', 'demo@example.com', 'microsoft365', 'trial')
ON CONFLICT DO NOTHING;

COMMENT ON TABLE zen_it_tenants IS 'TPE client tenants using Zen-IT Platform';
COMMENT ON TABLE zen_it_devices IS 'Monitored endpoint devices (Windows/Mac)';
COMMENT ON TABLE zen_it_security_checks IS 'Security check results (MFA, BitLocker, etc.)';
COMMENT ON TABLE zen_it_security_scores IS 'Calculated security scores for tenants';
COMMENT ON TABLE zen_it_remediations IS 'Remediation actions to fix security issues';
COMMENT ON TABLE zen_it_gdpr_scans IS 'GDPR data privacy scan results';
COMMENT ON TABLE zen_it_oauth_tokens IS 'OAuth tokens for Microsoft 365 / Google Workspace';
