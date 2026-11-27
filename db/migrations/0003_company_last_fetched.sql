-- 0003: remember when each company's board was last fetched.
-- A posting is active if it was seen in the company's latest snapshot:
--   is_active = (last_seen_at >= companies.last_fetched_at)
-- This stays correct even if old snapshots are re-loaded out of order.
ALTER TABLE companies ADD COLUMN last_fetched_at TIMESTAMPTZ;
