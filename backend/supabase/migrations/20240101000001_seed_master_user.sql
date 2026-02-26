-- Seed Migration: Create initial master user and API key
-- This creates the bootstrap admin user that can be used to create additional users via the API

-- ============================================
-- Initial Organization
-- ============================================
INSERT INTO organizations (id, name, size, website)
VALUES (
    'a0000000-0000-0000-0000-000000000001',
    'Navi Admin',
    1,
    NULL
) ON CONFLICT (id) DO NOTHING;

-- ============================================
-- Master User
-- ============================================
INSERT INTO users (id, name, email, org_id)
VALUES (
    'b0000000-0000-0000-0000-000000000001',
    'Master Admin',
    'admin@navi.local',
    'a0000000-0000-0000-0000-000000000001'
) ON CONFLICT (id) DO NOTHING;

-- ============================================
-- Master API Key
-- ==================s==========================
-- IMPORTANT: The actual API key value is: sk-navi-master-key-change-me-in-production
-- This MUST be changed in production!
--
-- The value_hash below is SHA256('sk-navi-master-key-change-me-in-production')
-- You can generate a new hash with: echo -n "your-new-key" | sha256sum
--
INSERT INTO api_keys (id, value_hash, user_id, org_id, permissions, name, rate_limit)
VALUES (
    'c0000000-0000-0000-0000-000000000001',
    -- SHA256 hash of 'sk-navi-master-key-change-me-in-production'
    'a04ca0297c35fa7a8b4ff06d1672720d9f08a0d71939955e6c3a4fdd3a316363',
    'b0000000-0000-0000-0000-000000000001',
    'a0000000-0000-0000-0000-000000000001',
    ARRAY['manage_users', 'manage_sessions', 'manage_context', 'manage_organizations', 'admin'],
    'Master API Key',
    1000  -- Higher rate limit for admin operations
) ON CONFLICT (id) DO NOTHING;

-- ============================================
-- Instructions for Production
-- ============================================
--
-- 1. Generate a new secure API key:
--    python -c "import secrets; print(f'sk-{secrets.token_urlsafe(32)}')"
--
-- 2. Generate the SHA256 hash:
--    echo -n "sk-your-new-secure-key" | sha256sum
--
-- 3. Update the api_keys table:
--    UPDATE api_keys
--    SET value_hash = 'your-new-sha256-hash'
--    WHERE id = 'c0000000-0000-0000-0000-000000000001';
--
-- 4. Or delete and create a new key via the API using the master key first
