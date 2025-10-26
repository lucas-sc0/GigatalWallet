-- Add 10 users
INSERT INTO app_user (id, email, phone, name, status, created_at) VALUES
  (gen_random_uuid(), 'user1@example.com', '91234561', 'User 1', 'active', NOW() - INTERVAL '1 days'),
  (gen_random_uuid(), 'user2@example.com', '91234562', 'User 2', 'active', NOW() - INTERVAL '2 days'),
  (gen_random_uuid(), 'user3@example.com', '91234563', 'User 3', 'active', NOW() - INTERVAL '3 days'),
  (gen_random_uuid(), 'user4@example.com', '91234564', 'User 4', 'active', NOW() - INTERVAL '4 days'),
  (gen_random_uuid(), 'user5@example.com', '91234565', 'User 5', 'active', NOW() - INTERVAL '5 days'),
  (gen_random_uuid(), 'user6@example.com', '91234566', 'User 6', 'active', NOW() - INTERVAL '6 days'),
  (gen_random_uuid(), 'user7@example.com', '91234567', 'User 7', 'active', NOW() - INTERVAL '7 days'),
  (gen_random_uuid(), 'user8@example.com', '91234568', 'User 8', 'active', NOW() - INTERVAL '8 days'),
  (gen_random_uuid(), 'user9@example.com', '91234569', 'User 9', 'active', NOW() - INTERVAL '9 days'),
  (gen_random_uuid(), 'user10@example.com', '91234560', 'User 10', 'active', NOW() - INTERVAL '10 days');

-- Add 10 wallets (link to users above)
INSERT INTO wallet (id, owner_user_id, type, currency, status, created_at)
SELECT gen_random_uuid(), id, 
  CASE WHEN i % 2 = 0 THEN 'customer' ELSE 'merchant' END,
  CASE WHEN i % 3 = 0 THEN 'USD' ELSE 'SGD' END,
  'active',
  NOW() - (i || ' days')::interval
FROM (SELECT id, ROW_NUMBER() OVER () AS i FROM app_user LIMIT 10) AS t;

-- Add 50 transactions (randomly assign to wallets)
INSERT INTO transaction (id, src_wallet_id, dst_wallet_id, amount_cents, currency, status, initiated_by, created_at, completed_at)
SELECT gen_random_uuid(),
  NULL,
  w.id,
  (random()*10000)::int,
  CASE WHEN random() > 0.5 THEN 'SGD' ELSE 'USD' END,
  'completed',
  w.owner_user_id,
  NOW() - (i || ' hours')::interval,
  NOW() - (i || ' hours')::interval
FROM (SELECT id, owner_user_id FROM wallet LIMIT 10) w,
     generate_series(1, 5) AS s(i);