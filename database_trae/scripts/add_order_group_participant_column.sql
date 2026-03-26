-- SQLite：为拼单「同一用户多席位」关联订单与 GroupOrderParticipant
-- 执行： sqlite3 your.db < scripts/add_order_group_participant_column.sql
ALTER TABLE "order" ADD COLUMN group_order_participant_id INTEGER;
